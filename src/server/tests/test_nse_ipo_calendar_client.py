"""The IPO fetcher goes through the shared NseClient, not the `nse` package, whose cookie
warm-up page (/option-chain) NSE refused with 403 on 2026-12-03 while the IPO APIs still
answered the homepage-warmed client."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import nse_ipo_calendar_fetcher as ipo


class FakeClient:
    def __init__(self):
        self.urls = []

    def get_json(self, url):
        self.urls.append(url)
        return [{"symbol": url.rsplit("/", 1)[-1]}]


def test_fetch_all_reads_all_three_phases_through_the_shared_client():
    client = FakeClient()
    out = ipo.fetch_all(client=client, today=datetime(2026, 12, 4))
    assert set(out) == {"current", "upcoming", "past"}
    assert client.urls == [
        "https://www.nseindia.com/api/ipo-current-issue",
        "https://www.nseindia.com/api/all-upcoming-issues?category=ipo",
        "https://www.nseindia.com/api/public-past-issues?from_date=05-09-2026&to_date=04-12-2026",
    ]
    assert all(out[p] for p in out)


def test_a_null_body_is_an_empty_phase():
    class NullClient(FakeClient):
        def get_json(self, url):
            return None
    out = ipo.fetch_all(client=NullClient(), today=datetime(2026, 12, 4))
    assert out == {"current": [], "upcoming": [], "past": []}
