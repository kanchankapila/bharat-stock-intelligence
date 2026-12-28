"""AF-20261228-07: the index-close repair corrects, adds and deletes only what a matching second source supports."""
import os
import sys
from datetime import date, timedelta

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "repair"))
from pg_test_support import pg_memory_conn  # noqa: E402
from repair_index_closes import plan, same_series  # noqa: E402

DAYS = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(100)]
TRUE = {d: 1000.0 + i for i, d in enumerate(DAYS)}


def _conn(rows):
    conn = pg_memory_conn()
    conn.executescript("CREATE TABLE marketsmojo_index_history (index_id INTEGER, name TEXT, date DATE, price REAL, "
                       "fetched_at DATE, PRIMARY KEY (index_id, date));")
    for i, d, p in rows:
        conn.execute("INSERT INTO marketsmojo_index_history VALUES (?, 'X', ?, ?, '2026-01-01')", (i, d, p))
    return conn


def _apply(conn, theirs):
    for op in plan(conn, theirs)[0]:
        conn.execute(op.apply_sql, op.params)
    return {(r[0], r[1]): r[2] for r in conn.execute("SELECT index_id, CAST(date AS TEXT), price FROM marketsmojo_index_history").fetchall()}


def test_corrects_a_wrong_close_and_adds_a_missing_day():
    ours = {**TRUE, DAYS[40]: 41747742.0}
    del ours[DAYS[60]]
    got = _apply(_conn([(1, d, p) for d, p in ours.items()]), {1: TRUE, 2: {d: 5.0 for d in DAYS}})
    assert got == {(1, d): p for d, p in TRUE.items()}


def test_without_an_equal_series_only_impossible_prices_go():
    ours = {**TRUE, DAYS[40]: 41747742.0}
    got = _apply(_conn([(10, d, p) for d, p in ours.items()]), {10: {d: 5.0 for d in DAYS}})
    assert got == {(10, d): p for d, p in TRUE.items() if d != DAYS[40]}


def test_a_similar_index_is_not_taken_for_the_same_one():
    assert not same_series(TRUE, {d: p * 1.002 for d, p in TRUE.items()})
