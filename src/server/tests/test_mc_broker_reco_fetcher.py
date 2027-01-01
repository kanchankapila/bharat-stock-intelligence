"""Regression test for mc_broker_reco_fetcher.py's fetch_recos() pagination bug, found
2026-07-31 while writing its live_datasource test: the MC broker-reco API's reco_data is
NOT sorted chronologically (live-verified: a single 100-row page mixed 2025-04-29 through
2026-07-28 entry_dates with no discernible order). The old code broke out of the ENTIRE
fetch on the first stale row found per page, silently dropping genuinely recent recs that
happened to sit later in the same page -- and could return a fully empty result on a day
the very first row was old, even though the same page held real recent recos.
"""
import datetime as real_datetime
import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mc_broker_reco_fetcher as mbr


def _make_row(entry_date, scid="TESTCO"):
    return {
        "scId": scid, "stock_name": "Test Co", "organization": "Test Broker",
        "recommend_flag": "BUY", "recommended_price": "100", "target": "120",
        "entry_date": entry_date, "recommend_date": entry_date[:10],
    }


class TestFetchRecosNonChronologicalOrdering:
    def test_recent_row_after_a_stale_row_on_the_same_page_is_kept(self):
        """A page with an OLD row first and a RECENT row later must keep the recent one --
        this is exactly the shape of the real API response that broke the old code."""
        page = [
            _make_row("2025-04-29 20:51:52"),   # stale (>10 days old)
            _make_row("2026-07-28 14:24:49"),   # recent
        ]
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"success": 1, "data": {"reco_data": page}}

        call_count = {"n": 0}

        def fake_retry_get(*args, **kwargs):
            call_count["n"] += 1
            if call_count["n"] > 1:
                empty = MagicMock()
                empty.json.return_value = {"success": 1, "data": {"reco_data": []}}
                return empty
            return mock_resp

        with patch("mc_broker_reco_fetcher.retry_get", side_effect=fake_retry_get), \
             patch("mc_broker_reco_fetcher.datetime") as mock_dt:
            mock_dt.datetime.now.return_value = real_datetime.datetime(2026, 7, 31, 12, 0, 0)
            mock_dt.datetime.strptime = real_datetime.datetime.strptime
            mock_dt.timedelta = real_datetime.timedelta
            recos = mbr.fetch_recos(lookback_days=10)

        assert len(recos) == 1, f"expected exactly the 1 recent row to survive, got {len(recos)}"
        assert recos[0]["entry_date"] == "2026-07-28 14:24:49"

    def test_all_stale_page_returns_empty_without_crashing(self):
        page = [_make_row("2025-01-01 00:00:00")]
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"success": 1, "data": {"reco_data": page}}

        call_count = {"n": 0}

        def fake_retry_get(*args, **kwargs):
            call_count["n"] += 1
            if call_count["n"] > 1:
                empty = MagicMock()
                empty.json.return_value = {"success": 1, "data": {"reco_data": []}}
                return empty
            return mock_resp

        with patch("mc_broker_reco_fetcher.retry_get", side_effect=fake_retry_get), \
             patch("mc_broker_reco_fetcher.datetime") as mock_dt:
            mock_dt.datetime.now.return_value = real_datetime.datetime(2026, 7, 31, 12, 0, 0)
            mock_dt.datetime.strptime = real_datetime.datetime.strptime
            mock_dt.timedelta = real_datetime.timedelta
            recos = mbr.fetch_recos(lookback_days=10)

        assert recos == []


def _reco(org, heading_target, target=6700.0, scid="HAL", file="20261221_HAL-2112026-emkay.pdf", entry="2026-12-21 10:08:10"):
    return {
        "scid": scid, "organization": org, "target": target, "entry_date": entry,
        "heading": f"Buy Hindustan Aeronautics; target of Rs {heading_target}: {org}", "attachment": f"https://x/{file}",
        "recommend_flag": "BUY",
    }


class TestOwnCalls:
    """AF-20261226-01: MoneyControl shows a stock's newest call on the row of each broker that covered it earlier."""

    def test_only_the_broker_whose_heading_matches_is_kept(self):
        rows = [_reco("Motilal Oswal", "5,900"), _reco("Emkay", "6,700"), _reco("Choice", "5800")]
        assert [r["organization"] for r in mbr.own_calls(rows)] == ["Emkay"]

    def test_a_stale_row_of_the_same_broker_does_not_win_the_key(self):
        rows = [_reco("Emkay", "6700"), _reco("Emkay", "5950")]
        kept = mbr.own_calls(rows)
        assert len(kept) == 1 and "6700" in kept[0]["heading"]

    def test_file_name_settles_two_brokers_with_the_same_target(self):
        rows = [_reco(o, "350", 350.0, "PMW", "Park-Medi-World-2212026-choice.pdf") for o in ("Emkay", "Choice")]
        assert [r["organization"] for r in mbr.own_calls(rows)] == ["Choice"]

    def test_short_file_tag_and_a_stock_name_that_looks_like_a_broker(self):
        rows = [_reco(o, "1900", 1900.0, "CHOLA", "Cholamandalam-2212026-geo.pdf") for o in ("Choice", "Geojit")]
        assert [r["organization"] for r in mbr.own_calls(rows)] == ["Geojit"]

    def test_both_stay_when_the_file_names_neither(self):
        rows = [_reco(o, "350", 350.0, "PMW", "report.pdf") for o in ("Emkay", "Choice")]
        assert len(mbr.own_calls(rows)) == 2

    def test_separate_calls_and_headings_without_a_target_are_kept(self):
        rows = [_reco("Emkay", "6700"), _reco("Emkay", "6700", entry="2026-11-02 10:00:00"),
                {**_reco("Choice", "1", 580.0, "CIL14"), "heading": ""}]
        assert len(mbr.own_calls(rows)) == 3

    def test_already_stored_repeats_count_once(self):
        import pandas as pd
        stored = pd.DataFrame([
            {"symbol": "HAL", "recommend_flag": "BUY", "recommended_price": 5560.0, "target": 6700.0,
             "entry_date": "2026-12-21 10:08:10"}] * 5)
        latest = pd.DataFrame([{"symbol": "HAL", "date": "2026-12-24"}])
        written = []
        with patch("mc_broker_reco_fetcher.read_df", side_effect=[stored, latest]), \
             patch("mc_broker_reco_fetcher.executemany", side_effect=lambda sql, rows: written.extend(rows)):
            mbr.backfill_technical_signals(7)
        assert written[0][0] == 1


class TestSlowVendorSpell:
    def test_a_two_minute_outage_does_not_lose_the_night(self, monkeypatch):
        """2027-01-01 19:42 IST: page 0 timed out three times in 95 seconds and ml-daily-ops was
        reported failed; the same request answered later that night. Runs the real retry_get on a fake
        clock: the vendor sends nothing for two minutes, then answers."""
        import fetch_utils

        clock = {"t": 0.0}
        monkeypatch.setattr(fetch_utils.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
        now = real_datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        class Vendor:
            @staticmethod
            def get(url, timeout, **_kw):
                if clock["t"] < 120:
                    clock["t"] += timeout
                    raise TimeoutError("0 bytes received")
                resp = MagicMock()
                rows = [_make_row(now)] if "start=0&" in url else []
                resp.json.return_value = {"success": 1, "data": {"reco_data": rows}}
                return resp

        monkeypatch.setattr(mbr, "cffi_req", Vendor)
        assert len(mbr.fetch_recos()) == 1
