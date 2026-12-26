"""AF-20261224-93, AF-20261224-97: multiply one stock's stored daily bars over a date range by one reviewed number.

For a history that was adjusted with a slightly wrong factor (TEMBO: 0.10398 read off a price gap, where the filed split
is 0.1) or with one of two same-day actions (TIRUPATIFL: the split without the bonus). repair_tej_truth.py cannot do
these: the first step is under its minimum, and its source lacks TEMBO's rights issue, so it would move older bars the
wrong way. Open, high, low and close x MULT, volume / MULT.

The anchor makes a second run change nothing: the range is touched only while the bar on ANCHOR_DATE still closes at
ANCHOR_CLOSE (within 0.05%), the value read when MULT was reviewed. It must lie inside the range.

    python scripts/repair/repair_rescale_segment.py \\
        --segment TEMBO:2020-01-01:2026-08-04:0.961725:2026-08-04:59.70                    # dry-run
    ... --apply --dump-path <whole-database dump>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

ANCHOR_TOL = 5e-4


def parse_segment(text: str) -> tuple:
    sym, lo, hi, mult, anchor, close = text.split(":")
    mult, close = float(mult), float(close)
    if not lo <= anchor <= hi:
        raise ValueError(f"{text}: the anchor date must lie inside the range")
    if mult <= 0 or abs(mult - 1) <= 2 * ANCHOR_TOL:
        raise ValueError(f"{text}: a multiplier this close to 1 cannot be told from a finished repair")
    return sym.upper(), lo, hi, mult, anchor, close


def plan(conn, segments):
    ops, notes = [], []
    for sym, lo, hi, mult, anchor, close in segments:
        row = conn.execute("SELECT close FROM stock_ohlcv WHERE symbol = ? AND date = ?", (sym, anchor)).fetchone()
        if row is None or abs(float(row[0]) / close - 1) > ANCHOR_TOL:
            notes.append(f"{sym}: skipped, the bar of {anchor} closes at {row and row[0]}, not {close}")
            continue
        ends = conn.execute("SELECT date, close FROM stock_ohlcv WHERE symbol = ? AND date BETWEEN ? AND ? ORDER BY date",
                            (sym, lo, hi)).fetchall()
        after = conn.execute("SELECT date, open, close FROM stock_ohlcv WHERE symbol = ? AND date > ? ORDER BY date LIMIT 1",
                             (sym, hi)).fetchone()
        notes.append(f"{sym}: {len(ends)} bars {str(ends[0][0])[:10]}..{str(ends[-1][0])[:10]} x {mult}; last close "
                     f"{ends[-1][1]} -> {float(ends[-1][1]) * mult:.4f}, next bar {after and (str(after[0])[:10], after[1], after[2])}")
        where = "symbol = ? AND date BETWEEN ? AND ?"
        ops.append(Op(f"stock_ohlcv[{sym}]", "rescale", f"SELECT count(*) FROM stock_ohlcv WHERE {where}",
                      f"UPDATE stock_ohlcv SET open = open * {mult!r}, high = high * {mult!r}, low = low * {mult!r}, "  # hypertable-wide-ok: one symbol
                      f"close = close * {mult!r}, volume = round(volume / {mult!r})::bigint WHERE {where}", (sym, lo, hi)))
    return ops, notes


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--segment", action="append", required=True, type=parse_segment,
                    metavar="SYMBOL:FROM:TO:MULT:ANCHOR_DATE:ANCHOR_CLOSE")
    args = ap.parse_args(argv)
    return run(args, conn, lambda c: plan(c, args.segment))


if __name__ == "__main__":
    raise SystemExit(main())
