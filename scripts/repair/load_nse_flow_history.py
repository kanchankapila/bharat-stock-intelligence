"""AF-20261228-04: make fii_dii_flow.fii_net NSE's daily cash figure on every date, not only from 2026-09-17.

Before that date the column held the NSDL figure (TradeBrains, InvestSights), a different series. Trendlyne's month page
lists NSE's figure with both legs back to 2015. This moves the NSDL figure to its own column, fii_equity, and writes
Trendlyne's six values in its place. Rows NSE itself supplied are never touched. A date Trendlyne lacks loses its fii_net:
a gap is honest, a figure from the other series is not.

Dates inside the market-regime model's 120-day input window are left for a later run: that model is frozen until its
forward test ends, and on 2 of 62 replayed dates a new input changed its label. Run again once 2026-09-16 is over 120 days old.

    python scripts/repair/load_nse_flow_history.py --pages DIR --fetch 200    # one page per 25 s, resumes, stops at a refusal
    python scripts/repair/load_nse_flow_history.py --pages DIR                # dry-run
    python scripts/repair/load_nse_flow_history.py --pages DIR --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import calendar
import datetime as dt
import gzip
import html
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

URL = "https://trendlyne.com/macro-data/fii-dii/latest/cash-pastmonth/{:%d-%b-%Y}"
FIRST, NSE_SINCE = dt.date(2015, 1, 1), "2026-09-17"
REGIME_WINDOW_DAYS = 120  # regime_detector._label_day, lookback_days
HEADERS = ["date", "FII Gross Purchase", "FII Gross Sales", "FII Net Purchase / Sales",
           "DII Net Purchase / Sales", "DII Gross Sales", "DII Gross Purchase"]
_TABLE, _DATE = re.compile(r'data-jsondata="([^"]*)"'), re.compile(r"\d{4}-\d\d-\d\d")
_OURS = "source IN ('tradebrains', 'investsights')"


def fetch(pages: Path, limit: int, pause: float = 25.0) -> bool:
    """Trendlyne rations requests per address and shares that ration with the scheduled jobs: one at a time, no retry."""
    from curl_cffi import requests
    s, n, last = requests.Session(impersonate="chrome"), 0, dt.date.fromisoformat(NSE_SINCE)
    y, m = last.year, last.month
    while (y, m) >= (FIRST.year, FIRST.month) and n < limit:
        d = dt.date(y, m, calendar.monthrange(y, m)[1])
        while d.weekday() > 4:
            d -= dt.timedelta(1)
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        out = pages / f"{d:%Y-%m}.html.gz"
        if out.exists():
            continue
        if n:
            time.sleep(pause)
        r = s.get(URL.format(d), timeout=40)
        n += 1
        if r.status_code != 200 or not parse_page(r.text)[0]:
            print(f"STOPPED at {d}: HTTP {r.status_code}, no daily cash table")
            return False
        out.write_bytes(gzip.compress(r.text.encode("utf8")))
    return True


def parse_page(page: str):
    """(daily, monthly) as {date: (fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net)} in crore.

    The page holds 16 tables and the FII/DII cash pair is found by its headers; the daily one of the two has a
    "Last 30 Days" row. A day with a blank, or whose buy minus sell is not its net, is dropped; a month's total is kept as
    printed (May 2025 has one wrong cell, its net is right).
    """
    daily, monthly = {}, {}
    for raw in _TABLE.findall(page):
        t = json.loads(html.unescape(raw))
        if t.get("headers", [])[:7] != HEADERS:
            continue
        out = daily if any(r[0] == "Last 30 Days" for r in t["data"]) else monthly
        for day, *v in (r[:7] for r in t["data"]):
            if not _DATE.fullmatch(str(day)) or not all(isinstance(x, (int, float)) for x in v):
                continue
            fb, fs, fn, dn, ds, db = map(float, v)
            if out is monthly or (fb and db and abs(fb - fs - fn) <= 1 and abs(db - ds - dn) <= 1):
                out[day] = (fb, fs, fn, db, ds, dn)
    return daily, monthly


def read_pages(pages: Path):
    """(days, problems). A problem is a day two pages disagree on, or a month whose days do not add up to its total."""
    days, totals, problems, months = {}, {}, [], set()
    for p in sorted(pages.glob("*.html.gz")):
        months.add(p.name[:7])
        daily, monthly = parse_page(gzip.decompress(p.read_bytes()).decode("utf8"))
        problems += [f"{d}: two pages disagree" for d in daily.keys() & days.keys()
                     if max(abs(a - b) for a, b in zip(daily[d], days[d])) > 1]
        days.update(daily)
        totals.update({d[:7]: v for d, v in monthly.items()})
    for mon in sorted(months):
        got = [sum(c) for c in zip(*(v for d, v in days.items() if d[:7] == mon))]
        if mon not in totals or not got or max(abs(got[i] - totals[mon][i]) for i in (2, 5)) > 5:
            problems.append(f"{mon}: days do not add up to the month's total")
    return days, problems


def plan_from(days: dict, today: dt.date):
    def plan(conn):
        stop = min(NSE_SINCE, str(today - dt.timedelta(REGIME_WINDOW_DAYS)))
        have = {str(d)[:10]: s for d, s in conn.execute("SELECT CAST(date AS TEXT), source FROM fii_dii_flow WHERE date < ?", (stop,)).fetchall()}
        ops = []
        for d in sorted(d for d in days if d < stop):
            v = days[d]
            if d not in have:
                ops.append(Op(f"new day {d[:4]}", "insert", "SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM fii_dii_flow WHERE date = ?)",
                              "INSERT INTO fii_dii_flow (date, fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net, source, fetched_at) "
                              f"SELECT ?, {', '.join(map(repr, v))}, 'trendlyne', now()", (d,)))
            elif have[d] in ("tradebrains", "investsights"):
                ops.append(Op(f"NSE figure written {d[:4]}", "update", f"SELECT count(*) FROM fii_dii_flow WHERE date = ? AND {_OURS}",
                              "UPDATE fii_dii_flow SET fii_equity = COALESCE(fii_equity, fii_net), "
                              f"(fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net) = {v}, source = 'trendlyne', fetched_at = now() "
                              f"WHERE date = ? AND {_OURS}", (d,)))
        gone = [d for d, s in have.items() if d not in days and s in ("tradebrains", "investsights")]
        for d in gone:
            ops.append(Op(f"no NSE figure, fii_net blanked {d[:4]}", "update",
                          f"SELECT count(*) FROM fii_dii_flow WHERE date = ? AND {_OURS} AND fii_net IS NOT NULL",
                          "UPDATE fii_dii_flow SET fii_equity = COALESCE(fii_equity, fii_net), fii_buy = NULL, fii_sell = NULL, fii_net = NULL "
                          f"WHERE date = ? AND {_OURS} AND fii_net IS NOT NULL", (d,)))
        left = sorted(d for d in days if stop <= d < NSE_SINCE)
        return ops, [f"left for a later run, inside the regime model's window: {left[0]} to {left[-1]}"] if left else []
    return plan


def main(argv=None, conn=None, today=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--pages", type=Path, required=True, help="folder of saved month pages")
    ap.add_argument("--fetch", type=int, metavar="N", help="download up to N missing pages, then stop")
    args = ap.parse_args(argv)
    if args.fetch:
        return 0 if fetch(args.pages, args.fetch) else 2
    days, problems = read_pages(args.pages)
    if problems or not days:
        print("REFUSED:", "; ".join(problems) or "no pages")
        return 2
    return run(args, conn, plan_from(days, today or dt.date.today()))


if __name__ == "__main__":
    raise SystemExit(main())
