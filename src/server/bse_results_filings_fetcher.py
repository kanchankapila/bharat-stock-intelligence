#!/usr/bin/env python3
"""BSE financial-results announcements -> nse_results_filings, for names NSE serves no results filings for.

NSE's legacy and integrated-filing routes return nothing for MCX, ABBOTINDIA and BAYERCROP although all
three are NSE-listed (AF-20261220-03 b). BSE's announcement feed carries their results with the time they
became public. Rows are marked period='BSE-Announcement' with consolidated='Unspecified': the feed does
not say which basis, so only the date and period end are usable.

    python bse_results_filings_fetcher.py                  # last 200 days (schedule this)
    python bse_results_filings_fetcher.py --since 2021-01-01
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import date, datetime, timedelta

import requests

from db_compat import connect
from nse_filings_common import IST, today_ist, windows

SYMBOLS = ("MCX", "ABBOTINDIA", "BAYERCROP")
PERIOD = "BSE-Announcement"
PREFIX = "[BSE-RESULTS]"
URL = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.bseindia.com/",
           "Accept": "application/json"}
MAX_PAGES = 10
# Some quarters are filed only as a board-meeting outcome, which the "Result" category does not return.
CATEGORIES = ("Result", "Board Meeting")

_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july",
                                       "august", "september", "october", "november", "december"), 1)}
_MONTH = "(" + "|".join(_MONTHS) + ")"
_DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
_QUARTER_ENDS = {(3, 31), (6, 30), (9, 30), (12, 31)}


def period_end_of(text: str) -> date | None:
    """The first quarter-end date written out in a headline, or None."""
    t = (text or "").lower()
    found = [(m.start(), m[2], m[1], m[3]) for m in re.finditer(rf"{_DAY}\s+{_MONTH},?\s+(\d{{4}})", t)]
    found += [(m.start(), m[1], m[2], m[3]) for m in re.finditer(rf"{_MONTH}\s+{_DAY},?\s+(\d{{4}})", t)]
    for _, month, day, year in sorted(found):
        if (_MONTHS[month], int(day)) in _QUARTER_ENDS:
            return date(int(year), _MONTHS[month], int(day))
    return None


def parse_rows(symbol: str, isin: str, items: list[dict]) -> list[dict]:
    rows = []
    for it in items:
        sub, text = it.get("SUBCATNAME"), f"{it.get('NEWSSUB') or ''} {it.get('HEADLINE') or ''}"
        if not (sub == "Financial Results" or (sub == "Outcome of Board Meeting" and "financial result" in text.lower())):
            continue
        end = period_end_of(text)
        if end is None or not it.get("NEWS_DT"):
            print(f"{PREFIX} {symbol}: no quarter end read from {it.get('NEWSSUB')!r}", file=sys.stderr)
            continue
        ts = datetime.fromisoformat(it["NEWS_DT"].split(".")[0]).replace(tzinfo=IST)
        rows.append({"symbol": symbol, "company_name": it.get("SLONGNAME"), "isin": isin, "period_end": end,
                     "period": PERIOD, "relating_to": "Original", "consolidated": "Unspecified",
                     "filing_ts": ts, "broadcast_ts": ts, "seq_number": str(it.get("NEWSID"))})
    return rows


def fetch_announcements(scripcode: str, start: date, end: date) -> list[dict]:
    """Results and board-meeting announcements for one scrip. Raises on a non-200 or non-JSON reply.
    BSE answers 400 for a window longer than a year, so it is asked one year at a time."""
    seen: dict[str, dict] = {}
    for category, (lo, hi) in ((c, w) for c in CATEGORIES for w in windows(start, end, 365)):
        for page in range(1, MAX_PAGES + 1):
            r = requests.get(URL, headers=HEADERS, timeout=30, params={
                "pageno": page, "strCat": category, "strPrevDate": f"{lo:%Y%m%d}", "strScrip": str(scripcode),
                "strSearch": "P", "strToDate": f"{hi:%Y%m%d}", "strType": "C", "subcategory": "-1"})
            r.raise_for_status()
            new = [it for it in (r.json().get("Table") or []) if str(it.get("NEWSID")) not in seen]
            time.sleep(1.0)
            if not new:
                break
            seen.update((str(it.get("NEWSID")), it) for it in new)
    return list(seen.values())


def write_rows(conn, rows: list[dict]) -> None:
    for r in rows:
        conn.execute(f"""INSERT INTO nse_results_filings ({", ".join(r)}) VALUES ({", ".join("?" for _ in r)})
                         ON CONFLICT (symbol, period_end, period, consolidated, broadcast_ts) DO NOTHING""",
                     tuple(r.values()))
    conn.commit()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", type=date.fromisoformat, help="window start (default: 200 days back)")
    args = ap.parse_args(argv)
    end = today_ist()
    start = args.since or end - timedelta(days=200)

    conn = connect()
    empty = []
    for symbol in SYMBOLS:
        ident = conn.execute("SELECT scripcode, isin FROM nse_stocks WHERE symbol = ?", (symbol,)).fetchone()
        items = fetch_announcements(ident[0], start, end) if ident and ident[0] else []
        rows = parse_rows(symbol, ident[1] if ident else None, items)
        write_rows(conn, rows)
        print(f"{PREFIX} {symbol}: {len(rows)} results announcements from {len(items)} items since {start}")
        if not rows:
            empty.append(symbol)
    conn.close()
    # A 200-day window always holds a results filing, so nothing for a symbol is a broken source.
    if empty:
        print(f"{PREFIX} nothing read for {empty}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
