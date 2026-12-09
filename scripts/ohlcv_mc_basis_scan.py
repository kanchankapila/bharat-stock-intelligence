#!/usr/bin/env python3
"""Read-only scan: stock_ohlcv closes against MoneyControl's adjusted daily series.

MoneyControl's techCharts daily history is split/bonus/demerger-adjusted (price and volume),
not dividend-adjusted. The ratio stored_close / mc_close should therefore be constant between
corporate actions, or drift in small steps where stored rows carry yfinance's dividend
adjustment. A JUMP in that ratio between consecutive common dates is a basis error in one of
the two series:

  spike   the ratio jumps and returns within --max-spike bars (TRENT's single bars at 0.668x)
  stretch the ratio jumps and returns later (TMPV 2025-06-02..2025-10-13 on another basis)
  seam    the ratio jumps and never returns (a history left on the pre-split basis)

Writes nothing to the database. Output: one CSV row per break.

    backend-python/venv/bin/python scripts/ohlcv_mc_basis_scan.py --symbols TRENT,TMPV
    backend-python/venv/bin/python scripts/ohlcv_mc_basis_scan.py --out research/out/basis_scan.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from itertools import islice

DEFAULT_TOL = 0.03
DEFAULT_MAX_SPIKE = 3
TICK_FLOOR = 0.10  # two Rs 0.05 ticks; below this a price disagreement is rounding, not basis


def _valid_prices(stored, reference):
    return (stored is not None and reference is not None and math.isfinite(stored) and math.isfinite(reference)
            and stored > 0 and reference > 0)


def find_basis_breaks(rows, tol: float = DEFAULT_TOL, max_spike: int = DEFAULT_MAX_SPIKE) -> list[dict]:
    """rows: (date, stored_close, mc_close), sorted by date, common dates only."""
    pts = [(d, math.log(a / b), math.log1p(max(tol, TICK_FLOOR / b)))
           for d, a, b in rows if _valid_prices(a, b)]
    breaks, i = [], 1
    while i < len(pts):
        base = pts[i - 1][1]
        if abs(pts[i][1] - base) <= pts[i][2]:
            i += 1
            continue
        j = next((k for k in range(i + 1, len(pts)) if abs(pts[k][1] - base) <= pts[k][2]), None)
        if j is None:
            breaks.append({"kind": "seam", "start": pts[i][0], "end": pts[-1][0], "n_bars": len(pts) - i,
                           "ratio": math.exp(pts[i][1] - base)})
            i += 1
            continue
        inside = sorted(p[1] for p in pts[i:j])
        breaks.append({"kind": "spike" if j - i <= max_spike else "stretch", "start": pts[i][0],
                       "end": pts[j - 1][0], "n_bars": j - i,
                       "ratio": math.exp(inside[len(inside) // 2] - base)})
        i = j + 1
    return breaks


def _stored_closes(symbol: str):
    from db_compat import read_df

    df = read_df("SELECT date, close FROM stock_ohlcv WHERE symbol = ? ORDER BY date", (symbol,))
    return {str(d)[:10]: float(c) for d, c in zip(df["date"], df["close"]) if c is not None}


def scan_symbol(symbol: str, session, tol: float, max_spike: int) -> tuple[str, str, list[dict], int]:
    from mc_ohlcv_backfill import fetch_one

    _, status, mc_rows = fetch_one(symbol, session, 1990)
    if status != "ok":
        return symbol, status, [], 0
    mc = {r[1]: float(r[5]) for r in mc_rows}
    stored = _stored_closes(symbol)
    common = sorted(set(mc) & set(stored))
    if not common:
        return symbol, "no_overlap", [], 0
    rows = [(d, stored[d], mc[d]) for d in common if _valid_prices(stored[d], mc[d])]
    status = "ok" if len(rows) == len(common) else "invalid_prices"
    return symbol, status, find_basis_breaks(rows, tol, max_spike), len(rows)


def main() -> int:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "server"))
    import requests
    from db_compat import read_df
    from mc_ohlcv_backfill import HEADERS

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--symbols", help="comma-separated; default: every symbol in stock_ohlcv")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL)
    ap.add_argument("--max-spike", type=int, default=DEFAULT_MAX_SPIKE)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--out", default="ohlcv_mc_basis_scan.csv")
    a = ap.parse_args()

    if a.symbols:
        symbols = [s.strip().upper() for s in a.symbols.split(",") if s.strip()]
    else:
        symbols = read_df("SELECT DISTINCT symbol FROM stock_ohlcv ORDER BY symbol")["symbol"].tolist()
    if a.limit:
        symbols = symbols[: a.limit]
    if not symbols:
        ap.error("no symbols to scan")

    session = requests.Session()
    session.headers.update(HEADERS)
    statuses, out = {}, []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        remaining = iter(symbols)
        pending = set()
        for symbol in islice(remaining, a.workers):
            pending.add(ex.submit(scan_symbol, symbol, session, a.tol, a.max_spike))
        while pending:
            completed, _ = wait(pending, return_when=FIRST_COMPLETED)
            pending -= completed
            for fut in completed:
                sym, status, breaks, n = fut.result()
                statuses[status] = statuses.get(status, 0) + 1
                out += [{"symbol": sym, "common_dates": n, **b} for b in breaks]
                symbol = next(remaining, None)
                if symbol is not None:
                    pending.add(ex.submit(scan_symbol, symbol, session, a.tol, a.max_spike))
    session.close()

    out.sort(key=lambda r: (r["symbol"], str(r["start"])))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["symbol", "kind", "start", "end", "n_bars", "ratio", "common_dates"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    kinds = {}
    for r in out:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print(f"[basis-scan] {len(symbols)} symbols; fetch status {statuses}; "
          f"{len(out)} breaks in {len({r['symbol'] for r in out})} symbols {kinds}; wrote {a.out}")
    return int(any(status != "ok" for status in statuses))


if __name__ == "__main__":
    sys.exit(main())
