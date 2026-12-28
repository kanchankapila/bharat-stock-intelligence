"""Live-datasource test for nse_short_selling_fetcher (data-sources.md mandate): its own run() against the real NSE files,
written into a throwaway schema and read back. Skipped unless RUN_LIVE_DATASOURCE_TESTS=1."""
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import nse_short_selling_fetcher as ss  # noqa: E402
from live_datasource_helpers import assert_looks_like_ticker, assert_numeric_and_finite  # noqa: E402
from nse_filings_common import NseClient, today_ist  # noqa: E402
from test_nse_short_selling_fetcher import db  # noqa: E402,F401


@pytest.mark.live_datasource
def test_recent_files_write_typed_rows(db):  # noqa: F811
    out = ss.run(db, NseClient(max_requests=12), today_ist() - timedelta(days=7), today_ist())
    assert out["found"] > 0 and out["written"] > 20, out
    for sym, pub, traded, qty in db.execute("SELECT symbol, published_date, trade_date, quantity FROM nse_short_selling").fetchall():
        assert_looks_like_ticker(sym, context="nse_short_selling.symbol")
        assert_numeric_and_finite(qty, context="nse_short_selling.quantity")
        assert date.fromisoformat(str(traded)[:10]) < date.fromisoformat(str(pub)[:10])
