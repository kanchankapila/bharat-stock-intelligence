"""AF-20270102-06: undo the exits and entries stored when MoneyControl served full lists as empty.

On 2026-12-30 (82 lists) and 2027-01-01 (5 lists) MoneyControl answered "no stocks" for lists of ten or more. The sync
closed every membership, and on 2026-12-31 opened the same ones again as new. Only lists that were left with no member
at all on those days are touched, in screener_appearances and its copy screener_history_log:

  - back on 2026-12-31: one membership again, from its first day, with the later row's exit if it has one
  - back, but the log held no row for it before: the log row added that day goes, as before the fault. Dating it from
    screener_appearances (mostly 2026-05-31, when that table was filled) would lengthen 1,277 stocks' longest streak
  - not back on 2026-12-31: left on that day, the first download that shows the stock missing
  - closed on 2027-01-01: open again; the next sync closes whoever has really left

    python scripts/repair/repair_mc_empty_download_exits.py                 # dry-run
    python scripts/repair/repair_mc_empty_download_exits.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

EMPTY_THEN_BACK, BACK, STILL_EMPTY = "2026-12-30", "2026-12-31", "2027-01-01"
MIN_MEMBERS = 10  # the sync's own rule: screenerSyncGuard.ts MIN_ROWS_FOR_SHRINK_CHECK
TABLES = (("screener_appearances", "appeared_date", "exited_date"), ("screener_history_log", "entry_date", "exit_date"))


def emptied_lists(conn, day: str) -> list[str]:
    return [r[0] for r in conn.execute(
        """SELECT screener_id FROM screener_appearances WHERE source = 'moneycontrol' AND appeared_date::date <= CAST(? AS date)
           AND (exited_date IS NULL OR exited_date::date >= CAST(? AS date)) GROUP BY screener_id
           HAVING count(*) >= ? AND bool_and(exited_date IS NOT NULL AND exited_date::date = CAST(? AS date)) ORDER BY 1""",
        (day, day, MIN_MEMBERS, day)).fetchall()]


def _in(ids: list[str]) -> str:
    assert all(i.replace("_", "").isalnum() for i in ids)
    return "('" + "', '".join(ids) + "')"


def plan(conn):
    first, second = emptied_lists(conn, EMPTY_THEN_BACK), emptied_lists(conn, STILL_EMPTY)
    ops = []
    if first:  # before the joins, which remove the exit it looks for
        unlogged = (f"n.source = 'moneycontrol' AND n.screener_id IN {_in(first)} AND n.entry_date = '{BACK}' "
                    f"AND a.source = n.source AND a.screener_id = n.screener_id AND a.symbol = n.symbol "
                    f"AND a.exited_date::date = '{EMPTY_THEN_BACK}' AND NOT EXISTS (SELECT 1 FROM screener_history_log o "
                    f"WHERE o.source = n.source AND o.screener_id = n.screener_id AND o.symbol = n.symbol "
                    f"AND o.exit_date = '{EMPTY_THEN_BACK}')")
        ops.append(Op("screener_history_log: no row before the fault", "delete",
                      f"SELECT count(*) FROM screener_history_log n, screener_appearances a WHERE {unlogged}",
                      f"DELETE FROM screener_history_log n USING screener_appearances a WHERE {unlogged}"))
    for table, came, left in TABLES:
        if first:
            old = f"o.source = 'moneycontrol' AND o.screener_id IN {_in(first)} AND o.{left}::date = '{EMPTY_THEN_BACK}'"
            twin = f"n.source = o.source AND n.screener_id = o.screener_id AND n.symbol = o.symbol AND n.{came}::date = '{BACK}'"
            gone = f"{old} AND NOT EXISTS (SELECT 1 FROM {table} n WHERE {twin})"
            ops += [
                Op(f"{table}: not back", "date the exit one day later", f"SELECT count(*) FROM {table} o WHERE {gone}",
                   f"UPDATE {table} o SET {left} = '{BACK} 00:00:00+00' WHERE {gone}"),
                Op(f"{table}: back the next day", "join", f"SELECT count(*) FROM {table} o JOIN {table} n ON {twin} WHERE {old}",
                   f"WITH dropped AS (DELETE FROM {table} n USING {table} o WHERE {twin} AND {old} "
                   f"RETURNING n.screener_id, n.symbol, n.{left} AS until) "
                   f"UPDATE {table} o SET {left} = d.until FROM dropped d "
                   f"WHERE {old} AND o.screener_id = d.screener_id AND o.symbol = d.symbol"),
            ]
        if second:
            shut = f"source = 'moneycontrol' AND screener_id IN {_in(second)} AND {left}::date = '{STILL_EMPTY}'"
            ops.append(Op(f"{table}: closed {STILL_EMPTY}", "reopen", f"SELECT count(*) FROM {table} WHERE {shut}",
                          f"UPDATE {table} SET {left} = NULL WHERE {shut}"))
    return ops, [f"emptied lists: {len(first)} on {EMPTY_THEN_BACK}, {len(second)} on {STILL_EMPTY}"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
