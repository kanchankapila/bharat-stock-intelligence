"""AF-20270102-07: a membership missing from screener_history_log still counts toward the streak."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def _appear(c, sym, came, left=None, source="moneycontrol", sid="519", logged=False):
    c.execute("INSERT INTO screener_appearances (screener_id, source, symbol, appeared_date, exited_date) VALUES (?, ?, ?, ?, ?)",
              (sid, source, sym, came, left))
    if logged:
        c.execute("INSERT INTO screener_history_log (screener_id, source, symbol, entry_date, exit_date) VALUES (?, ?, ?, ?, ?)",
                  (sid, source, sym, came, left))


def test_streak_counts_memberships_the_log_never_had(pg_db_conn):
    import screener_features_fetcher as sff
    c = pg_db_conn
    ago = lambda n: c.execute("SELECT CAST(CURRENT_DATE - CAST(? AS int) AS text)", (n,)).fetchone()[0]
    _appear(c, "OPEN", ago(100))
    _appear(c, "OPEN", ago(10), sid="600", logged=True)
    _appear(c, "LEFT", ago(50), ago(20))
    _appear(c, "ETONLY", ago(90), source="et_marketstats")
    c.commit()
    assert sff.load_streaks(c) == {"OPEN": 100, "LEFT": 30}


def test_past_streaks_rise_to_the_unlogged_membership_as_of_that_day(pg_db_conn):
    import repair_list_streaks_missing_from_log as m
    c = pg_db_conn
    _appear(c, "AAA", "2026-05-31")
    _appear(c, "BBB", "2026-05-31", "2026-06-10")
    _appear(c, "CCC", "2026-05-31", logged=True)
    for sym, day, streak in (("AAA", "2026-06-05", 2), ("AAA", "2026-08-31", 70), ("BBB", "2026-06-20", 3),
                             ("CCC", "2026-06-05", 1), ("AAA", "2026-06-08", None), ("BBB", "2026-06-05", 9)):
        c.execute("INSERT INTO technical_signals (symbol, date, screener_streak_days) VALUES (?, ?, ?)", (sym, day, streak))
    c.commit()
    ops, notes = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert sum(counted) == 3 and "changes on 2 rows" in notes[0]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted
    got = {(r[0], str(r[1])[:10]): r[2] for r in c.execute("SELECT symbol, date, screener_streak_days FROM technical_signals").fetchall()}
    assert got == {("AAA", "2026-06-05"): 5, ("AAA", "2026-08-31"): 92, ("BBB", "2026-06-20"): 10,
                   ("CCC", "2026-06-05"): 1, ("AAA", "2026-06-08"): None, ("BBB", "2026-06-05"): 9}
    assert sum(c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]) == 0


def test_apply_is_refused_without_a_dump(pg_db_conn):
    import repair_list_streaks_missing_from_log as m
    assert m.main(["--apply"], conn=pg_db_conn) == 2
