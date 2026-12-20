"""AF-20261220-16: the large history tables keep only what something reads."""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import intraday_outcome_resolver as ior  # noqa: E402
import live_screener_resolver as lsr  # noqa: E402
import marketsmojo_technical_fetcher as mtf  # noqa: E402


def _day(n):
    return (date.today() - timedelta(days=n)).isoformat()


def test_only_the_marketsmojo_indicator_with_a_reader_is_requested():
    assert mtf.CARDS == ["sectIndigraph_graph"]


def test_live_screener_history_older_than_120_days_is_pruned():
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE live_screener_runs (id INTEGER PRIMARY KEY, timestamp TEXT);
        CREATE TABLE live_screener_appearances (id INTEGER PRIMARY KEY, run_id INTEGER, symbol TEXT);
        CREATE TABLE live_screener_outcomes (appearance_id INTEGER PRIMARY KEY);
    """)
    for i, age in ((1, 121), (2, 119)):
        conn.execute("INSERT INTO live_screener_runs VALUES (?, ?)", (i, _day(age) + "T10:00:00"))
        conn.execute("INSERT INTO live_screener_appearances VALUES (?, ?, 'TCS')", (i, i))
        conn.execute("INSERT INTO live_screener_outcomes VALUES (?)", (i,))
    conn.commit()
    assert lsr.prune_old_appearances(conn) == 1
    assert [r[0] for r in conn.execute("SELECT id FROM live_screener_appearances").fetchall()] == [2]
    assert [r[0] for r in conn.execute("SELECT appearance_id FROM live_screener_outcomes").fetchall()] == [2]


def test_intraday_history_keeps_90_days():
    conn = pg_memory_conn()
    conn.executescript("CREATE TABLE intraday_recommendations_history (symbol TEXT, computed_at TEXT, cycle_at TEXT);")
    for age in (91, 89, 0):
        conn.execute("INSERT INTO intraday_recommendations_history VALUES ('TCS', ?, ?)", (_day(age), _day(age) + " 10:00"))
    conn.commit()
    assert ior.prune_history(conn) == 1
    left = {r[0] for r in conn.execute("SELECT computed_at FROM intraday_recommendations_history").fetchall()}
    assert left == {_day(89), _day(0)}
