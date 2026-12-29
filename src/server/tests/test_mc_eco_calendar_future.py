"""AF-20261204-07: MoneyControl lists only today's events; InvestSights supplies the coming weeks for India and the US."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mc_eco_calendar_fetcher as mec  # noqa: E402
from pg_test_support import pg_memory_conn  # noqa: E402


def _ev(i, title, day, time, importance, country, prev=None, forecast=None, actual=None):
    return {"id": i, "title": title, "event_date": day, "event_time": time, "importance": importance, "country": country,
            "previous_value": prev, "forecast_value": forecast, "actual_value": actual}


def test_times_are_moved_to_ist_and_the_period_is_taken_off_the_name():
    rows = mec.future_rows([_ev(7, "Inflation Rate YoY (Dec)", "2027-01-12", "10:30", "Medium", "IN", "0.71", "1.4"),
                            _ev(8, "Fed Interest Rate Decision", "2027-01-27", "19:00", "High", "US"),
                            _ev(9, "Redbook YoY (Jan/09)", "2027-01-12", "13:55", "Low", "US"),
                            _ev(10, "Republic Day", "2027-01-26", "00:00", "None", "IN")])
    assert [r[:8] for r in rows] == [
        ("IS-7", "2027-01-12", "16:00", "IND", "India", "Inflation Rate YoY", "Calendar", 2),
        ("IS-8", "2027-01-28", "00:30", "USA", "United States", "Fed Interest Rate Decision", "Calendar", 3)]
    assert rows[0][8:11] == ("", "0.71", "1.4")


def test_an_event_moneycontrol_also_lists_is_kept_once(monkeypatch):
    conn = pg_memory_conn()
    conn.executescript("CREATE TABLE eco_calendar (calendar_id TEXT PRIMARY KEY, event_date DATE, event_time TEXT, country TEXT, country_name TEXT,"
                       " event_name TEXT, category TEXT, impact INTEGER, actual TEXT, previous TEXT, consensus TEXT, reference TEXT, symbol TEXT, fetched_at TEXT);")
    monkeypatch.setattr(mec, "executemany", conn.executemany)
    monkeypatch.setattr(mec, "execute", conn.execute)
    conn.execute("INSERT INTO eco_calendar (calendar_id, event_date, country, event_name) VALUES ('445', '2026-12-29', 'USA', 'New Home Sales')")
    mec.store_future(mec.future_rows([_ev(1, "New Home Sales (Nov)", "2026-12-29", "15:00", "Medium", "US"),
                                      _ev(2, "Inflation Rate YoY (Dec)", "2027-01-12", "10:30", "Medium", "IN")]))
    assert sorted(r[0] for r in conn.execute("SELECT calendar_id FROM eco_calendar").fetchall()) == ["445", "IS-2"]
