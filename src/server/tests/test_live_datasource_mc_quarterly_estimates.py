"""Live-datasource test for mc_quarterly_estimates_fetcher.py (AF-20261212-08).

Skipped by default; opt in with RUN_LIVE_DATASOURCE_TESTS=1. Never runs in CI.
"""
import math
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import mc_quarterly_estimates_fetcher as mqe  # noqa: E402
from live_datasource_helpers import assert_non_empty_response, assert_numeric_and_finite  # noqa: E402


def _session():
    s = requests.Session()
    s.headers.update(mqe.HEADERS)
    return s


@pytest.mark.live_datasource
class TestMcQuarterlyEstimatesLive:
    def test_reliance_has_real_revenue_and_net_profit_consensus(self):
        # scId=RI is RELIANCE's MoneyControl code (the same one mc_corporate_actions' live test uses).
        rows = mqe.fetch_stock(_session(), "RELIANCE", "RI")
        assert_non_empty_response(rows, "RELIANCE rows")
        assert {r["metric"] for r in rows} == set(mqe.METRICS)
        for r in rows:
            assert_numeric_and_finite(r["actual"], f"{r['metric']}.actual")
            assert_numeric_and_finite(r["estimate"], f"{r['metric']}.estimate")
            assert_numeric_and_finite(r["surprise_pct"], f"{r['metric']}.surprise_pct")
            assert r["basis"] in ("C", "S")
            assert r["label"] in ("positive", "negative", "inline")

    def test_surprise_matches_actual_vs_estimate(self):
        # MC computes the surprise; recomputing it from the two stored numbers catches a column mix-up
        # (e.g. actual and estimate swapped, or a unit scaled on one side only).
        for r in mqe.fetch_stock(_session(), "RELIANCE", "RI"):
            expected = (r["actual"] - r["estimate"]) / abs(r["estimate"]) * 100
            assert math.isclose(r["surprise_pct"], expected, abs_tol=0.6), r

    def test_unknown_scid_is_no_data_not_a_crash(self):
        assert mqe.fetch_estimate(_session(), "ZZZZ99", "revenue", "C") is None

    def test_stored_rows_are_ml_usable(self):
        rows = mqe.fetch_stock(_session(), "RELIANCE", "RI")
        con = pg_memory_conn()
        mqe.ensure_schema(con)
        assert mqe.store(con, rows) == len(rows)
        symbol, metric, period_end, first_seen = con.execute(
            "SELECT symbol, metric, period_end, first_seen_at FROM mc_quarterly_estimates LIMIT 1").fetchone()
        assert symbol == "RELIANCE" and metric in mqe.METRICS
        assert period_end is not None and first_seen is not None
