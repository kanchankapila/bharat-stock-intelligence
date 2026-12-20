#!/usr/bin/env python3
"""
Extra Endpoints Fetcher
=======================
Fetches data from validated parser-ready financial endpoints
using companyid and stockid (sid) from scripts/stocklist.json.
Stores responses in the 'extra_endpoint_responses' table.

Usage:
  python src/server/extra_endpoints_fetcher.py           # Fetch all stocks
  python src/server/extra_endpoints_fetcher.py --limit 5  # Fetch only 5 stocks (for testing)
  python src/server/extra_endpoints_fetcher.py --symbol BEL # Fetch a specific stock
  python src/server/extra_endpoints_fetcher.py --registry-only # Validate/sync endpoint registry only
"""

from pydantic import BaseModel

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import ssl
import threading
import time
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from core_universe import core_only
from db_compat import connect
from sveltekit_data import TAPETIDE_SECTIONS, decode_data_json, tapetide_payloads
from endpoint_registry import (
    ensure_endpoint_registry_schema,
    get_fetchable_endpoints,
    load_endpoint_registry,
    registry_summary,
    render_endpoint_url,
    sync_registry_to_db,
)

# HTTP fetch is I/O-bound; a bounded thread pool turns ~20k sequential requests
# (2-3h, overran the queue's 30-min budget) into a run that fits. Override via env.
MAX_WORKERS = int(os.environ.get("EXTRA_ENDPOINTS_WORKERS", "8"))
# Four waves keep the network workers busy without retaining the whole stock x endpoint
# universe (and every completed response) in one all-at-once Future map.
MAX_IN_FLIGHT = MAX_WORKERS * 4

STOCKLIST_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "stocklist.json")

# Tapetide: the three api.tapetide.com routes (score / analyst-ratings / forecasts) now 404/401, but
# the stock page's own data (https://tapetide.com/stocks/{symbol}/__data.json) answers anonymously
# and carries all three sections. The three registry entries share that one URL, so the fetch plan
# makes ONE request per stock (a ~100 KB page) under this task name and splits it on save.
TAPETIDE_PAGE_TASK = "__tapetide_page__"
# robots.txt allows /stocks/ and sets no crawl delay; spacing is ours: about 4 requests a second.
HOST_MIN_INTERVAL_S = {"tapetide.com": 0.25}


class HostPacer:
    """Spaces requests to a named host; other hosts are never delayed. Thread-safe."""

    def __init__(self, min_interval_s, now=time.monotonic, sleep=time.sleep):
        self._min = dict(min_interval_s)
        self._now, self._sleep = now, sleep
        self._lock = threading.Lock()
        self._next_ok = {}

    def wait(self, url: str) -> None:
        host = next((h for h in self._min if f"//{h}/" in url or f"//www.{h}/" in url), None)
        if host is None:
            return
        with self._lock:
            now = self._now()
            ready = self._next_ok.get(host, now)
            delay = max(0.0, ready - now)
            # reserve this caller's slot before sleeping so concurrent workers queue behind it
            self._next_ok[host] = max(now, ready) + self._min[host]
        if delay > 0:
            self._sleep(delay)


_PACER = HostPacer(HOST_MIN_INTERVAL_S)

# AF-20261210-10: a host that times out on most requests holds every worker for its full timeout
# and starves the other hosts' tasks. Of a host's last BREAKER_WINDOW results, BREAKER_TRIP
# timeouts/connection failures open its circuit for the rest of the run. HTTP status errors
# (404 for an uncovered symbol) never count: the host answered.
BREAKER_WINDOW = 20
BREAKER_TRIP = 15


class HostCircuitOpen(RuntimeError):
    pass


def _is_transient(exc) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return False
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError))


class HostBreaker:
    """Per-host circuit breaker, open for the rest of the run once tripped. Thread-safe."""

    def __init__(self):
        self._lock = threading.Lock()
        self._recent = {}
        self.open = set()

    def check(self, url: str) -> None:
        if urllib.parse.urlsplit(url).hostname in self.open:
            raise HostCircuitOpen(urllib.parse.urlsplit(url).hostname)

    def record(self, url: str, exc) -> None:
        host = urllib.parse.urlsplit(url).hostname
        with self._lock:
            recent = self._recent.setdefault(host, deque(maxlen=BREAKER_WINDOW))
            recent.append(exc is not None and _is_transient(exc))
            if host not in self.open and len(recent) == BREAKER_WINDOW and sum(recent) >= BREAKER_TRIP:
                self.open.add(host)
                print(f"[BREAKER] {host}: {sum(recent)} of the last {BREAKER_WINDOW} requests timed "
                      f"out or failed to connect; skipping it for the rest of this run", file=sys.stderr)


_BREAKER = HostBreaker()


def apply_scope(stock_endpoints, scope, parsed_endpoints):
    """Pick the per-stock endpoints for a run scope.

    daily: only endpoints extra_features_parser reads (the nightly path). weekly: everything else.
    The daily Tapetide page fetch stores all three Tapetide payloads, so weekly must not fetch the
    same page again just for the two the parser does not read.
    """
    if scope == "all":
        return list(stock_endpoints)
    if scope == "daily":
        return [e for e in stock_endpoints if e.name in parsed_endpoints]
    return [e for e in stock_endpoints if e.name not in parsed_endpoints and e.name not in TAPETIDE_SECTIONS]


def build_tasks(stocks, stock_endpoints, render=None):
    """The fetch plan: (symbol, endpoint_name, url) tuples, one Tapetide page request per stock."""
    render = render or render_endpoint_url
    tasks = []
    for stock in stocks:
        symbol = stock.get("symbol")
        if not symbol:
            continue
        page_queued = False
        for endpoint in stock_endpoints:
            url = render(endpoint, stock)
            if not url:
                continue
            if endpoint.name in TAPETIDE_SECTIONS:
                if not page_queued:
                    tasks.append((symbol, TAPETIDE_PAGE_TASK, url))
                    page_queued = True
                continue
            tasks.append((symbol, endpoint.name, url))
    return tasks


def save_tapetide_page(cur, symbol: str, page_text: str) -> list:
    """Decode one Tapetide stock page and store its sections as the three endpoint payloads.

    Raises (and stores nothing) for a redirect, a malformed page, or a page for another stock.
    """
    payloads = tapetide_payloads(decode_data_json(page_text), symbol)
    for name, payload in payloads.items():
        save_response(cur, symbol, name, json.dumps(payload, ensure_ascii=False))
    return list(payloads)

def ensure_schema(con) -> None:
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS extra_endpoint_responses (
            symbol TEXT NOT NULL,
            endpoint_name TEXT NOT NULL,
            response_json TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, endpoint_name)
        )
    """)
    ensure_endpoint_registry_schema(cur)
    con.commit()

def fetch_url(url: str) -> str:
    _BREAKER.check(url)
    _PACER.wait(url)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    # 20s, not 10s: Tapetide's api.tapetide.com (promoted 2026-07-30) live-verified needing
    # 10-20s under this fetcher's real 8-worker concurrent load -- 10s silently dropped every
    # tapetide_* fetch (confirmed: 0 rows written, no error surfaced beyond a log line).
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=20) as response:
            data = response.read().decode('utf-8')
    except Exception as exc:
        _BREAKER.record(url, exc)
        raise
    _BREAKER.record(url, None)
    return data


def iter_fetched_tasks(tasks, fetch_fn=fetch_url, max_workers=MAX_WORKERS,
                       max_in_flight=MAX_IN_FLIGHT):
    """Yield fetch results while retaining at most ``max_in_flight`` Futures.

    Items are ``(symbol, endpoint_name, data, error)``. Provider errors remain isolated to
    their request, matching the fetcher's existing best-effort contract.
    """
    if max_workers < 1 or max_in_flight < max_workers:
        raise ValueError("max_in_flight must be >= max_workers >= 1")

    task_iter = iter(tasks)
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        pending = {}

        def fill_window():
            while len(pending) < max_in_flight:
                try:
                    symbol, name, url = next(task_iter)
                except StopIteration:
                    return
                pending[ex.submit(fetch_fn, url)] = (symbol, name)

        fill_window()
        while pending:
            completed, _ = wait(pending, return_when=FIRST_COMPLETED)
            for fut in completed:
                symbol, name = pending.pop(fut)
                try:
                    yield symbol, name, fut.result(), None
                except Exception as exc:
                    yield symbol, name, None, exc
                finally:
                    # Refill only after the caller has handled the yielded response. This
                    # bounds both outstanding requests and response objects held by Futures.
                    fill_window()

def save_response(cur, symbol: str, endpoint_name: str, data: str) -> None:
    """Write one response. Caller owns the cursor and commits (batched)."""
    cur.execute("""
        DELETE FROM extra_endpoint_responses
        WHERE symbol = ? AND endpoint_name = ?
    """, (symbol, endpoint_name))
    cur.execute("""
        INSERT INTO extra_endpoint_responses (symbol, endpoint_name, response_json, updated_at)
        VALUES (?, ?, ?, ?)
    """, (symbol, endpoint_name, data, datetime.now().isoformat()))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", type=str, help="Fetch a single stock by Symbol (e.g. BEL)")
    parser.add_argument("--limit", type=int, help="Limit number of stocks fetched")
    parser.add_argument("--registry-only", action="store_true", help="Validate/sync endpoint registry without fetching")
    parser.add_argument(
        "--scope", choices=("daily", "weekly", "all"), default="all",
        help="daily: only endpoints extra_features_parser reads (5 of 34 -- the nightly path). "
             "weekly: everything else, to keep the raw corpus warm for future feature work. "
             "all: both (default, for ad-hoc runs).",
    )
    args = parser.parse_args()

    # Load stocks
    if not os.path.exists(STOCKLIST_PATH):
        print(f"Error: stocklist.json not found at {STOCKLIST_PATH}")
        sys.exit(1)

    with open(STOCKLIST_PATH, "r", encoding="utf-8-sig") as f:
        stocks = json.load(f)

    if args.symbol:
        stocks = [s for s in stocks if s.get("symbol", "").upper() == args.symbol.upper()]
        if not stocks:
            print(f"No stock found matching symbol: {args.symbol}")
            sys.exit(1)
    else:
        stocks = core_only(stocks)

    if args.limit:
        stocks = stocks[:args.limit]

    # Initialize connection
    con = connect()
    ensure_schema(con)
    cur = con.cursor()
    registry_entries = load_endpoint_registry(
        os.environ.get("AI_ENDPOINT_MEMORY_PATH"),
        os.environ.get("AI_ENDPOINT_REFERENCE_PATH"),
    )
    synced = sync_registry_to_db(cur, registry_entries)
    con.commit()
    summary = registry_summary(registry_entries)
    print(
        "[REGISTRY] Synced "
        f"{synced} endpoints: {summary['curated']} curated, {summary['ai_memory']} from ai_endpoint_memory.json, "
        f"{summary['valid']} valid, {summary['fetchable']} parser-ready fetchable"
    )
    stock_endpoints, market_endpoints = get_fetchable_endpoints(registry_entries)
    if args.registry_only:
        con.close()
        return

    # Split the per-stock fan-out by whether anything actually consumes the response. The
    # nightly chain only needs the 5 the parser reads; the other 29 are collected weekly so
    # the corpus stays available without costing the 11:30 PM window. See PARSED_ENDPOINTS.
    if args.scope != "all":
        from extra_features_parser import PARSED_ENDPOINTS
        before = len(stock_endpoints)
        stock_endpoints = apply_scope(stock_endpoints, args.scope, PARSED_ENDPOINTS)
        # Market-wide endpoints are 2 sequential calls, not part of the fan-out -- leave them
        # on the daily path and skip them on the weekly one so they aren't fetched twice.
        if args.scope == "weekly":
            market_endpoints = []
        print(f"[SCOPE] {args.scope}: {len(stock_endpoints)}/{before} stock endpoints selected")

    # Fetch market-wide endpoints first (only 2 — keep sequential)
    print("Fetching market-wide endpoints...")
    for endpoint in market_endpoints:
        try:
            name = endpoint.name
            url = render_endpoint_url(endpoint)
            if not url:
                print(f"Skipping {name}: could not render URL")
                continue
            print(f"Fetching {name}...")
            data = fetch_url(url)
            save_response(cur, "MARKET", name, data)
        except Exception as e:
            print(f"Error fetching market-wide endpoint {endpoint.name}: {e}", file=sys.stderr)
    con.commit()

    # Build the full request list up front, skipping rows missing the id a template needs.
    tasks = build_tasks(stocks, stock_endpoints)  # (symbol, endpoint_name, url); Tapetide = 1 page/stock

    print(f"Fetching {len(tasks)} stock-endpoint requests across {len(stocks)} stocks "
          f"with {MAX_WORKERS} workers...")

    # Fetch concurrently (I/O-bound), write on the main thread with batched commits. The
    # bounded iterator prevents completed Futures from retaining every response until EOF.
    done, skipped = 0, Counter()
    for symbol, name, data, error in iter_fetched_tasks(tasks):
        if error is None and name == TAPETIDE_PAGE_TASK:
            try:
                save_tapetide_page(cur, symbol, data)
            except Exception as exc:  # redirect, unknown stock, malformed page: this stock only
                print(f"  Error decoding Tapetide page for {symbol}: {exc}", file=sys.stderr)
        elif error is None:
            save_response(cur, symbol, name, data)
        elif isinstance(error, HostCircuitOpen):
            skipped[name] += 1
        else:
            print(f"  Error fetching {name} for {symbol}: {error}", file=sys.stderr)
        done += 1
        if done % 500 == 0:
            con.commit()
            print(f"  Progress: {done}/{len(tasks)} requests done")

    con.commit()
    con.close()
    if skipped:
        print(f"[BREAKER] skipped after the circuit opened: {dict(skipped)}", file=sys.stderr)
    print("Fetching completed successfully.")

    # The parse step deliberately does NOT run here any more. It used to, as the last statement
    # of this function -- which meant it was only ever reached if the fetch finished, and the
    # fetch never did: measured 2026-08-12, this script was SIGKILLed at its 30-min job budget
    # every single night ("Timed out after 1800000ms"), so extra_features_parser never ran and
    # all 14 ext_* columns on technical_signals sat at ~0% coverage while ml_ensemble.py read
    # them as constants. The 419 MB of responses this writes were being collected and then
    # thrown away. queues.ts now invokes extra_features_parser.py as its own step, so a slow or
    # failed fetch degrades to "parse whatever landed" instead of "parse nothing".

if __name__ == "__main__":
    main()
