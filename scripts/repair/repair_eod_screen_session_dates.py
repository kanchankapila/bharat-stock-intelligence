"""AF-20261230-30: move NiftyTrader's end-of-day screens (mover_snapshots, source nteod_*) to the session they describe.

They were stored under the day they were fetched; the payload's t0_date is the session. In order:
  1. delete rows without a t0_date: 10 made-up SBIN rows (price 810.0) that a test left behind on 2026-08-25;
  2. where two captures describe one session, keep the later one;
  3. move the rest, in two steps because each day's rows land on keys the next day's rows still hold.

    python scripts/repair/repair_eod_screen_session_dates.py                                  # dry-run
    python scripts/repair/repair_eod_screen_session_dates.py --apply --dump-path movers.dump
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

PARK = 100_000      # days: parked rows sit in the 1750s, where no key can clash


def _t0(a: str) -> str:
    return f"CAST(LEFT(NULLIF(CAST({a}.payload_json AS jsonb)->>'t0_date', ''), 10) AS date)"


EOD = "LEFT(m.source, 6) = 'nteod_'"
NO_SESSION = f"{EOD} AND {_t0('m')} IS NULL"
OLDER_COPY = (f"{EOD} AND (m.source, m.trade_date, m.symbol) IN (SELECT source, trade_date, symbol FROM ("
              f"SELECT m.source, m.trade_date, m.symbol, {_t0('m')} AS t0, row_number() OVER ("
              f"PARTITION BY m.source, m.symbol, {_t0('m')} ORDER BY m.trade_date DESC) AS nth "
              f"FROM mover_snapshots m WHERE {EOD}) k WHERE nth > 1 AND t0 IS NOT NULL)")
WRONG_DAY = f"{EOD} AND m.trade_date <> {_t0('m')}"


def plan(conn):
    count = "SELECT count(*) FROM mover_snapshots m WHERE "
    return [
        Op("rows without a session (test data)", "delete", count + NO_SESSION,
           f"DELETE FROM mover_snapshots m WHERE {NO_SESSION}"),
        Op("older copy of a session captured twice", "delete", count + OLDER_COPY,
           f"DELETE FROM mover_snapshots m WHERE {OLDER_COPY}"),
        Op("rows on the wrong day", "move", count + WRONG_DAY + f" AND NOT ({OLDER_COPY})",
           f"UPDATE mover_snapshots m SET trade_date = {_t0('m')} - {PARK} WHERE {WRONG_DAY}"),
        Op("moved rows put in place", "place", count + WRONG_DAY + f" AND NOT ({OLDER_COPY})",
           f"UPDATE mover_snapshots m SET trade_date = m.trade_date + {PARK} WHERE {EOD} AND m.trade_date < DATE '1900-01-01'"),
    ], ["mover_snapshots: NiftyTrader end-of-day screens (nteod_*)"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
