"""AF-20270102-21: remove the option values of the next session stored under 24 August and 16 December 2026.

Both days were downloaded after the next session had opened (25 August 15:20 IST, 17 December 11:34 IST), so a model trained
on them sees one day ahead. 3 September was downloaded late as well, but its prices and open interest are those of 3 September.

  - stock_option_features: the rows are deleted
  - stock_options_oi: the volatility of 16 December is blanked; 24 August has its own evening row, and the open interest is right
  - technical_signals and feature_store: what was copied or calculated from those rows is blanked. On 24 August the download held
    no volatility, so the volatility columns there come from earlier days and stay

densify_feature_matrix.py fills the columns it carries from the session before on its next run.

    python scripts/repair/repair_option_rows_of_the_next_session.py                 # dry-run
    python scripts/repair/repair_option_rows_of_the_next_session.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from repair_values_from_frozen_mc_quotes import _update  # noqa: E402

NEXT = {"2026-08-24": "2026-08-25", "2026-12-16": "2026-12-17"}
WALLS = ("call_wall_dist_pct", "put_wall_dist_pct")
PRICES = ("expected_move_pct", "stock_gex_proxy", *WALLS)
VOLATILITY = ("atm_iv", "next_expiry_iv", "iv_term_slope", "iv_rank", "iv_hv_ratio")
BLANK = {"2026-08-24": (PRICES, WALLS), "2026-12-16": (PRICES + VOLATILITY, (*WALLS, "iv_rank"))}


def plan(conn):
    ops, remove = [], []
    for day, following in NEXT.items():
        late = "date = CAST(? AS date) AND CAST(fetched_at AS timestamptz) >= CAST(? AS timestamptz)"
        when = (day, f"{following} 03:45+00")  # 09:15 IST; fetched_at is UTC
        rows = [{"symbol": r[0], "day": day} for r in conn.execute(
            f"SELECT symbol FROM stock_option_features WHERE {late} ORDER BY symbol", when).fetchall()]
        if not rows:
            continue
        signals, store = BLANK[day]
        ops += _update(f"technical_signals {day}", "technical_signals", signals, rows)
        ops += _update(f"feature_store {day}", "feature_store", store, rows)
        ops.append(Op(f"stock_options_oi.atm_iv {day}", "blank", f"SELECT count(*) FROM stock_options_oi WHERE {late} AND atm_iv IS NOT NULL",
                      f"UPDATE stock_options_oi SET atm_iv = NULL WHERE {late} AND atm_iv IS NOT NULL", when))
        remove.append(Op(f"stock_option_features {day}", "delete", f"SELECT count(*) FROM stock_option_features WHERE {late}",
                         f"DELETE FROM stock_option_features WHERE {late}", when))
    return ops + remove, []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__.split("\n")[0]).parse_args(argv), conn, plan)


if __name__ == "__main__":
    sys.exit(main())
