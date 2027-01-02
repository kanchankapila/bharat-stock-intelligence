#!/usr/bin/env python3
"""
Check every 15-minute session against the exchange's own daily row, and replace what does not match (AF-20261224-92)
====================================================================================================================
Daily prices are corrected each evening from the official file (reconcile_stock_ohlcv_from_bhavcopy.py). The 15-minute
bars had no such referee: on 2026-12-24, 21% of random core stock-days did not match the exchange (volume missing,
empty prices, open and close exchanged), while keyless Upstox history matched on 2,339 of 2,340.

Bars captured during the session are provisional. After the bhavcopy lands this script asks, per stock and day:
Upstox, then MoneyControl, then the stored bars; the first that matches the exchange row is kept (`verified`). If the
vendors answered and nothing matches, the bars leave intraday_ohlcv and are kept in intraday_day_check.rejected_bars
(`bad`), so graders and models see a missing day, never a wrong one. If a vendor could not be reached the day stays
unchecked and the next run asks again, up to LOOKBACK_SESSIONS back.

Vendors back-adjust history for splits and bonuses; intraday_ohlcv is raw. A day that sits at exactly the stored
adjustment factor is scaled back before it is judged.

  python intraday_day_check.py                                          # last 5 sessions still unchecked (nightly)
  python intraday_day_check.py --from 2026-06-01 --to 2026-12-23 --dir D [--apply]   # history; dry run without --apply
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import intraday_fetcher as F
from db_compat import connect, executemany_batched
from hypertable_safe_write import _in_transaction
from signal_lifecycle import settle_same_day_exits

LOOKBACK_SESSIONS = 5
WORKERS = 4
IST = F._IST
UPSTOX_URL = "https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{isin}/minutes/15/{t}/{f}"
UPSTOX_TODAY_URL = "https://api.upstox.com/v3/historical-candle/intraday/NSE_EQ%7C{isin}/minutes/15"
UPSTOX_MAX_DAYS = 28      # the route serves one month per request
FIELDS = ("open", "high", "low", "close")
COLS = ("symbol", "datetime", *FIELDS, "volume", "vwap", "interval")


class VendorUnavailable(Exception):
    """No answer, as opposed to an answer without bars: the day must stay unchecked."""


def open_close_swapped(bars) -> bool:
    """A bar opens near the last bar's close. ET sends sessions with the two fields exchanged (AF-20261224-91)."""
    pairs = list(zip(bars, bars[1:]))
    as_sent = sum(abs(b["open"] - a["close"]) for a, b in pairs)
    exchanged = sum(abs(b["close"] - a["open"]) for a, b in pairs)
    return len(bars) >= 15 and exchanged < 0.8 * as_sent


def problem(bars, day) -> str | None:
    """Why these bars are not this exchange session; None when they are."""
    if not bars:
        return "no bars"
    if any(b[f] is None or b[f] <= 0 for b in bars for f in FIELDS):
        return "empty price"
    if any(b["volume"] is None or b["volume"] < 0 for b in bars):
        return "volume missing"             # the rest of the day can still pass the total below (AF-20270101-10)
    if len({b["datetime"] for b in bars}) < len(bars):
        return "two bars for one time"      # sent twice with different volumes: neither copy is proven (AF-20261229-03)
    if max(b["high"] for b in bars) > day["high"] * 1.01 or min(b["low"] for b in bars) < day["low"] * 0.99:
        return "outside the day's range"
    volume, expected = sum(b["volume"] for b in bars), day["volume"]
    # The exchange counts block trades; the vendors' tape leaves them out (AF-20261228-03).
    rest = (expected or 0) - (day.get("deals") or 0)
    if day.get("deals") and rest > 0 and abs(volume / rest - 1) <= 0.02:
        expected = rest
    if expected and not 0.7 * expected <= volume <= 1.1 * expected:
        return "volume differs"
    if day["open"] and abs(bars[0]["open"] / day["open"] - 1) > 0.01:
        return "first price is not the official open"
    # The official close averages the last half hour, so a thin stock's last trade can sit away from it. That is a
    # fault only when the tape is not complete.
    complete = expected and abs(volume / expected - 1) <= 0.02
    if not complete and abs(bars[-1]["close"] / day["close"] - 1) > 0.02:
        return "last price is not near the close"
    if open_close_swapped(bars):
        return "open and close exchanged"
    return None


def _get(url):
    for attempt in range(4):
        try:
            resp = F._http_get(url)
        except Exception as exc:
            if attempt == 3:
                raise VendorUnavailable(str(exc)) from exc
            time.sleep(2 * (attempt + 1))
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(30 if resp.status_code == 429 else 3)
            continue
        return resp
    raise VendorUnavailable(f"HTTP {resp.status_code}")


def fetch_upstox(isin, days) -> list:
    """[(epoch, o, h, l, c, v)] covering `days` (sorted ISO dates)."""
    today = dt.datetime.now(IST).date().isoformat()
    out, urls = [], []
    past = [d for d in days if d != today]
    while past:
        end = (dt.date.fromisoformat(past[0]) + dt.timedelta(days=UPSTOX_MAX_DAYS - 1)).isoformat()
        chunk = [d for d in past if d <= end]
        urls.append(UPSTOX_URL.format(isin=isin, f=chunk[0], t=chunk[-1]))
        past = past[len(chunk):]
    if today in days:
        urls.append(UPSTOX_TODAY_URL.format(isin=isin))     # the history address has nothing for the running date
    for url in urls:
        resp = _get(url)
        time.sleep(0.1)
        if resp.status_code == 400 and "Invalid Instrument key" in resp.text:
            return []
        if resp.status_code != 200:
            raise VendorUnavailable(f"HTTP {resp.status_code}")
        out += [(int(dt.datetime.fromisoformat(c[0]).timestamp()), *c[1:6]) for c in resp.json()["data"]["candles"]]
    return out


def fetch_mc(symbol, days) -> list:
    lo, hi = (int(dt.datetime.fromisoformat(d).replace(tzinfo=IST).timestamp()) for d in (days[0], days[-1]))
    sessions = (dt.date.fromisoformat(days[-1]) - dt.date.fromisoformat(days[0])).days * 5 // 7 + 2
    resp = _get(F._URL.format(scId=symbol.replace("&", "%26"), from_ts=lo, to_ts=hi + 86400,
                              countback=min(5000, sessions * 27)))
    time.sleep(0.3)
    if resp.status_code != 200:
        raise VendorUnavailable(f"HTTP {resp.status_code}")
    data = resp.json()
    return list(zip(*(data.get(k) or [] for k in "tohlcv")))


def sessions_from(candles, symbol, days, factors) -> dict:
    """{day: bars} on the raw price scale. `days` = {iso: exchange row}, `factors` = [(ex_date, factor)]."""
    by_day = defaultdict(list)
    for c in candles:
        by_day[dt.datetime.fromtimestamp(c[0], IST).date().isoformat()].append(c)
    out = {}
    for d, cs in by_day.items():
        if d not in days:
            continue
        factor = 1.0
        for ex, f in factors:
            if ex > d:
                factor *= f
        top = max((c[2] for c in cs if c[2]), default=None)
        if factor != 1.0 and top and abs(top / (days[d]["high"] * factor) - 1) <= 0.01:
            cs = [(c[0], *(x / factor if x else x for x in c[1:5]), round((c[5] or 0) * factor)) for c in cs]
        out[d] = F.parse_bars(dict(zip("tohlcv", map(list, zip(*cs)))), symbol, "15m")
    return out


def load_days(conn, lo, hi, symbols=None, unchecked_only=False) -> dict:
    """{symbol: {day: exchange row}} for active stocks the exchange says traded."""
    sql = """SELECT u.symbol, CAST(u.date AS text), u.open, u.high, u.low, u.close, u.volume,
                    (SELECT GREATEST(SUM(quantity) FILTER (WHERE buy_sell = 'BUY'), SUM(quantity) FILTER (WHERE buy_sell = 'SELL'))
                     FROM nse_bulk_block_deals d WHERE d.symbol = u.symbol AND d.trade_date = u.date)
             FROM nse_universe_history u JOIN nse_stocks n ON n.symbol = u.symbol AND n.status = 'ACTIVE'
             WHERE u.date >= ? AND u.date <= ? AND u.volume > 0 AND u.high > 0 AND u.low > 0 AND u.close > 0"""
    params = [lo, hi]
    if symbols:
        sql += f" AND u.symbol IN ({','.join('?' * len(symbols))})"
        params += symbols
    if unchecked_only:
        sql += """ AND NOT EXISTS (SELECT 1 FROM intraday_day_check k WHERE k.symbol = u.symbol
                   AND k.trade_date = u.date AND k.status = 'verified')"""
    out = defaultdict(dict)
    for s, d, *row in conn.execute(sql + " ORDER BY u.symbol, u.date", tuple(params)).fetchall():
        out[s][d] = {k: float(v) if v is not None else None for k, v in zip((*FIELDS, "volume", "deals"), row)}
    return dict(out)


def stored_bars(conn, symbol, days) -> dict:
    lo = dt.datetime.fromisoformat(min(days)).replace(tzinfo=IST)
    hi = dt.datetime.fromisoformat(max(days)).replace(tzinfo=IST) + dt.timedelta(days=1)
    out = defaultdict(list)
    for r in conn.execute(f"SELECT {', '.join(COLS)} FROM intraday_ohlcv WHERE symbol = ? AND interval = '15m' "
                          "AND datetime >= ? AND datetime < ? ORDER BY datetime",
                          (symbol, lo.isoformat(), hi.isoformat())).fetchall():
        b = dict(zip(COLS, tuple(r)))
        when = F._parse_db_dt(b["datetime"]).astimezone(IST)
        b["datetime"] = when.strftime("%Y-%m-%dT%H:%M:%S+05:30")
        if when.date().isoformat() in days:
            out[when.date().isoformat()].append(b)
    return out


def _same(a, b) -> bool:
    key = lambda bars: [(x["datetime"], *(round(x[f] or 0, 4) for f in FIELDS), x["volume"] or 0) for x in bars]
    return key(a) == key(b)


def decide(symbol, isin, days, factors, stored, fetchers) -> list:
    """[(day, status, source, reason, new bars or None)]; None = leave the stored bars. Unchecked days are absent."""
    left, out, reasons, unreachable = dict(days), [], {}, False
    for source, fetch in fetchers:
        if not left or (source == "UPSTOX" and not isin):
            continue
        try:
            got = sessions_from(fetch(isin if source == "UPSTOX" else symbol, sorted(left)), symbol, left, factors)
        except VendorUnavailable:
            unreachable = True
            continue
        for d in list(left):
            why = problem(got.get(d), left[d])
            if why is None:
                out.append((d, "verified", source, None, None if _same(got[d], stored.get(d, [])) else got[d]))
                del left[d]
            elif why != "no bars" or d not in reasons:
                reasons[d] = f"{source}: {why}"
    for d, row in left.items():
        why = problem(stored.get(d), row)
        if why is None:
            out.append((d, "verified", "live", reasons.get(d), None))
        elif not unreachable:
            out.append((d, "bad", None, f"stored: {why}; {reasons.get(d, 'no vendor asked')}", []))
    return out


def write(conn, symbol, verdicts, stored) -> None:
    def work():
        for d, status, source, reason, bars in verdicts:
            if bars is not None:
                a = dt.datetime.fromisoformat(d).replace(tzinfo=IST)
                conn.execute("DELETE FROM intraday_ohlcv WHERE symbol = ? AND interval = '15m' AND datetime >= ? "
                             "AND datetime < ?", (symbol, a.isoformat(), (a + dt.timedelta(days=1)).isoformat()))
        fresh = [tuple(b[c] for c in COLS) for v in verdicts for b in v[4] or ()]
        if fresh:
            executemany_batched(conn, f"INSERT INTO intraday_ohlcv ({', '.join(COLS)}) "
                                      f"VALUES ({', '.join('?' * len(COLS))})", fresh)
        executemany_batched(conn, """
            INSERT INTO intraday_day_check (symbol, trade_date, status, source, reason, rejected_bars, checked_at)
            VALUES (?, ?, ?, ?, ?, CAST(? AS jsonb), now())
            ON CONFLICT (symbol, trade_date) DO UPDATE SET status = excluded.status, source = excluded.source,
              reason = excluded.reason, checked_at = excluded.checked_at,
              rejected_bars = COALESCE(excluded.rejected_bars, intraday_day_check.rejected_bars)
        """, [(symbol, d, status, source, reason,
               json.dumps(stored[d], default=str) if status == "bad" and stored.get(d) else None)
              for d, status, source, reason, _ in verdicts])
    _in_transaction(conn, work)


def _cached(directory, source, fetch):
    """History runs fetch once: the dry run stores each vendor answer and --apply reads the same answer."""
    def get(key, days):
        path = os.path.join(directory, "fetch", f"{source}_{key}.json.gz")
        if os.path.exists(path):
            with gzip.open(path, "rt") as f:
                got = json.load(f)
            if set(days) <= set(got["days"]):
                return got["candles"]
        candles = fetch(key, days)
        with gzip.open(path + ".tmp", "wt") as f:
            json.dump({"days": days, "candles": candles}, f)
        os.replace(path + ".tmp", path)
        return candles
    return get


def _backup(directory, symbol, verdicts, stored) -> None:
    rows = [b for v in verdicts if v[4] is not None for b in stored.get(v[0], ())]
    path = os.path.join(directory, "before", f"{symbol}.csv.gz")
    if rows and not os.path.exists(path):       # a second --apply must not overwrite the first original
        with gzip.open(path + ".tmp", "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLS)
            w.writerows([b[c] for c in COLS] for b in rows)
        os.replace(path + ".tmp", path)


def run(conn, lo, hi, symbols=None, apply=True, directory=None, unchecked_only=True) -> dict:
    work = load_days(conn, lo, hi, symbols, unchecked_only)
    isins = dict(tuple(r) for r in conn.execute("SELECT symbol, isin FROM nse_stocks").fetchall())
    factors = defaultdict(list)
    for s, ex, f in conn.execute("SELECT symbol, CAST(ex_date AS text), factor FROM ohlcv_adjustment_factors "
                                 "WHERE ex_date > ?", (lo,)).fetchall():
        if f and ex <= dt.datetime.now(IST).date().isoformat():
            factors[s].append((ex, float(f)))
    fetchers = [("UPSTOX", fetch_upstox), ("MC", fetch_mc)]
    if directory:
        for sub in ("fetch", "before"):
            os.makedirs(os.path.join(directory, sub), exist_ok=True)
        fetchers = [(n, _cached(directory, n, f)) for n, f in fetchers]
    conn.rollback()
    counts, total = Counter(), sum(map(len, work.values()))
    names = sorted(work)
    with ThreadPoolExecutor(WORKERS) as pool:
        for at in range(0, len(names), 40):       # 40 symbols of bars in memory at a time
            block = names[at:at + 40]
            stored = {s: stored_bars(conn, s, work[s]) for s in block}
            conn.rollback()
            for s, verdicts in zip(block, pool.map(
                    lambda s: decide(s, isins.get(s), work[s], factors[s], stored[s], fetchers), block)):
                for d, status, source, reason, bars in verdicts:
                    before = problem(stored[s].get(d), work[s][d])
                    counts[f"{status} {source or ''}".strip()] += 1
                    if bars:
                        counts["replaced: stored was " + (before or "close, not equal")] += 1
                if apply and verdicts:
                    if directory:
                        _backup(directory, s, verdicts, stored[s])
                    write(conn, s, verdicts, stored[s])
            if at % 400 == 0:
                print(f"  {at + len(block)}/{len(names)} stocks", flush=True)
    decided = sum(v for k, v in counts.items() if k.startswith(("verified", "bad")))
    return {"stock_days": total, "unchecked": total - decided, **dict(sorted(counts.items()))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="lo")
    ap.add_argument("--to", dest="hi")
    ap.add_argument("--dir", help="history run: vendor answers and the rows as they were before the write")
    ap.add_argument("--symbols", nargs="+")
    ap.add_argument("--apply", action="store_true", help="history run: write (default dry run)")
    a = ap.parse_args()
    if bool(a.lo) != bool(a.dir):
        ap.error("--from and --dir go together: a history write must leave the old rows behind")
    conn = connect()
    try:
        today = dt.datetime.now(IST).date().isoformat()
        if a.lo:
            lo, hi = a.lo, a.hi or today
            result = run(conn, lo, hi, a.symbols, a.apply, a.dir, unchecked_only=a.apply)
        else:
            days = [str(r[0]) for r in conn.execute("SELECT DISTINCT date FROM nse_universe_history WHERE date <= ? "
                                                    "ORDER BY date DESC LIMIT ?", (today, LOOKBACK_SESSIONS)).fetchall()]
            if not days:
                print("[intraday_day_check] no exchange file stored", file=sys.stderr)
                return 1
            lo, hi = min(days), max(days)
            result = run(conn, lo, hi, a.symbols)
        if a.apply or not a.lo:
            result["same_day_exits_settled"] = settle_same_day_exits(conn, lo, hi)
    finally:
        conn.close()
    print(f"[intraday_day_check] {json.dumps(result)}")
    # A vendor outage leaves days for the next run; most of them unanswered is a failed run.
    return 1 if result["stock_days"] and result["unchecked"] > 0.2 * result["stock_days"] else 0


if __name__ == "__main__":
    sys.exit(main())
