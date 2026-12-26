"""AF-20261227-17: the one-day ET paging step leaves the features; everything else stays."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "repair"))
import repair_screener_paging_step as S  # noqa: E402


@pytest.fixture
def db(pg_conn, monkeypatch):
    pg_conn.execute("CREATE TABLE screener_appearances (source text, screener_id text, symbol text, "
                    "appeared_date timestamptz, exited_date timestamptz)")
    pg_conn.execute("CREATE TABLE technical_signals (symbol text, date date, "
                    + ", ".join(f"{c} double precision" for c in S.COLS) + ")")
    for src, sid in (("et_marketstats", "big"), ("et_marketstats", "old"), ("trendlyne", "t")):
        pg_conn.execute("INSERT INTO screener_appearances VALUES (?, ?, 'A', ?, NULL)",
                        (src, sid, "2026-12-11" if sid == "old" else "2026-12-14"))
    entry = {"sentiment": "bearish", "category": "x", "bayesian": 0.4, "alpha_20d": None, "tier": "C", "name": "n"}
    monkeypatch.setattr(S.F, "load_screener_meta", lambda *_: {
        ("et_marketstats", "big"): entry, ("et_marketstats", "old"): entry, ("trendlyne", "t"): entry})
    return pg_conn


def _run(db, stored):
    db.execute("INSERT INTO technical_signals (symbol, date, screener_bull_count, screener_bear_count) "
               "VALUES ('A', '2026-12-14', 0, ?)", (stored,))
    ops, _ = S.plan(db)
    for op in ops:
        db.execute(op.apply_sql)
    return db.execute("SELECT screener_bear_count FROM technical_signals").fetchone()[0]


def test_the_step_membership_is_dropped_and_real_ones_kept(db):
    assert _run(db, 3) == 2


def test_a_session_the_rebuild_cannot_reproduce_is_left_alone(db):
    assert _run(db, 9) == 9
