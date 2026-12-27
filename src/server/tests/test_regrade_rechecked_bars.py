"""AF-20261227-19: the evening run grades the newest session on 15-minute bars that are checked only later. Once
intraday_day_check has judged that session, the next run grades those trades again."""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
import outcome_resolver as R  # noqa: E402
import test_regrade_outcomes_after_sweep as base  # noqa: E402

NOW = datetime.datetime.now(datetime.timezone.utc)
SIGNAL, EXIT = ((NOW.date() - datetime.timedelta(days=n)).isoformat() for n in (3, 2))
GRADED, BEFORE, AFTER = ((NOW - datetime.timedelta(hours=h)).isoformat() for h in (30, 40, 20))
GAP_BAR = (85.0, 88.0, 84.0, 86.0, 100000)       # opens at 85, below the 90 stop: a loss


@pytest.fixture
def conn(monkeypatch):
    # These two reads open their own connection to POSTGRES_URL, which is production on a developer's machine.
    monkeypatch.setattr(R, '_intraday_bars', lambda *a, **k: [])
    monkeypatch.setattr(R, 'query_one', lambda *a, **k: None)
    monkeypatch.setattr(base, 'SIGNAL_DATE', SIGNAL)
    monkeypatch.setattr(base, 'EXIT_DATE', EXIT)
    c = base._db()
    c.executescript("""
        ALTER TABLE unified_signal_outcomes ALTER COLUMN computed_at TYPE timestamptz USING computed_at::timestamptz;
        CREATE TABLE intraday_day_check (symbol TEXT, trade_date DATE, status TEXT, checked_at TIMESTAMPTZ);
        CREATE TABLE recommendation_log (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, signal_date DATE, entry_price REAL,
            stop_loss REAL, target_1 REAL, horizon_days INTEGER, outcome TEXT, actual_exit_price REAL, actual_return_pct REAL,
            status TEXT, resolved_at TIMESTAMPTZ);
    """)
    return c


def _graded(c, sym, checked_at, day=None):
    """A trade stored as a gain that today's bars grade as a loss, with one checked session."""
    base._bars(c, sym, GAP_BAR)
    c.execute("INSERT INTO unified_signals (symbol,signal_date,entry_price,target_price,stop_loss,signal_source,confidence_score) "
              "VALUES (?,?,100,110,90,'TECHNICAL',75)", (sym, SIGNAL))
    c.execute("INSERT INTO unified_signal_outcomes (unified_signal_id,signal_source,symbol,signal_date,horizon_days,entry_price,"
              "check_date,exit_price,outcome,return_pct,exit_reason,computed_at) "
              "SELECT id,'TECHNICAL',symbol,?,1,85.0,?,90.0,'WIN',5.58,'STOP_LOSS',? FROM unified_signals WHERE symbol = ?",
              (SIGNAL, EXIT, GRADED, sym))
    c.execute("INSERT INTO recommendation_log (symbol,signal_date,entry_price,stop_loss,target_1,horizon_days,outcome,"
              "actual_exit_price,actual_return_pct,status,resolved_at) VALUES (?,?,100,90,110,1,'WIN',90,5.58,'RESOLVED',?)",
              (sym, SIGNAL, GRADED))
    c.execute("INSERT INTO intraday_day_check VALUES (?,?,'verified',?)", (sym, day or EXIT, checked_at))
    c.commit()


def _uni(c, sym):
    return c.execute("SELECT outcome FROM unified_signal_outcomes WHERE symbol = ?", (sym,)).fetchone()[0]


def _rec(c, sym):
    return tuple(c.execute("SELECT outcome, resolved_at FROM recommendation_log WHERE symbol = ?", (sym,)).fetchone())


def test_a_session_checked_after_grading_is_graded_again_once(conn):
    _graded(conn, 'LATE', AFTER)
    assert R.regrade_rechecked(conn, 1)['unified'] == 1
    assert _uni(conn, 'LATE') == 'STOP_LOSS'
    assert R.regrade_rechecked(conn, 1)['unified'] == 0


def test_grades_made_on_checked_bars_stay(conn):
    _graded(conn, 'EARLY', BEFORE)                              # checked first, graded after
    _graded(conn, 'SIGDAY', AFTER, day=SIGNAL)                  # the trade was not open yet on the checked day
    assert R.regrade_rechecked(conn, 15) == {'unified': 0, 'recommendation_log': 0}
    assert R.regrade_rechecked(conn, 1)['unified'] == 0
    assert _uni(conn, 'EARLY') == _uni(conn, 'SIGDAY') == 'WIN'


def test_a_grade_is_never_replaced_by_pending(conn):
    _graded(conn, 'NOBAR', AFTER)
    conn.execute("UPDATE stock_ohlcv SET is_suspect = 1 WHERE symbol = 'NOBAR' AND date = ?", (EXIT,))
    base._bars(conn, 'OTHER', GAP_BAR)                          # keeps the exit day in the session calendar
    conn.commit()
    R.regrade_rechecked(conn, 1)
    R.regrade_rechecked(conn, 15)
    assert _uni(conn, 'NOBAR') == 'WIN' and _rec(conn, 'NOBAR')[0] == 'WIN'


def test_recommendation_log_keeps_the_day_it_closed(conn):
    """Plan positions are dated by resolved_at (recPlanAlerts.ts closedOn)."""
    _graded(conn, 'REC', AFTER)
    closed = _rec(conn, 'REC')[1]
    assert R.regrade_rechecked(conn, 1)['recommendation_log'] == 0      # once a day, with the 15-session run
    assert R.regrade_rechecked(conn, 15)['recommendation_log'] == 1
    assert _rec(conn, 'REC') == ('LOSS', closed)


def test_recommendation_log_waits_out_a_long_weekend(conn):
    """Graded on Thursday evening, checked and run again only on Tuesday."""
    _graded(conn, 'HOL', AFTER)
    conn.execute("UPDATE recommendation_log SET resolved_at = ?", ((NOW - datetime.timedelta(days=5)).isoformat(),))
    conn.execute("UPDATE intraday_day_check SET trade_date = ?", ((NOW.date() - datetime.timedelta(days=5)).isoformat(),))
    conn.execute("UPDATE recommendation_log SET signal_date = ?", ((NOW.date() - datetime.timedelta(days=7)).isoformat(),))
    conn.commit()
    assert R.regrade_rechecked(conn, 15)['recommendation_log'] == 1


def test_dry_run_writes_nothing(conn):
    _graded(conn, 'DRY', AFTER)
    R.regrade_rechecked(conn, 1, dry_run=True)
    R.regrade_rechecked(conn, 15, dry_run=True)
    assert _uni(conn, 'DRY') == 'WIN' and _rec(conn, 'DRY')[0] == 'WIN'


def test_every_scheduled_run_does_it(monkeypatch):
    calls = []

    class Conn:
        def close(self):
            pass
    monkeypatch.setattr(R, 'connect', Conn)
    for name in ('resolve_outcomes', 'resolve_unified_outcomes', 'resolve_recommendation_log', 'resolve_dl_predictions',
                 'expire_stale_pending_all'):
        monkeypatch.setattr(R, name, lambda *a, **k: None)
    monkeypatch.setattr(R, 'regrade_rechecked', lambda conn, h, dry_run=False: calls.append((h, dry_run)), raising=False)
    R.run(horizon_days=5)
    assert calls == [(5, False)]
