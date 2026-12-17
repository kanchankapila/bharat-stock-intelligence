"""NSE symbol -> ISIN, from the exchange's own CM bhavcopy (AF-20261213-08).

The survivorship fill in backtester.py admits a bhavcopy-only symbol only when its ISIN says it
is an equity (INE...) and not the old ticker of a company stock_ohlcv already holds. Neither
nse_universe_history (no ISIN column) nor nse_stocks (current names only, and wrong for NIFTYBEES)
can say that, so the ISIN comes from the bhavcopy itself, one row per (symbol, isin).

Two file shapes, both with an ISIN column: legacy cm{DDMONYYYY}bhav.csv.zip (to 2024-06) and
UDiFF BhavCopy_NSE_CM_0_0_0_{YYYYMMDD}_F_0000.csv.zip (from 2024-01). --backfill samples two
sessions a month; --recent reads the newest session. Polite: one request a second.
"""
import argparse
import csv
import datetime as dt
import io
import time
import zipfile

import requests

from db_compat import connect

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.nseindia.com/"}
LEGACY = "https://archives.nseindia.com/content/historical/EQUITIES/{y}/{mon}/cm{d}bhav.csv.zip"
UDIFF = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip"
LEGACY_UNTIL = dt.date(2024, 7, 1)
PACE_SECONDS = 1.0


def _get(url):
    time.sleep(PACE_SECONDS)
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code != 200 or r.content[:2] != b"PK":
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    return z.read(z.namelist()[0]).decode("utf-8", "replace")


def parse(text: str, legacy: bool) -> list:
    """[(symbol, isin, series)] from one bhavcopy; rows without an ISIN are dropped."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        r = {k.strip(): v for k, v in r.items() if k}
        sym, isin, ser = (r["SYMBOL"], r["ISIN"], r["SERIES"]) if legacy else (r["TckrSymb"], r["ISIN"], r.get("SctySrs", ""))
        sym, isin = sym.strip().upper(), isin.strip().upper()
        if sym and isin:
            out.append((sym, isin, ser.strip()))
    return out


def fetch_day(d: dt.date) -> list:
    """Empty list on a day with no file (weekend, holiday, not published yet)."""
    if d < LEGACY_UNTIL:
        text = _get(LEGACY.format(y=d.year, mon=d.strftime("%b").upper(), d=d.strftime("%d%b%Y").upper()))
        if text:
            return parse(text, legacy=True)
    text = _get(UDIFF.format(ymd=d.strftime("%Y%m%d"))) if d >= dt.date(2024, 1, 1) else None
    return parse(text, legacy=False) if text else []


def upsert(conn, rows: list, day: dt.date) -> int:
    for sym, isin, ser in rows:
        conn.execute(
            """INSERT INTO nse_symbol_isin (symbol, isin, series, first_seen, last_seen)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (symbol, isin) DO UPDATE SET
                 first_seen = LEAST(nse_symbol_isin.first_seen, EXCLUDED.first_seen),
                 last_seen = GREATEST(nse_symbol_isin.last_seen, EXCLUDED.last_seen),
                 series = CASE WHEN EXCLUDED.last_seen >= nse_symbol_isin.last_seen
                               THEN EXCLUDED.series ELSE nse_symbol_isin.series END""",
            (sym, isin, ser, day, day))
    conn.commit()
    return len(rows)


def sample_days(start: dt.date, end: dt.date):
    """Per month, the first session found in days 1-11 and in days 15-26 (the caller probes in order)."""
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        for lo, hi in ((1, 11), (15, 26)):
            yield [d for d in (dt.date(y, m, n) for n in range(lo, hi + 1))
                   if d.weekday() < 5 and start <= d <= end]
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def backfill(conn, start: dt.date, end: dt.date) -> int:
    total = 0
    for window in sample_days(start, end):
        for d in window:
            rows = fetch_day(d)
            if rows:
                total += upsert(conn, rows, d)
                print(f"[nse_symbol_isin] {d} {len(rows)} rows", flush=True)
                break
        else:
            if window:
                print(f"[nse_symbol_isin] no file in {window[0]}..{window[-1]}", flush=True)
    return total


def recent(conn, today: dt.date = None, lookback: int = 7) -> int:
    today = today or dt.date.today()
    for n in range(lookback):
        d = today - dt.timedelta(days=n)
        if d.weekday() >= 5:
            continue
        rows = fetch_day(d)
        if rows:
            return upsert(conn, rows, d)
    raise RuntimeError(f"no CM bhavcopy found in the {lookback} days to {today}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", nargs=2, metavar=("START", "END"), help="YYYY-MM-DD YYYY-MM-DD")
    ap.add_argument("--recent", action="store_true")
    a = ap.parse_args()
    conn = connect()
    try:
        if a.backfill:
            n = backfill(conn, *(dt.date.fromisoformat(x) for x in a.backfill))
        elif a.recent:
            n = recent(conn)
        else:
            ap.error("give --backfill START END or --recent")
        print(f"[nse_symbol_isin] upserted {n} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
