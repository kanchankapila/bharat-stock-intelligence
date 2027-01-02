"""AF-20270102-07: give past days the list streaks they missed.

`screener_streak_days` was counted from `screener_history_log`, which lacks MoneyControl memberships that were already open
when it was started; their recorded start, 2026-05-31, means "at least since". `load_streaks` now counts from
`screener_appearances`. A model that learns from past rows must see the same numbers, so each stored streak is raised to the
longest such membership as it stood on that day. A streak never falls, and a row without list features stays empty.

    python scripts/repair/repair_list_streaks_missing_from_log.py                 # dry-run, with the effect on the model's input
    python scripts/repair/repair_list_streaks_missing_from_log.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

MODEL_CAP = 60  # ml_ensemble.build_features clips the streak here

UNLOGGED = """FROM screener_appearances a WHERE LOWER(a.source) IN ('trendlyne', 'moneycontrol') AND NOT EXISTS (
    SELECT 1 FROM screener_history_log h WHERE h.symbol = a.symbol AND h.screener_id = a.screener_id
      AND LOWER(h.source) = LOWER(a.source) AND h.entry_date::date = a.appeared_date::date)"""


def plan(conn):
    first = conn.execute(f"SELECT MIN(a.appeared_date::date) {UNLOGGED}").fetchall()[0][0]
    if first is None:
        return [], ["no membership is missing from the log"]
    conn.execute("DROP TABLE IF EXISTS pg_temp.unlogged_memberships")
    conn.execute("CREATE TEMP TABLE unlogged_memberships AS SELECT a.symbol, a.appeared_date::date AS came, "
                 f"a.exited_date::date AS went {UNLOGGED}")
    ops, changed, seen = [], 0, 0
    days = [r[0] for r in conn.execute(
        "SELECT DISTINCT date FROM technical_signals WHERE date > ? AND screener_streak_days IS NOT NULL ORDER BY date",
        (first,)).fetchall()]
    for day in days:
        match = """FROM (SELECT symbol, MAX(LEAST(COALESCE(went, CAST(? AS date)), CAST(? AS date)) - came) AS days
                         FROM unlogged_memberships WHERE came < CAST(? AS date) GROUP BY symbol) m
                   WHERE t.symbol = m.symbol AND t.date = ? AND t.screener_streak_days < m.days"""
        params = (day,) * 4
        count = match.replace("FROM ", "FROM technical_signals t, ", 1)
        n = conn.execute(f"SELECT COUNT(*) {count} AND t.screener_streak_days < {MODEL_CAP}", params).fetchall()[0][0]
        changed, seen = changed + int(n), seen + 1
        ops.append(Op("technical_signals", "update", "SELECT COUNT(*) " + count,
                      "UPDATE technical_signals t SET screener_streak_days = m.days " + match, params))
    return ops, [f"{seen} days since {first}; the model's input changes on {changed} rows (streak below {MODEL_CAP})"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    sys.exit(main())
