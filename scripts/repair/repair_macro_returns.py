"""AF-20261227-16: fill the blank 1- and 5-session returns in macro_asset_prices from the stored closes.

The nightly fetch re-downloads 40 days and stored blanks for its own first rows, so each date lost its return once it
became one of them. Only blank values are filled; a stored return is never changed.

    python scripts/repair/repair_macro_returns.py                 # dry-run
    python scripts/repair/repair_macro_returns.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from global_macro_fetcher import TICKERS  # noqa: E402

SERIES = ", ".join(f"'{s}'" for s in TICKERS.values())
RETURNS = f"""SELECT symbol, date, close / NULLIF(LAG(close, 1) OVER w, 0) - 1 AS r1,
                     close / NULLIF(LAG(close, 5) OVER w, 0) - 1 AS r5
              FROM macro_asset_prices WHERE symbol IN ({SERIES}) AND close IS NOT NULL
              WINDOW w AS (PARTITION BY symbol ORDER BY date)"""


def plan(conn):
    ops = []
    for col, src in (("ret_1d", "r1"), ("ret_5d", "r5")):
        where = f"r.symbol = m.symbol AND r.date = m.date AND m.{col} IS NULL AND r.{src} IS NOT NULL"
        ops.append(Op(f"macro_asset_prices.{col}", "update",
                      f"SELECT count(*) FROM macro_asset_prices m, ({RETURNS}) r WHERE {where}",
                      f"UPDATE macro_asset_prices m SET {col} = r.{src} FROM ({RETURNS}) r WHERE {where}"))
    return ops, []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
