#!/usr/bin/env python3
"""NSE daily short-selling disclosure -> nse_short_selling (AF-20261026-54).

Source (probed 2026-12-28): https://nsearchives.nseindia.com/archives/equities/shortSelling/shortselling_DDMMYYYY.csv, one file per
session, weekend sessions included (the Budget, Diwali), published about 10:00 IST and usually holding the previous session's trades (2021 files were up to a week late, so a
row's trade_date is never assumed). Dated files stay available: 2021-01-05 still answers, a holiday is a 404. The column is
"Security Symbol" in old files and "Symbol Name" in new ones, and 2025-02-01 carries raw database names; a day with nothing reported is "No records." or a bare header.
Some 2025 files write the year with two digits ("12-May-25").
Coverage grew: 0 to 3 names a file in the 2021 to 2023 files sampled, 23 in September 2024, about 100 in late 2026.

What it holds: what clients told their brokers was a short sale. It is not short interest and not intraday selling.
Collected for a test and for research, not for any score (owner, 2026-12-28). Symbols are kept as NSE printed them that day, the same
convention as nse_universe_history, so a renamed company sits under its old symbol on old dates.

    python nse_short_selling_fetcher.py                        # the last 10 days, only files not stored yet
    python nse_short_selling_fetcher.py --since 2024-01-01     # history; resumes where it stopped
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from datetime import date, timedelta

from db_compat import connect, executemany_batched
from nse_filings_common import BudgetExhausted, NseBlocked, NseClient, NseFetchError, clean_text, parse_date, parse_num, today_ist

URL = "https://nsearchives.nseindia.com/archives/equities/shortSelling/shortselling_{d:%d%m%Y}.csv"
PREFIX = "[NSE-SHORT-SELLING]"
RAW_NAMES = {"SSM_SECURITY_SYMBOL": "Symbol Name", "TO_CHAR(STD_TRADE_DATE,'DD-MON-YYYY')": "Trade Date", "SUM(SSS_QUANTITY)": "Quantity"}


def parse(text: str, published: date) -> list[tuple]:
    """One file -> (published_date, trade_date, symbol, quantity) rows. Anything unexpected raises, so a block page or a new
    layout can never be stored as a day nobody sold short."""
    text = text.lstrip("\ufeff").strip()
    if text.rstrip(".").lower() == "no records":
        return []
    reader = csv.DictReader(io.StringIO(text))
    header = [RAW_NAMES.get(h.strip(), h.strip()) for h in reader.fieldnames or []]
    reader.fieldnames = header
    sym = next((h for h in ("Symbol Name", "Security Symbol") if h in header), None)
    if not sym or not {"Trade Date", "Quantity"} <= set(header):
        raise NseFetchError(f"{published}: unexpected header {header[:6]}")
    rows = {}
    for r in reader:
        symbol, traded, qty = clean_text(r[sym]), parse_date(re.sub(r"-(\d\d)$", r"-20\1", (r["Trade Date"] or "").strip())), parse_num(r["Quantity"])
        if not symbol or not traded or qty is None or traded > published:
            raise NseFetchError(f"{published}: unreadable row {list(r.values())}")
        rows[(traded, symbol)] = (published, traded, symbol, qty)
    return list(rows.values())


def run(conn, client: NseClient, since: date, until: date) -> dict:
    stored = {str(r[0])[:10] for r in conn.execute(
        "SELECT DISTINCT published_date FROM nse_short_selling WHERE published_date BETWEEN ? AND ?", (since, until)).fetchall()}
    out = {"found": 0, "missing": 0, "written": 0}
    for i in range((until - since).days + 1):
        d = since + timedelta(days=i)
        if d.isoformat() in stored:
            continue
        try:
            text = client.get_text(URL.format(d=d))
        except NseFetchError as exc:
            if "HTTP 404" not in str(exc):
                raise
            out["missing"] += 1
            continue
        rows = parse(text, d)
        out["found"] += 1
        if rows:
            executemany_batched(conn, "INSERT INTO nse_short_selling (published_date, trade_date, symbol, quantity) VALUES (?, ?, ?, ?) "
                                      "ON CONFLICT (published_date, trade_date, symbol) DO UPDATE SET quantity = EXCLUDED.quantity, fetched_at = now()", rows)
            conn.commit()
            out["written"] += len(rows)
    # NSE is never shut for eight days in a row, so an unbroken run of 404s means the address changed.
    if not out["found"] and not stored and out["missing"] >= 8:
        raise NseFetchError(f"no file at all between {since} and {until}: the address may have changed")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", type=date.fromisoformat)
    ap.add_argument("--until", type=date.fromisoformat)
    ap.add_argument("--max-requests", type=int, default=20)
    args = ap.parse_args(argv)
    until = args.until or today_ist()
    client = NseClient(args.max_requests, 1.5, log_prefix=PREFIX)
    conn = connect()
    try:
        print(f"{PREFIX} done: {run(conn, client, args.since or until - timedelta(days=10), until)}")
        return 0
    except (BudgetExhausted, NseBlocked, NseFetchError) as exc:
        print(f"{PREFIX} stopped after {client.requests_made} requests: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
