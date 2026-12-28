"""AF-20261228-08: an index bar read before the close must not be stored as that day's bar."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mc_index_ohlc_fetcher import finished_days  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
ROWS = [{"date": "2026-12-24", "close": 1.0}, {"date": "2026-12-28", "close": 2.0}]


def test_the_running_day_is_left_out_until_the_close_is_final():
    assert finished_days(ROWS, datetime(2026, 12, 28, 15, 20, tzinfo=IST)) == ROWS[:1]
    assert finished_days(ROWS, datetime(2026, 12, 28, 21, 0, tzinfo=IST)) == ROWS
