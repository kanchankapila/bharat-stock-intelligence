"""
2026-12-05: Friday's ml-daily-ops was lost and re-run on Saturday. Every step that anchored on
the calendar date targeted 2026-12-05, which has no technical_signals row, and updated nothing.
LOGICAL_TRADING_DATE pins the date for such a re-run; each step below must honour it.
"""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

PIN = "2026-12-04"


@pytest.fixture(autouse=True)
def pinned(monkeypatch):
    monkeypatch.setenv("LOGICAL_TRADING_DATE", PIN)


def test_pin_sets_the_default_date_but_not_an_explicit_clock():
    from as_of import logical_trading_date

    assert logical_trading_date() == PIN
    # An explicit `now` is a calendar question (logical_session_date, is_trading_session).
    assert logical_trading_date(now=datetime.datetime(2026, 12, 7, 12)) == "2026-12-07"


def test_a_malformed_pin_is_an_error(monkeypatch):
    from as_of import logical_trading_date

    monkeypatch.setenv("LOGICAL_TRADING_DATE", "04-12-2026")
    with pytest.raises(ValueError):
        logical_trading_date()


def test_expiry_features_stamps_the_pinned_session():
    from expiry_features import backfill_days_to_expiry

    conn = pg_memory_conn()
    conn.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, days_to_expiry INTEGER, is_expiry_day INTEGER)")
    conn.execute("CREATE TABLE nt_fno_expiry (symbol TEXT, expiry TEXT)")
    conn.execute("INSERT INTO technical_signals (symbol, date) VALUES ('INFY', '2026-12-04')")
    conn.execute("INSERT INTO nt_fno_expiry VALUES ('INFY', '2026-12-10')")
    conn.commit()

    backfill_days_to_expiry(conn)

    row = conn.execute("SELECT days_to_expiry, is_expiry_day FROM technical_signals").fetchone()
    assert (row["days_to_expiry"], row["is_expiry_day"]) == (6, 0)


def test_intraday_features_default_date_is_pinned(monkeypatch):
    import pandas as pd
    import intraday_features as m

    asked = []
    monkeypatch.setattr(m, "compute_intraday_features", lambda d: (asked.append(d), pd.DataFrame())[1])
    m.run()
    assert asked == [PIN]


def test_earnings_beat_default_date_is_pinned(monkeypatch):
    import contextlib
    import earnings_beat_features as m

    asked = []
    engine = type("E", (), {"connect": lambda self: contextlib.nullcontext()})()
    monkeypatch.setattr(m, "get_engine", lambda: engine)
    monkeypatch.setattr(m, "compute_beat_features", lambda conn, as_of: asked.append(as_of) or {})
    monkeypatch.setattr(m, "write_features", lambda conn, d, f: asked.append(d) or 0)
    m.run()
    assert asked == [PIN, PIN]


def test_corporate_calendar_counts_days_from_the_pinned_session():
    from mc_corporate_calendar_fetcher import _build_forward_maps

    events = [{"sc_id": "IT", "event_type": "Board Meeting",
               "disp_date": datetime.date(2026, 12, 9), "ex_date": None, "dividend": None}]
    _, board = _build_forward_maps(events, {"IT": "INFY"})[:2]
    assert board == {"INFY": 5}
