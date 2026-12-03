"""Live-datasource test for nse_orderbook_depth_fetcher (data-sources.md mandate, AF-20261203-10).

Calls the fetcher's OWN run() (NseClient, URL builder, parser, writer) for two names against the real NSE quote
service and reads the rows back from a throwaway schema. Outside 09:15-15:15 IST the book is empty or in auction,
so it skips there. Skipped unless RUN_LIVE_DATASOURCE_TESTS=1.
"""
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import nse_orderbook_depth_fetcher as f  # noqa: E402
from live_datasource_helpers import assert_looks_like_ticker, assert_numeric_and_finite  # noqa: E402
from nse_filings_common import NseClient  # noqa: E402


@pytest.mark.live_datasource
def test_two_names_write_a_two_sided_book(pg_conn):
    if not f.in_session(datetime.now(timezone.utc)):
        pytest.skip("outside the continuous session")
    f.ensure_schema(pg_conn)
    stats = f.run(pg_conn, NseClient(max_requests=8), ["RELIANCE", "M&M"])
    assert stats["written"] == 2 and stats["stop"] is None, stats
    rows = pg_conn.execute(
        f"SELECT symbol, last_price, bid_price_1, bid_qty_1, ask_price_1, ask_qty_1, total_buy_qty, total_sell_qty, "
        f"nse_time FROM {f.TABLE}").fetchall()
    assert len(rows) == 2
    for row in rows:
        r = [row[i] for i in range(9)]
        assert_looks_like_ticker(r[0])
        for v, col in zip(r[1:8], ("last_price", "bid_price_1", "bid_qty_1", "ask_price_1", "ask_qty_1",
                                   "total_buy_qty", "total_sell_qty")):
            assert_numeric_and_finite(v, context=f"{f.TABLE}.{col}")
        assert r[2] < r[4], "best bid must sit below best ask"
        assert r[8] is not None
