"""Fill three gaps from NSE's own daily files (owner's yes 2027-01-02).

limits (AF-20270101-14): mc_pricefeed_daily holds another company's row, or none, for about 110 wrongly mapped names until
    autumn 2026. A limit that cannot belong to the stock is replaced, and a missing one is filled, from NSE's price band
    file times NSE's previous close. A limit that merely differs (a band changed that day) is kept. Nothing is derived on
    an ex-date, when the exchange works from another base price, or for a stock without a fixed band (F&O).
diwali (AF-20270101-13): the one-hour session of 2026-11-08, for every stock stored on both neighbouring sessions, put on
    the stored price basis with the ratio those two sessions share. Refused when the ratio differs between them.
dividends (AF-20270102-03): cash dividends NSE lists since 2021 with none stored within five days, on today's share basis.

FILES holds sec/<date>.csv (sec_list), bhav/<date>.zip (BhavCopy_NSE_CM) and ca/*.json (corporates-corporateActions).

    python scripts/repair/fill_from_nse_files.py limits FILES_DIR                # dry-run
    python scripts/repair/fill_from_nse_files.py diwali FILES_DIR --apply --dump-path <dump>
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

DIWALI, BEFORE, AFTER = "2026-11-08", "2026-11-06", "2026-11-09"
SERIES = ("EQ", "BE", "BZ")


def bars(files: Path, day: str) -> dict:
    """symbol -> (series, previous close, open, high, low, close, volume), as traded."""
    z = zipfile.ZipFile(files / "bhav" / f"{day}.zip")
    rows = csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf8", "replace")))
    return {r["TckrSymb"]: (r["SctySrs"], *(float(r[c] or 0) for c in ("PrvsClsgPric", "OpnPric", "HghPric", "LwPric", "ClsPric", "TtlTradgVol")))
            for r in rows if r["SctySrs"] in SERIES}


def bands(files: Path, day: str) -> dict:
    """(symbol, series) -> band in percent; a stock without a fixed band is absent."""
    rows = csv.DictReader(io.StringIO((files / "sec" / f"{day}.csv").read_text("utf8", "replace")))
    return {(r["Symbol"].strip(), r["Series"].strip()): float(r["Band"]) for r in rows if r["Band"].strip().replace(".", "", 1).isdigit()}


def ex_dates(files: Path) -> set:
    out = set()
    for p in (files / "ca").glob("*.json"):
        for r in json.loads(p.read_text("utf8")):
            try:
                out.add((r["symbol"].strip().upper(), datetime.strptime(r["exDate"], "%d-%b-%Y").date().isoformat()))
            except (ValueError, TypeError, KeyError):
                continue
    return out


def limits(prev: float, band: float) -> tuple[float, float]:
    """NSE's price band around the previous close, rounded inwards to the tick."""
    tick = next((t for top, t in ((250, .01), (1000, .05), (5000, .1), (10000, .5), (20000, 1.0)) if prev < top), 5.0)
    up, low = prev * (1 + band / 100), prev * (1 - band / 100)
    return round(math.floor(up / tick + 1e-6) * tick, 2), round(math.ceil(low / tick - 1e-6) * tick, 2)


def decide(bar, band, ex_date: bool, upper, lower):
    """('keep' | 'fill' | 'replace' | 'empty', new upper, new lower) for one stored row."""
    _, prev, _, high, low, close, _ = bar
    stored = upper is not None and lower is not None
    slack = max(0.06, prev * 0.002)
    foreign = stored and (abs((upper + lower) / 2 / prev - 1) > 0.01 or high > upper + slack or low < lower - slack)
    # On an ex-date only a limit from another price world is certainly wrong.
    certain = stored and not (0.5 < (upper + lower) / 2 / close < 2)
    if ex_date or band is None:
        return ("empty", None, None) if certain else ("keep", upper, lower)
    up, lo = limits(prev, band)
    if high > up + slack or low < lo - slack:
        return ("empty", None, None) if certain else ("keep", upper, lower)
    if not stored:
        return "fill", up, lo
    return ("replace", up, lo) if foreign else ("keep", upper, lower)


_SET = ("FROM (SELECT unnest(CAST(? AS text[])) AS s, unnest(CAST(? AS real[])) AS u, unnest(CAST(? AS real[])) AS l, "
        "unnest(CAST(? AS real[])) AS d) v WHERE t.symbol = v.s AND t.date = CAST(? AS date)")


def plan_limits(files: Path):
    def plan(conn):
        ex, ops, short = ex_dates(files), [], []
        days = [str(r[0])[:10] for r in conn.execute("SELECT DISTINCT date FROM mc_pricefeed_daily ORDER BY 1").fetchall()]
        for day in days:
            if not (files / "sec" / f"{day}.csv").exists() or not (files / "bhav" / f"{day}.zip").exists():
                short.append(day)
                continue
            b, pct, todo, copies = bars(files, day), bands(files, day), {}, []
            for s, u, lo, dist, copy in conn.execute(
                    "SELECT p.symbol, p.upper_circuit, p.lower_circuit, p.circuit_dist_pct, t.mc_circuit_dist_pct FROM mc_pricefeed_daily p "
                    "LEFT JOIN technical_signals t ON t.symbol = p.symbol AND t.date = p.date WHERE p.date = CAST(? AS date)", (day,)).fetchall():
                if s not in b or b[s][1] <= 0 or b[s][5] <= 0:
                    continue
                band, moved = pct.get((s, b[s][0])), (s, day) in ex
                what, up, low = decide(b[s], band, moved, u, lo)
                if what != "keep":
                    dist = None if up is None else round((up - b[s][5]) / b[s][5] * 100, 2)
                    todo.setdefault(what, []).append((s, up, low, dist))
                # The signal row holds a copy, sometimes another session's, so it can be wrong where the price row is right.
                if copy is not None and (what == "empty" or (band and not moved and dist is not None and abs(copy - dist) > 0.02)):
                    copies.append((s, up, low, dist))
            for what, rows in todo.items():
                params = (*map(list, zip(*rows)), day)
                ops.append(Op(f"limit {what} {day[:7]}", "update", f"SELECT count(*) FROM mc_pricefeed_daily t, {_SET[5:]}",
                              f"UPDATE mc_pricefeed_daily t SET upper_circuit = v.u, lower_circuit = v.l, circuit_dist_pct = v.d {_SET}", params))
            if copies:
                ops.append(Op(f"signal copy {day[:7]}", "update", f"SELECT count(*) FROM technical_signals t, {_SET[5:]}",
                              f"UPDATE technical_signals t SET mc_circuit_dist_pct = v.d {_SET}", (*map(list, zip(*copies)), day)))
        return ops, [f"{len(short)} stored days without an NSE session, left alone: {', '.join(short)}"] if short else []
    return plan


def plan_diwali(files: Path):
    def plan(conn):
        raw = {d: bars(files, d) for d in (BEFORE, DIWALI, AFTER)}
        stored = {d: {r[0]: (float(r[1]), r[2]) for r in conn.execute(
            "SELECT symbol, close, adjustment_basis FROM stock_ohlcv WHERE date = ? AND close > 0 AND COALESCE(is_suspect, 0) = 0", (d,)).fetchall()}
            for d in (BEFORE, AFTER)}
        ops, uneven = [], []
        for s, (_, _, o, h, lo, c, v) in raw[DIWALI].items():
            if c <= 0 or any(s not in side for side in (stored[BEFORE], stored[AFTER], raw[BEFORE], raw[AFTER])):
                continue
            before, after = (stored[d][s][0] / raw[d][s][5] for d in (BEFORE, AFTER))
            if abs(before / after - 1) > 0.005:
                uneven.append(s)
                continue
            ops.append(Op("Diwali session", "insert", "SELECT 1 - count(*) FROM stock_ohlcv WHERE symbol = ? AND date = ?",
                          "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect, adjustment_basis) "
                          f"SELECT ?, ?, {', '.join(repr(round(x * after, 4)) for x in (o, h, lo, c))}, {round(v / after)}, 0, "
                          f"{'NULL' if stored[AFTER][s][1] is None else repr(stored[AFTER][s][1])} ON CONFLICT DO NOTHING", (s, DIWALI)))
        whole = len(ops) >= 0.9 * len(set(stored[BEFORE]) & set(raw[BEFORE]))
        notes = [f"{len(ops)} stocks; {len(uneven)} left out, price basis differs between the two neighbours: {', '.join(uneven[:20])}"]
        if not whole:
            return [], notes + ["REFUSED: under 90% of the stocks stored the session before. A part of this session blanks every 20-day window."]
        return ops, notes
    return plan


def amount(subject: str) -> float:
    """Rupees per share, adding up 'Dividend - Rs 3 Per Share/ Special Dividend - Rs 2.50 Per Share'."""
    return round(sum(float(x) for x in re.findall(r"\bR[es]\.?\s*(\d*\.?\d+)", subject, re.IGNORECASE)), 4)


def plan_dividends(files: Path):
    def plan(conn):
        known, today, rows, silent = {r[0] for r in conn.execute("SELECT symbol FROM nse_stocks").fetchall()}, date.today(), {}, []
        for p in sorted((files / "ca").glob("*.json")):
            for r in json.loads(p.read_text("utf8")):
                s, text = (r.get("symbol") or "").strip().upper(), r.get("subject") or ""
                if s not in known or "dividend" not in text.lower():
                    continue
                try:
                    ex = datetime.strptime(r["exDate"], "%d-%b-%Y").date()
                except (ValueError, TypeError, KeyError):
                    continue
                if date(2021, 1, 1) <= ex <= today:
                    rows.setdefault((s, ex), set()).add(text)
        held = {}
        for s, d in conn.execute("SELECT symbol, ex_date FROM corporate_actions WHERE action_type LIKE 'DIVIDEND%'").fetchall():
            held.setdefault(s, []).append(date.fromisoformat(str(d)[:10]))
        ops = []
        for (s, ex), texts in sorted(rows.items()):
            if any(abs((d - ex).days) <= 5 for d in held.get(s, ())):
                continue
            paid = sum(map(amount, texts))
            if paid <= 0:
                silent.append(f"{s} {ex}")
                continue
            for (f,) in conn.execute("SELECT factor FROM ohlcv_adjustment_factors WHERE symbol = ? AND ex_date > ? AND ex_date <= CURRENT_DATE AND factor > 0", (s, ex)).fetchall():
                paid *= float(f)
            # Specials too: outcome_resolver reads action_type 'DIVIDEND' only, and yfinance files them so.
            ops.append(Op("dividend", "insert", "SELECT 1 - count(*) FROM corporate_actions WHERE symbol = ? AND ex_date = ? AND action_type = 'DIVIDEND'",
                          "INSERT INTO corporate_actions (symbol, ex_date, action_type, amount, source, ingested_at) "
                          f"SELECT ?, ?, 'DIVIDEND', {round(paid, 4)}, 'NSE_HIST', NOW() ON CONFLICT DO NOTHING", (s, ex.isoformat())))
        return ops, [f"{len(silent)} without an amount in NSE's text, left out: {', '.join(silent)}"] if silent else []
    return plan


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("what", choices=tuple(PLANS))
    ap.add_argument("files", type=Path)
    args = ap.parse_args(argv)
    return run(args, conn, PLANS[args.what](args.files))


PLANS = {"limits": plan_limits, "diwali": plan_diwali, "dividends": plan_dividends}


if __name__ == "__main__":
    raise SystemExit(main())
