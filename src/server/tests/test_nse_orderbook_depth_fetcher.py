"""nse_orderbook_depth_fetcher: parsing, the 15:15 cut-off and the stop on a refusing host (AF-20261203-10)."""
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nse_orderbook_depth_fetcher as f  # noqa: E402
from nse_filings_common import NseBlocked, NseFetchError  # noqa: E402

AT_10 = datetime(2026, 12, 3, 4, 30, tzinfo=timezone.utc)      # 10:00 IST Thursday
AT_1516 = datetime(2026, 12, 3, 9, 46, tzinfo=timezone.utc)    # 15:16 IST: F&O closing auction


def payload(symbol="RELIANCE", **book):
    base = {f"{s}{k}{i}": 0 for s in ("buy", "sell") for k in ("Price", "Quantity") for i in range(1, 6)}
    base.update(buyPrice1=1334.2, buyQuantity1=1976, sellPrice1=1334.7, sellQuantity1=389, lastPrice=1334.3,
                totalBuyQuantity=1050084, totalSellQuantity=1068126)
    base.update(book)
    return {"equityResponse": [{"orderBook": base, "lastUpdateTime": "03-Dec-2026 10:00:07",
                                "metaData": {"symbol": symbol, "casStatus": False},
                                "tradeInfo": {"totalTradedVolume": 14191087, "impactCost": 0.01}}]}


def test_parse_keeps_levels_and_stores_empty_ones_as_null():
    row = f.parse_depth(payload(), "RELIANCE", AT_10)
    assert (row["bid_price_1"], row["bid_qty_1"], row["ask_price_1"], row["ask_qty_1"]) == (1334.2, 1976, 1334.7, 389)
    assert row["bid_price_2"] is None and row["ask_qty_5"] is None, "an empty level must not be stored as 0"
    assert row["total_buy_qty"] == 1050084 and row["traded_volume"] == 14191087 and row["cas_status"] is False
    assert row["nse_time"].isoformat() == "2026-12-03T10:00:07+05:30" and row["observed_at"] == AT_10
    assert set(row) == set(f.COLUMNS)


@pytest.mark.parametrize("bad", [{}, {"equityResponse": []}, payload(symbol="TCS"),
                                 payload(buyPrice1=0, sellPrice1=0)])
def test_parse_rejects_a_payload_without_this_symbols_book(bad):
    assert f.parse_depth(bad, "RELIANCE", AT_10) is None


def test_session_window_ends_before_the_closing_auction():
    assert f.in_session(AT_10) and not f.in_session(AT_1516)
    assert not f.in_session(datetime(2026, 12, 5, 4, 30, tzinfo=timezone.utc))   # Saturday


class _Client:
    def __init__(self, results):
        self.results, self.urls = list(results), []

    def get_json(self, url):
        self.urls.append(url)
        r = self.results.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


class _Conn:
    def __init__(self):
        self.rows = []

    def execute(self, sql, params):
        self.rows.append(params)

    def commit(self):
        pass


def test_run_stops_at_a_refusing_host_and_survives_one_bad_symbol():
    client = _Client([NseFetchError("HTTP 404"), payload("M&M"), NseBlocked("3 consecutive 403"), payload("TCS")])
    conn = _Conn()
    stats = f.run(conn, client, ["BAD", "M&M", "INFY", "TCS"], clock=lambda: AT_10)
    assert stats["failed"] == 1 and stats["written"] == 1 and stats["stop"].startswith("NseBlocked")
    assert len(client.urls) == 3, "no request after the block"
    assert "symbol=M%26M" in client.urls[1]


def test_run_takes_nothing_after_1515():
    client = _Client([payload()])
    stats = f.run(_Conn(), client, ["RELIANCE"], clock=lambda: AT_1516)
    assert stats["stop"] == "session closed" and client.urls == []
