"""Live-datasource test for earnings_surprise_fetcher.py (see CLAUDE.md's "Adding a new data source" mandatory rule)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import earnings_surprise_fetcher as esf
from live_datasource_helpers import assert_numeric_and_finite


@pytest.mark.live_datasource
@pytest.mark.parametrize("mcsymbol,expected_basis", [("RI", "C"), ("TCS", "C"), ("HDF01", "S"), ("SBI", "S")])
def test_real_endpoints_produce_ml_usable_rows(mcsymbol, expected_basis):
    """Reliance and TCS are forecast on consolidated figures, HDFC Bank only on standalone ones, SBI's consolidated series stopped in 2024."""
    basis, rows = esf.fetch_stock(esf.requests.Session(), mcsymbol)
    assert basis == expected_basis
    annual = [r for r in rows if r["period_type"] == "annual"]
    assert annual, f"no completed year for {mcsymbol}: the endpoint may be down or changed"
    for row in rows:
        assert row["period_date"] and row["beat_score"] in (-1, 0, 1) and row["beat_type"] in ("positive", "negative", "inline")
    for row in annual:
        assert_numeric_and_finite(row["eps_actual"], context="annual.eps_actual")
