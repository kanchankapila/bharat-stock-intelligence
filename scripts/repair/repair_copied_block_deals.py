"""AF-20261230-23: blank the block-deal values that densify_feature_matrix.py copied onto later days.

A deal happens on one day. A stored block_deal_net_qty / block_deal_value_cr is kept only where stock_block_deal_daily
holds a deal for that symbol on that date; anywhere else it is an old deal carried forward and becomes NULL.
technical_signals only: feature_store.block_deal_net_qty took the same copies, but its one reader (dl_engine) is retired.

    python scripts/repair/repair_copied_block_deals.py                          # dry-run
    python scripts/repair/repair_copied_block_deals.py --apply --dump-path technical_signals.dump
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

UNTIL = "2026-12-29"        # the copier stopped carrying these columns before the 12-30 run

WHERE = ("ts.date <= CAST(? AS date) AND (ts.block_deal_net_qty IS NOT NULL OR ts.block_deal_value_cr IS NOT NULL) "
         "AND NOT EXISTS (SELECT 1 FROM stock_block_deal_daily d WHERE d.symbol = ts.symbol "
         "AND CAST(d.date AS date) = ts.date)")


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--until", default=UNTIL)
    args = ap.parse_args(argv)

    def plan(conn):
        return [Op("copied_block_deals", "change", f"SELECT count(*) FROM technical_signals ts WHERE {WHERE}",
                   f"UPDATE technical_signals ts SET block_deal_net_qty = NULL, block_deal_value_cr = NULL WHERE {WHERE}",
                   (args.until,))], [f"technical_signals: block deals up to {args.until}"]
    return run(args, conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
