"""AF-20261231-14: take stocks that left a vendor list out of the stored members.

A stored row is a leftover when its stock's last episode on that list is closed and the list has not returned the stock
since. A stock that left and came back on one day has no open episode until the next sync (screenerMembership.ts), so
the row's own last_seen decides. A list with no open member is left alone: its last download was empty, and the sync
keeps the stored rows then.

Run it only with the keepsStoredMembers() rule live: the rule before it rebuilds the leftovers.

    python scripts/repair/repair_left_screener_members.py                 # dry-run
    python scripts/repair/repair_left_screener_members.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

TABLES = [("moneycontrol", "moneycontrol_screener_stocks", "scan_id"), ("et_marketstats", "et_marketstats_screener_stocks", "screener_key"),
          ("trendlyne", "trendlyne_screener_stocks", "screener_id"), ("etnow", "etnow_screener_stocks", "screener_id")]


def leftover(source: str, key: str) -> str:
    """SQL condition for a stored row `ss` whose stock has left the list."""
    return f"""ss.last_seen < (
        SELECT to_char(max(a.exited_date) AT TIME ZONE 'UTC', 'YYYY-MM-DD') FROM screener_appearances a
        WHERE a.source = '{source}' AND a.screener_id = ss.{key} AND a.symbol = ss.symbol
        HAVING bool_and(a.exited_date IS NOT NULL))
        AND EXISTS (SELECT 1 FROM screener_appearances o
        WHERE o.source = '{source}' AND o.screener_id = ss.{key} AND o.exited_date IS NULL)"""


def plan(conn):
    return [Op(table, "delete", f"SELECT count(*) FROM {table} ss WHERE {leftover(source, key)}",
               f"DELETE FROM {table} ss WHERE {leftover(source, key)}") for source, table, key in TABLES], []


if __name__ == "__main__":
    raise SystemExit(run(parser(__doc__).parse_args(), None, plan))
