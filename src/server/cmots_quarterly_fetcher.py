"""CMOTS / EquityPandit quarterly results, up to 44 quarters per company (owner approved 2026-12-22).

Source: https://equitypanditfinancial.cmots.com/api/QuarterlyResults/{cocode}/{quarters}/{C|S}  (anonymous, no key).
`cocode` is the vendor's company code, NOT the ticker: it lives in nse_stocks.cocode (filled by --sync-cocodes from
uapi.equitypandit.com market-scans/stocks, matched on ISIN) and is mirrored in scripts/stocklist.json / stocklist.ts.
robots.txt: the CMOTS host has none (404), the uapi host answers 403 for it (2026-12-22); the crawl is single-threaded,
paced, and stops on sustained refusals.

Why it exists: nse_filing_financials keeps about 5 quarters per company (the NSE filings API), too few for a year-on-year
series. The consolidated (`C`) figures equal the NSE filing on the quarters both hold (checked 2026-12-22, see
data-sources.md); this table adds the older quarters. Intended reader: earnings_preview.py (the nff frame, line 196)
and q2_drift_shadow_arm.py, neither wired yet; nothing here feeds a score or the ranker without a measured edge
(measurement.md, verify-gate). Retention: all quarters are kept (the depth is the point); a restatement is a new row.

Point-in-time: first_seen_at is when WE first saw a version. The first crawl stamps eleven years of quarters with one
date, so old quarters are NOT point-in-time: a reader must use the exchange filing time (nse_filing_financials.
broadcast_ts) or a filing deadline after period_end, never first_seen_at, for any quarter older than the first crawl.

Parsing rules (each from a measured trap): lines are keyed by their NAME, never by RID (RID differs between the C and S
payloads of one company); RID 0 rows are section headers; the vendor sends 0.0 for "not applicable", so a line that is
zero in every quarter is dropped and a quarter with no revenue, total income and profit is "not filed" and skipped;
`success:true, data:[]` means "no statement of this basis" and is cached as empty, whereas an HTTP error or a refusal is
never cached. Companies with no consolidated statement fall back to standalone (S), recorded in `basis`.

    python src/server/cmots_quarterly_fetcher.py                  # incremental: stalest first, 8 quarters (44 on first sight)
    python src/server/cmots_quarterly_fetcher.py --symbol TCS     # one name
    python src/server/cmots_quarterly_fetcher.py --sync-cocodes   # only (re)fill nse_stocks.cocode
"""
import argparse
import calendar
import hashlib
import json
import math
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests

from core_universe import core_only
from db_compat import ConnWrapper, connect
from fetch_utils import retry_get

RESULTS_URL = "https://equitypanditfinancial.cmots.com/api/QuarterlyResults/{cocode}/{quarters}/{basis}"
LIST_URL = "https://uapi.equitypandit.com/serve/api/v1/market-scans/stocks"
HEADERS = {
    "User-Agent": "bharat-stock-intelligence-research/1.0 (polite, single-threaded, paced)",
    "Accept": "application/json",
}
PACE_SECONDS = 1.5
BACKFILL_QUARTERS = 44      # the deepest the route returns: 60 errors and 100 silently returns 10
REFRESH_QUARTERS = 8        # the new quarter plus any restatement of the last two years
MIN_AGE_DAYS = 6
EMPTY_RETRY_DAYS = 30       # a company with no statement is asked again monthly, not every run
ABORT_AFTER_REFUSALS = 5    # consecutive refusals: continuing only keeps a throttle warm
BUDGET_MINUTES = 70

_YKEY = re.compile(r"^Y(\d{4})(\d{2})$")
_SIGNALS = ("Total Income", "Reported Profit After Tax")


def _log(msg):
    print(f"[cmots-quarterly] {msg}", flush=True)


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _norm(name) -> str:
    return " ".join(str(name or "").split())


def period_end(key: str) -> date | None:
    """'Y202609' -> 2026-09-30. A key that is not Y + 6 digits with a real month is not a period column."""
    m = _YKEY.match(key)
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    y, mo = int(m.group(1)), int(m.group(2))
    return date(y, mo, calendar.monthrange(y, mo)[1])


def detect_template(names) -> str:
    """From the labels, never the sector: the 44-row industrial layout also serves some banks."""
    if "Net Sales" in names:
        return "industrial"
    if "Operating Income" in names:
        return "finance"
    return "other"


def parse_quarterly(payload) -> dict | None:
    """One payload -> {"template": str, "quarters": {period_end: {line name: value}}}, or None for an empty statement.

    Raises ValueError for anything that is not the documented envelope, a duplicated line name, or a payload whose
    period columns cannot be read: those are errors, never "no data"."""
    if not isinstance(payload, dict) or payload.get("success") is not True or not isinstance(payload.get("data"), list):
        raise ValueError(f"unexpected envelope: {str(payload)[:160]}")
    rows = [r for r in payload["data"] if isinstance(r, dict)]
    if not rows:
        return None
    keys = {k for r in rows for k in r if k.startswith("Y")}
    periods = {k: period_end(k) for k in keys}
    if not keys or any(v is None for v in periods.values()):
        raise ValueError(f"unreadable period columns: {sorted(keys)[:6]}")
    seen, per_quarter = set(), {p: {} for p in periods.values()}
    for r in rows:
        name = _norm(r.get("COLUMNNAME"))
        if r.get("RID") == 0 or not name:
            continue
        if name in seen:
            raise ValueError(f"duplicate line name after normalising: {name!r}")
        seen.add(name)
        for k, p in periods.items():
            v = _num(r.get(k))
            if v is not None:
                per_quarter[p][name] = v
    always_zero = {n for n in seen if all(q.get(n, 0.0) == 0.0 for q in per_quarter.values())}
    quarters = {}
    for p, lines in per_quarter.items():
        lines = {n: v for n, v in lines.items() if n not in always_zero}
        template = detect_template(seen)
        revenue_line = "Net Sales" if template == "industrial" else "Operating Income"
        if not any(lines.get(n) for n in (revenue_line, *_SIGNALS)):
            continue
        quarters[p] = lines
    return {"template": detect_template(seen), "quarters": quarters}


def typed_columns(lines: dict, template: str) -> dict:
    revenue_line = {"industrial": "Net Sales", "finance": "Operating Income"}.get(template)
    return {
        "revenue": lines.get(revenue_line) if revenue_line else None,
        "total_income": lines.get("Total Income"),
        "reported_pat": lines.get("Reported Profit After Tax"),
        "pat_owners": lines.get("Net Profit after Minority Interest & P/L Asso.Co."),
        "eps": lines.get("EPS (Unit Curr.)"),
        "diluted_eps": lines.get("Diluted EPS"),
    }


def content_hash(lines: dict, template: str) -> str:
    return hashlib.sha1(json.dumps({"t": template, "l": lines}, sort_keys=True).encode()).hexdigest()[:20]


def fetch_quarterly(session: requests.Session, cocode: int, basis: str, quarters: int):
    """The ONLY network path for results (tests and the live test call it). Returns (status, value):
    ("ok", parsed) | ("empty", None) | ("refused", msg) for 401/403/429 | ("error", msg). Only "empty" may be cached."""
    url = RESULTS_URL.format(cocode=cocode, quarters=quarters, basis=basis)
    try:
        resp = retry_get(session, url, timeout=40, stop_statuses={401, 403, 404, 429})
        parsed = parse_quarterly(resp.json())
    except requests.HTTPError as e:
        code = getattr(e.response, "status_code", None)
        return ("refused" if code in (401, 403, 429) else "error"), f"HTTP {code} {url}"
    except Exception as e:  # noqa: BLE001 -- anything else is an error, never "no data"
        return "error", f"{type(e).__name__}: {str(e)[:160]}"
    return ("empty", None) if parsed is None else ("ok", parsed)


def fetch_vendor_list(session: requests.Session, pace: float = 1.0) -> list[dict]:
    """Every record of market-scans/stocks. The paging parameter is `currentPage` (`page` is ignored)."""
    out, page = [], 1
    while True:
        resp = retry_get(session, LIST_URL, params={"perPage": 100, "currentPage": page}, timeout=40,
                         stop_statuses={401, 403, 404, 429})
        data = resp.json()["data"]
        out += data["dataList"]
        if page >= data["meta"]["totalPages"]:
            return out
        page += 1
        time.sleep(pace)


def build_cocode_updates(vendor_rows: list, ours: list) -> tuple[list, dict]:
    """ours: (symbol, isin, current cocode). Match on ISIN; an ISIN the vendor lists under two codes, or a code that
    would land on two of our symbols, is skipped and counted, never guessed."""
    by_isin: dict = {}
    for r in vendor_rows:
        if r.get("isin") and r.get("coCode"):
            by_isin.setdefault(r["isin"], set()).add(int(r["coCode"]))
    proposed, stats = {}, {"matched": 0, "no_vendor_isin": 0, "ambiguous_isin": 0, "shared_code": 0}
    for symbol, isin, _ in ours:
        codes = by_isin.get(isin)
        if not codes:
            stats["no_vendor_isin"] += 1
        elif len(codes) > 1:
            stats["ambiguous_isin"] += 1
        else:
            proposed[symbol] = next(iter(codes))
    owners: dict = {}
    for symbol, code in proposed.items():
        owners.setdefault(code, []).append(symbol)
    updates = []
    current = {s: c for s, _, c in ours}
    for symbol, code in proposed.items():
        if len(owners[code]) > 1:
            stats["shared_code"] += 1
            continue
        stats["matched"] += 1
        if current.get(symbol) != code:
            updates.append((code, symbol))
    return updates, stats


def sync_cocodes(conn: ConnWrapper, session: requests.Session) -> dict:
    ours = [tuple(r) for r in conn.execute(
        "SELECT symbol, isin, cocode FROM nse_stocks WHERE status = 'ACTIVE' AND isin IS NOT NULL").fetchall()]
    updates, stats = build_cocode_updates(fetch_vendor_list(session), ours)
    if updates:
        conn.executemany("UPDATE nse_stocks SET cocode = ? WHERE symbol = ?", updates)
        conn.commit()
    stats["updated"] = len(updates)
    stats["active"] = len(ours)
    return stats


def stored_versions(conn: ConnWrapper, symbol: str, basis: str) -> set:
    rows = conn.execute("SELECT period_end, content_hash FROM cmots_quarterly_results WHERE symbol = ? AND basis = ?",
                        (symbol, basis)).fetchall()
    return {(str(r[0])[:10], r[1]) for r in rows}  # the DB layer may hand a DATE back as ISO text


def store(conn: ConnWrapper, symbol: str, cocode: int, isin: str | None, basis: str, parsed: dict) -> int:
    """Insert the versions we do not hold yet. Returns how many rows were new."""
    have = stored_versions(conn, symbol, basis)
    template, new = parsed["template"], 0
    for p, lines in sorted(parsed["quarters"].items()):
        h = content_hash(lines, template)
        if (p.isoformat(), h) in have:
            continue
        t = typed_columns(lines, template)
        conn.execute(
            "INSERT INTO cmots_quarterly_results (symbol, cocode, isin, basis, period_end, template, content_hash, "
            "revenue, total_income, reported_pat, pat_owners, eps, diluted_eps, lines) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS jsonb)) "
            "ON CONFLICT (symbol, basis, period_end, content_hash) DO NOTHING",
            (symbol, cocode, isin, basis, p, template, h, t["revenue"], t["total_income"], t["reported_pat"],
             t["pat_owners"], t["eps"], t["diluted_eps"], json.dumps(lines, sort_keys=True)))
        new += 1
    conn.commit()
    return new


def record_state(conn: ConnWrapper, symbol: str, cocode: int, basis, quarters, error: str | None = None) -> None:
    if error is None:
        conn.execute(
            "INSERT INTO cmots_fetch_state (symbol, cocode, basis, quarters, last_ok_at) VALUES (?, ?, ?, ?, now()) "
            "ON CONFLICT (symbol) DO UPDATE SET cocode = EXCLUDED.cocode, basis = EXCLUDED.basis, "
            "quarters = EXCLUDED.quarters, last_ok_at = now()", (symbol, cocode, basis, quarters))
    else:
        conn.execute(
            "INSERT INTO cmots_fetch_state (symbol, cocode, last_error, last_error_at) VALUES (?, ?, ?, now()) "
            "ON CONFLICT (symbol) DO UPDATE SET cocode = EXCLUDED.cocode, last_error = EXCLUDED.last_error, "
            "last_error_at = now()", (symbol, cocode, error[:300]))
    conn.commit()


def pick_work(conn: ConnWrapper, only: str | None, everything: bool, min_age_days: int, limit: int | None) -> list:
    """(symbol, isin, cocode, quarters_to_ask) stalest first. Names without a cocode cannot be requested, so they are
    filtered out BEFORE ordering (a stalest-first queue that starts with the unrequestable never reaches the rest)."""
    rows = conn.execute(
        "SELECT s.symbol, s.isin, s.cocode, f.last_ok_at, f.quarters FROM nse_stocks s "
        "LEFT JOIN cmots_fetch_state f ON f.symbol = s.symbol "
        "WHERE s.status = 'ACTIVE' AND s.cocode IS NOT NULL").fetchall()
    if only:
        rows = [r for r in rows if r[0] == only.upper()]
    elif not everything:
        keep = set(core_only([r[0] for r in rows]))
        rows = [r for r in rows if r[0] in keep]
    now = datetime.now(timezone.utc)
    work = []
    for symbol, isin, cocode, last_ok, quarters in rows:
        if last_ok is not None and not only:
            age = now - last_ok
            if age < timedelta(days=EMPTY_RETRY_DAYS if quarters == 0 else min_age_days):
                continue
        work.append((last_ok, symbol, isin, cocode, BACKFILL_QUARTERS if last_ok is None else REFRESH_QUARTERS))
    work.sort(key=lambda w: (w[0] is not None, w[0] or now, w[1]))
    out = [(s, i, c, q) for _, s, i, c, q in work]
    return out[:limit] if limit else out


def fetch_symbol(session, conn, symbol, isin, cocode, quarters, pace, fetch=fetch_quarterly) -> dict:
    """Consolidated first; standalone only when the vendor has no consolidated statement."""
    result = {"status": "ok", "new": 0, "basis": None, "quarters": 0, "msg": None}
    for basis in ("C", "S"):
        status, value = fetch(session, cocode, basis, quarters)
        if status == "ok":
            result.update(basis=basis, quarters=len(value["quarters"]), new=store(conn, symbol, cocode, isin, basis, value))
            record_state(conn, symbol, cocode, basis, len(value["quarters"]))
            return result
        if status in ("refused", "error"):
            record_state(conn, symbol, cocode, None, None, error=f"{status}: {value}")
            return {**result, "status": status, "msg": value}
        time.sleep(pace)
    record_state(conn, symbol, cocode, None, 0)
    return {**result, "status": "empty"}


def run(only=None, everything=False, limit=None, min_age_days=MIN_AGE_DAYS, pace=PACE_SECONDS,
        budget_minutes=BUDGET_MINUTES, sync_only=False) -> int:
    session = requests.Session()
    session.headers.update(HEADERS)
    conn = connect()
    try:
        missing = conn.execute("SELECT count(*) FROM nse_stocks WHERE status = 'ACTIVE' AND cocode IS NULL").fetchone()[0]
        if sync_only or missing:
            _log(f"cocode sync: {sync_cocodes(conn, session)}")
        if sync_only:
            return 0
        work = pick_work(conn, only, everything, min_age_days, limit)
        _log(f"{len(work)} companies to ask ({sum(1 for w in work if w[3] == BACKFILL_QUARTERS)} first-time)")
        stats = {"ok": 0, "empty": 0, "error": 0, "refused": 0, "new": 0, "left": 0}
        deadline, refusals = time.monotonic() + budget_minutes * 60, 0
        for n, (symbol, isin, cocode, quarters) in enumerate(work):
            if time.monotonic() > deadline:
                stats["left"] = len(work) - n
                _log(f"budget of {budget_minutes} min reached, {stats['left']} left for the next run")
                break
            r = fetch_symbol(session, conn, symbol, isin, cocode, quarters, pace)
            stats[r["status"]] += 1
            stats["new"] += r["new"]
            if r["status"] in ("refused", "error"):
                _log(f"{symbol} ({cocode}): {r['msg']}")
            refusals = refusals + 1 if r["status"] == "refused" else 0
            if refusals >= ABORT_AFTER_REFUSALS:
                _log(f"{refusals} refusals in a row, stopping")
                stats["left"] = len(work) - n - 1
                break
            time.sleep(pace)
        _log(f"done: {stats}")
        return 1 if (stats["refused"] or (stats["error"] and not stats["ok"])) else 0
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol")
    ap.add_argument("--all", action="store_true", help="every ACTIVE name, not only the served core universe")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--min-age-days", type=int, default=MIN_AGE_DAYS)
    ap.add_argument("--pace", type=float, default=PACE_SECONDS)
    ap.add_argument("--budget-minutes", type=int, default=BUDGET_MINUTES)
    ap.add_argument("--sync-cocodes", action="store_true")
    a = ap.parse_args()
    return run(a.symbol, a.all, a.limit, a.min_age_days, a.pace, a.budget_minutes, a.sync_cocodes)


if __name__ == "__main__":
    sys.exit(main())
