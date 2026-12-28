"""AF-20261228-07: MarketsMojo sends some index points that are not prices. They must not be stored."""
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from marketsmojo_index_fetcher import IST, clean_points, fetch_upstox_history, write_index_history  # noqa: E402
from pg_test_support import pg_memory_conn  # noqa: E402


def _series(prices, start=date(2024, 1, 1), step=1):
    return [{"date": start + timedelta(days=i * step), "price": p} for i, p in enumerate(prices)]


def _prices(rows):
    return [r["price"] for r in rows]


def test_traded_value_in_the_price_field_is_dropped():
    good = [4700.0 + i for i in range(12)]
    assert _prices(clean_points(143, _series(good[:6] + [12093358.08] + good[6:]))) == good


def test_four_days_on_the_wrong_scale_are_dropped():
    good = [7700.0 + i for i in range(14)]
    assert _prices(clean_points(62, _series(good[:7] + [755.85, 756.74, 752.49, 750.87] + good[7:]))) == good


def test_overflow_value_is_dropped_even_with_no_neighbours():
    rows = _series([1062.46, 655.36, 906.75], step=60)
    assert _prices(clean_points(10, rows)) == [1062.46, 906.75]


def test_a_frozen_price_is_not_stored_as_new_days():
    rows = _series([5000.0, 5010.0] + [5020.5] * 8)
    assert _prices(clean_points(45, rows)) == [5000.0, 5010.0, 5020.5]


def test_one_repeated_close_is_kept():
    rows = _series([100.0, 101.0, 101.0, 102.0])
    assert clean_points(510, rows) == rows


def test_a_crash_and_a_series_with_long_gaps_are_kept():
    crash = _series([11200.0, 10450.0, 9600.0, 9950.0, 9200.0, 8960.0, 8460.0, 8260.0, 8745.0, 7610.0, 7800.0])
    assert clean_points(123, crash) == crash
    sparse = _series([4107.58, 5919.78, 9293.94], step=500)
    assert clean_points(202, sparse) == sparse


def test_a_full_run_does_not_overwrite_a_repaired_close():
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE marketsmojo_index_history (
            index_id INTEGER, name TEXT, date TEXT, price REAL, fetched_at TEXT, PRIMARY KEY (index_id, date)
        );
        INSERT INTO marketsmojo_index_history VALUES (1, 'SENSEX', '2017-10-25', 33042.5, 'repaired');
    """)
    rows = [{"date": "2017-10-24", "price": 32607.34}, {"date": "2017-10-25", "price": 32738.49}]
    write_index_history(conn, 1, "SENSEX", rows, "2026-12-28", known=None)
    stored = conn.execute("SELECT date, price FROM marketsmojo_index_history ORDER BY date").fetchall()
    assert [(r[0], round(r[1], 2)) for r in stored] == [("2017-10-24", 32607.34), ("2017-10-25", 33042.5)]


class _Upstox:
    """History without the running day, and the running day on the intraday route, as the real routes answer."""
    def get(self, url, timeout):
        today = [["2026-12-28T00:00:00+05:30", 1, 1, 1, 82450.44, 0, 0]]
        past = [["2026-12-24T00:00:00+05:30", 1, 1, 1, 82179.2, 0, 0], ["2026-12-23T00:00:00+05:30", 1, 1, 1, 0, 0, 0]]
        candles = today if "/intraday/" in url else past
        return type("R", (), {"raise_for_status": lambda self: None, "json": lambda self: {"data": {"candles": candles}}})()


def test_todays_close_is_stored_only_after_the_market_has_closed():
    during = fetch_upstox_history(1, _Upstox(), datetime(2026, 12, 28, 15, 10, tzinfo=IST))
    after = fetch_upstox_history(1, _Upstox(), datetime(2026, 12, 28, 21, 0, tzinfo=IST))
    assert _prices(during) == [82179.2]  # the zero candle is dropped too
    assert _prices(after) == [82179.2, 82450.44]
