"""AF-20261226-33: the pre-open columns never reached the day's rows.

preopen_fetcher.py updated technical_signals at 09:10, but the day's rows are first written at about 18:50, so the
update matched nothing and reported success. The nightly fill then copied an old morning forward: over the 100 sessions
to 2026-12-28 the stored value was that morning's on about 6.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))

import densify_feature_matrix as densify

D1, D2, D3, D4 = "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"


class _KeepOpen:
    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def close(self):
        pass


@pytest.fixture
def db(pg_conn, monkeypatch):
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE)")
    pg_conn.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, roe_annual DOUBLE PRECISION, "
                    "iep_gap_pct DOUBLE PRECISION, preopen_imbalance DOUBLE PRECISION, preopen_volume DOUBLE PRECISION)")
    pg_conn.execute("CREATE TABLE preopen_stock_snapshot (symbol TEXT, snapshot_date DATE, iep_gap_pct DOUBLE PRECISION, "
                    "preopen_imbalance DOUBLE PRECISION, total_traded_volume DOUBLE PRECISION, fetched_at TEXT, "
                    "PRIMARY KEY (symbol, snapshot_date))")
    pg_conn.commit()
    monkeypatch.setattr(densify, "connect", lambda: _KeepOpen(pg_conn))
    monkeypatch.setattr(densify, "deliver_latest_quality", lambda conn, anchor: 0)
    return pg_conn


def _morning(c, day, symbol, gap, imbalance, volume, at="09:10:02"):
    c.execute("INSERT INTO preopen_stock_snapshot VALUES (?, ?, ?, ?, ?, ?)", (symbol, day, gap, imbalance, volume, f"{day}T{at}"))
    c.commit()


def _evening(c, day, *symbols, old=(None, None, None)):
    for s in symbols:
        c.execute("INSERT INTO stock_ohlcv VALUES (?, ?)", (s, day))
        c.execute("INSERT INTO technical_signals VALUES (?, ?, 10, ?, ?, ?)", (s, day, *old))
    c.commit()


def _stored(c, day):
    return {r[0]: (r[1], r[2], r[3]) for r in c.execute(
        "SELECT symbol, iep_gap_pct, preopen_imbalance, preopen_volume FROM technical_signals WHERE date = ?", (day,)).fetchall()}


def test_each_evening_run_puts_that_mornings_reading_on_the_days_rows(db):
    _morning(db, D1, "A", 1.5, 0.2, 900)
    _evening(db, D1, "A")
    densify.run(D1, dry=False)
    _morning(db, D2, "A", -0.4, None, 50)
    _evening(db, D2, "A")
    densify.run(D1, dry=False)
    assert _stored(db, D1) == {"A": (1.5, 0.2, 900)}
    assert _stored(db, D2) == {"A": (-0.4, None, 50)}


def test_a_stock_or_day_without_a_reading_stays_blank(db):
    _morning(db, D1, "A", 1.5, 0.2, 900)
    _evening(db, D1, "A", "B")
    _evening(db, D2, "A")
    densify.run(D1, dry=False)
    assert _stored(db, D1) == {"A": (1.5, 0.2, 900), "B": (None, None, None)}
    assert _stored(db, D2) == {"A": (None, None, None)}


def test_a_missed_night_is_delivered_by_the_next_run(db):
    _morning(db, D1, "A", 1.5, 0.2, 900)
    _evening(db, D1, "A")
    _evening(db, D2, "A")
    densify.run(D1, dry=False)
    assert _stored(db, D1) == {"A": (1.5, 0.2, 900)}


def test_a_repaired_row_is_not_overwritten(db):
    """BOSCHLTD, 2026-12-23: the stored morning still holds a split as a -94.86% gap; the repair blanked it on the row."""
    _morning(db, D1, "SPLIT", -94.86, 0.1, 700)
    _evening(db, D1, "SPLIT", old=(None, 0.1, 700))
    densify.run(D1, dry=False)
    assert _stored(db, D1) == {"SPLIT": (None, 0.1, 700)}


def test_a_dry_run_writes_nothing(db):
    _morning(db, D1, "A", 1.5, 0.2, 900)
    _evening(db, D1, "A")
    densify.run(D1, dry=True)
    assert _stored(db, D1) == {"A": (None, None, None)}


def test_repair_replaces_copies_and_blanks_what_was_never_read_in_the_window(db):
    import repair_preopen_columns as m
    for table, cols in {"stock_corporate_action_history": "action_type TEXT, record_date DATE",
                        "corporate_actions": "action_type TEXT, ex_date DATE",
                        "nse_filed_corporate_actions": "category TEXT, ex_date DATE, record_date DATE"}.items():
        db.execute(f"CREATE TABLE {table} (symbol TEXT, {cols})")
    db.execute("INSERT INTO corporate_actions VALUES ('SPLIT', 'SPLIT', ?)", (D1,))
    copy = (9.0, 0.9, 9)
    _morning(db, D1, "A", 1.5, 0.2, 900)
    _morning(db, D1, "SPLIT", -90.0, 0.1, 700)
    _evening(db, D1, "A", "SPLIT", "NONE", old=copy)
    _morning(db, D2, "A", 2.0, 0.3, 800, at="13:44:52")   # read during the session
    _evening(db, D2, "A", old=copy)
    _evening(db, D3, "A", old=copy)                        # nothing read that day
    _morning(db, "2026-08-05", "A", 0.7, 0.6, None, at="03:40:01")  # stamped in UTC until 2026-08-05: 09:10 IST
    _evening(db, "2026-08-05", "A", old=copy)
    _morning(db, D4, "A", 0.5, 0.4, 600)
    _evening(db, D4, "A", old=(0.5, 0.4, 600))             # already right
    ops, _ = m.plan(db)
    assert db.execute(ops[0].count_sql).fetchone()[0] == 6 == db.execute(ops[0].apply_sql).rowcount
    blank = (None, None, None)
    assert _stored(db, D1) == {"A": (1.5, 0.2, 900), "SPLIT": (None, 0.1, 700), "NONE": blank}
    assert _stored(db, D2) == _stored(db, D3) == {"A": blank}
    assert _stored(db, "2026-08-05") == {"A": (0.7, 0.6, None)}
    assert _stored(db, D4) == {"A": (0.5, 0.4, 600)}
    assert db.execute(m.plan(db)[0][0].count_sql).fetchone()[0] == 0
