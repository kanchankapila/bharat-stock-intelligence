"""AF-20261227-06: the repo rate was read from eco_calendar, which never held one, so
RBI_REPO_RATE had no row at all and every Sharpe and Sortino used a hard-coded 6.5%."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import india_macro_fetcher as imf

PAGE = """<tr><th>
    Policy Repo Rate
  </th><td>
    : 6.00%
  </td></tr><tr><th> Standing Deposit Facility Rate </th><td> : 5.75% </td></tr>"""


def test_reads_the_repo_rate_and_not_a_neighbour():
    assert imf._parse_repo_rate(PAGE) == 6.0


@pytest.mark.parametrize("page", ["", "<p>RBI Report on trends 2026</p>", PAGE.replace("6.00", "600.0")])
def test_a_page_without_a_plausible_rate_gives_none(page):
    assert imf._parse_repo_rate(page) is None


def test_rate_and_spread_are_written(monkeypatch):
    written = []
    monkeypatch.setattr(imf, "_fetch_repo_from_rbi", lambda: 6.0)
    monkeypatch.setattr(imf, "_upsert_rows", written.extend)
    assert imf.process_repo_rate(6.8) == {"RBI_REPO_RATE": 6.0, "INDIA_10Y_MINUS_REPO": 0.8}
    assert [(r[1], r[2]) for r in written] == [("RBI_REPO_RATE", 6.0), ("INDIA_10Y_MINUS_REPO", 0.8)]
