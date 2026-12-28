"""AF-20261228-08: two NIFTYBANK bars in stock_ohlcv hold a price from before the close. Upstox's day candle replaces them.

macro_asset_prices holds the same closes as Upstox on both days, and NIFTYBANK is not in NSE's stock file, so
repair_single_bars.py cannot reach it. A bar is changed only while it still holds the wrong close.

    python scripts/repair/repair_niftybank_bars.py                 # dry-run
    python scripts/repair/repair_niftybank_bars.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

# date: (wrong close, open, high, low, close)
BARS = {"2026-07-09": (57180.8984375, 56871.0, 57464.2, 56867.3, 57252.45),
        "2026-08-18": (57339.8984375, 57325.55, 57584.7, 57217.6, 57262.4)}
_WHERE = "symbol = 'NIFTYBANK' AND date = ? AND ABS(close - ?) < 0.01"


def plan(conn):
    return [Op("NIFTYBANK bar", "correct", f"SELECT count(*) FROM stock_ohlcv WHERE {_WHERE}",
               f"UPDATE stock_ohlcv SET open = {o}, high = {h}, low = {lo}, close = {c} WHERE {_WHERE}", (d, bad))
            for d, (bad, o, h, lo, c) in BARS.items()], []


if __name__ == "__main__":
    raise SystemExit(run(parser(__doc__).parse_args(), None, plan))
