"""Live-datasource test for nse_holiday_fetcher.py (needs a warmed NSE session, no auth)."""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nse_holiday_fetcher as nhf


@pytest.mark.live_datasource
def test_real_list_covers_the_current_year():
    official = nhf.fetch_holidays()
    year = datetime.date.today().year
    this_year = {d for d in official if d.year == year}
    assert len(this_year) >= nhf.MIN_FULL_YEAR
    assert datetime.date(year, 1, 26) in this_year
    assert all(official[d] for d in this_year)
