"""AF-20261221-09: market_holidays must receive NSE's own future dates."""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nse_holiday_fetcher as nhf
from as_of import is_trading_session

D = datetime.date
TODAY = D(2026, 12, 22)


def _official(year, n=12):
    """n Mondays of `year`: enough rows to count as a full list."""
    first = D(year, 1, 1)
    first += datetime.timedelta(days=(7 - first.weekday()) % 7)
    return {first + datetime.timedelta(days=28 * i): f"Holiday {i}" for i in range(n)}


@pytest.fixture
def conn(pg_db_conn):
    pg_db_conn.execute("DELETE FROM market_holidays")
    pg_db_conn.commit()
    return pg_db_conn


def _stored(conn):
    return {str(r[0])[:10] for r in conn.execute("SELECT date FROM market_holidays").fetchall()}


def test_parses_the_real_response_shape():
    payload = {"CM": [{"tradingDate": "26-Jan-2027", "weekDay": "Tuesday", "description": "Republic Day"}],
               "CBM": [{"tradingDate": "01-Apr-2027", "weekDay": "Thursday", "description": "Bank closing"}]}
    assert nhf.parse_holidays(payload) == {D(2027, 1, 26): "Republic Day"}


@pytest.mark.parametrize("payload", [{}, {"CM": []}, {"CM": None}, []])
def test_an_empty_or_unknown_response_is_an_error_not_a_year_without_holidays(payload):
    with pytest.raises(ValueError):
        nhf.parse_holidays(payload)


def test_future_dates_are_loaded_and_close_the_session(conn):
    assert is_trading_session("2027-01-26", conn)
    added, removed = nhf.sync_holidays(conn, {D(2027, 1, 26): "Republic Day"}, TODAY)
    assert (added, removed) == ([D(2027, 1, 26)], [])
    assert not is_trading_session("2027-01-26", conn)


def test_weekend_entries_are_skipped_and_a_second_run_changes_nothing(conn):
    official = {D(2027, 8, 15): "Independence Day", D(2027, 1, 26): "Republic Day"}
    nhf.sync_holidays(conn, official, TODAY)
    assert _stored(conn) == {"2027-01-26"}
    assert nhf.sync_holidays(conn, official, TODAY) == ([], [])


def test_a_moved_holiday_replaces_its_old_future_date(conn):
    official = _official(2027)
    nhf.sync_holidays(conn, {**official, D(2027, 6, 16): "Muharram"}, TODAY)
    added, removed = nhf.sync_holidays(conn, {**official, D(2027, 6, 15): "Muharram"}, TODAY)
    assert (added, removed) == ([D(2027, 6, 15)], [D(2027, 6, 16)])


def test_past_dates_and_uncovered_or_truncated_years_are_never_removed(conn):
    for d in ("2026-09-14", "2027-06-16", "2028-01-26"):
        conn.execute("INSERT INTO market_holidays (date, exchange, description) VALUES (?, 'NSE', 'x')", (d,))
    conn.commit()
    _, removed = nhf.sync_holidays(conn, {**_official(2026), **_official(2027, n=3)}, TODAY)
    assert removed == []
    assert {"2026-09-14", "2027-06-16", "2028-01-26"} <= _stored(conn)


def test_a_failed_fetch_exits_nonzero(monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("HTTP 403")
    monkeypatch.setattr(nhf, "fetch_holidays", boom)
    monkeypatch.setattr(sys, "argv", ["nse_holiday_fetcher.py"])
    assert nhf.main() == 1
