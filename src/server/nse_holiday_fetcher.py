#!/usr/bin/env python3
"""Load NSE's official trading-holiday list into market_holidays.

`data_integrity_repair.py --holidays` derives holidays from days with no bars, so it can only
describe the past. This reads the exchange's own list, which is what supplies FUTURE dates.
NSE publishes the next year's list in December; until then the response simply holds no dates
for it and the run is a no-op (dq check `market-holidays-next-year` warns from mid-December).

Only the cash-market segment (`CM`) is read. Weekend entries are skipped: every reader already
treats Saturday and Sunday as closed, and the table holds weekday closures only.

Run daily: python nse_holiday_fetcher.py [--dry-run]
"""

import argparse
import datetime
import sys

from asm_gsm_fetcher import _nse_session
from db_compat import connect

HOLIDAY_URL = "https://www.nseindia.com/api/holiday-master?type=trading"
SEGMENT = "CM"
# NSE lists 14-20 cash-market holidays a year. Fewer than this is a truncated response, and must
# not be trusted to say that a stored date is no longer a holiday.
MIN_FULL_YEAR = 10


def parse_holidays(payload) -> dict[datetime.date, str]:
    """{date: description} for the cash segment, weekends included. Raises on an unknown shape."""
    rows = payload.get(SEGMENT) if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"holiday-master has no {SEGMENT} list")
    return {
        datetime.datetime.strptime(r["tradingDate"], "%d-%b-%Y").date(): (r.get("description") or "").strip()
        for r in rows
    }


def fetch_holidays(session=None) -> dict[datetime.date, str]:
    session = session or _nse_session()
    resp = session.get(HOLIDAY_URL, timeout=20)
    resp.raise_for_status()
    return parse_holidays(resp.json())


def sync_holidays(conn, official: dict[datetime.date, str], today: datetime.date) -> tuple[list, list]:
    """Insert missing weekday holidays; drop FUTURE stored dates NSE no longer lists.

    The drop matters because moon-dependent holidays move after the list is published, and a
    leftover date would make every reader treat a real session as closed. Past dates are never
    touched. Returns (added, removed).
    """
    stored = {datetime.date.fromisoformat(str(r[0])[:10]) for r in conn.execute(
        "SELECT date FROM market_holidays WHERE exchange = ?", ("NSE",)).fetchall()}
    weekdays = {d: desc for d, desc in official.items() if d.weekday() < 5}
    added = sorted(set(weekdays) - stored)
    for d in added:
        conn.execute(
            "INSERT INTO market_holidays (date, exchange, description) VALUES (?, ?, ?) "
            "ON CONFLICT (date, exchange) DO NOTHING", (d.isoformat(), "NSE", weekdays[d]))

    per_year: dict[int, int] = {}
    for d in official:
        per_year[d.year] = per_year.get(d.year, 0) + 1
    removed = sorted(d for d in stored
                     if d > today and d not in official and per_year.get(d.year, 0) >= MIN_FULL_YEAR)
    for d in removed:
        conn.execute("DELETE FROM market_holidays WHERE exchange = ? AND date = ?", ("NSE", d.isoformat()))
    conn.commit()
    return added, removed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Fetch and print only")
    args = parser.parse_args()

    try:
        official = fetch_holidays()
    except Exception as e:
        print(f"[Holidays] NSE holiday-master fetch failed: {e}", file=sys.stderr)
        return 1

    years = sorted({d.year for d in official})
    print(f"[Holidays] NSE lists {len(official)} cash-market holidays for {years}")
    if args.dry_run:
        for d, desc in sorted(official.items()):
            print(f"  {d} {d:%a} {desc}")
        return 0

    conn = connect()
    try:
        added, removed = sync_holidays(conn, official, datetime.date.today())
    finally:
        conn.close()
    print(f"[Holidays] added {[str(d) for d in added]}, removed {[str(d) for d in removed]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
