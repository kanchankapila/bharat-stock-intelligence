"""AF-20261205-03: clear dividend and board-meeting countdowns that densify_feature_matrix.py copied.

A stored days_to_ex_div (with its upcoming_div_pct) is kept only where corporate_actions holds a
dividend going ex exactly that many days after the row's date; otherwise both become NULL.
Board-meeting dates are stored nowhere, so every past days_to_board_meeting becomes NULL, which
also drops the few real stamps among them. --board-until stops before the first date the copier
had not reached, so that date's real stamps survive.

    python scripts/repair/repair_countdown_clocks.py                          # dry-run
    python scripts/repair/repair_countdown_clocks.py --apply --dump-path technical_signals.dump
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

SINCE = "2026-07-01"        # first stored values
UNTIL = "2026-12-08"        # last date the copier ran over
BOARD_UNTIL = "2026-12-07"  # 12-08 board values are the fetcher's own stamps

EX_WHERE = (
    "ts.date >= CAST(? AS date) AND ts.date <= CAST(? AS date) "
    "AND (ts.days_to_ex_div IS NOT NULL OR ts.upcoming_div_pct IS NOT NULL) "
    "AND NOT EXISTS (SELECT 1 FROM corporate_actions ca WHERE ca.symbol = ts.symbol "
    "AND ca.action_type LIKE ? AND ca.ex_date - ts.date = ts.days_to_ex_div)"
)
BOARD_WHERE = ("ts.date >= CAST(? AS date) AND ts.date <= CAST(? AS date) "
               "AND ts.days_to_board_meeting IS NOT NULL")


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--since", default=SINCE)
    ap.add_argument("--until", default=UNTIL)
    ap.add_argument("--board-until", default=BOARD_UNTIL)
    args = ap.parse_args(argv)

    def plan(conn):
        ex = (args.since, args.until, "DIVIDEND%")
        board = (args.since, args.board_until)
        ops = [
            Op("ex_div", "change", f"SELECT count(*) FROM technical_signals ts WHERE {EX_WHERE}",
               f"UPDATE technical_signals ts SET days_to_ex_div = NULL, upcoming_div_pct = NULL WHERE {EX_WHERE}",
               ex),
            Op("board_meeting", "change", f"SELECT count(*) FROM technical_signals ts WHERE {BOARD_WHERE}",
               f"UPDATE technical_signals ts SET days_to_board_meeting = NULL WHERE {BOARD_WHERE}",
               board),
        ]
        return ops, [f"technical_signals: ex-div {args.since}..{args.until}, "
                     f"board {args.since}..{args.board_until}"]
    return run(args, conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
