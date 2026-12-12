"""Offline tests for mc_quarterly_estimates_fetcher.py (AF-20261212-08). No network."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import mc_quarterly_estimates_fetcher as mqe  # noqa: E402

# Verbatim from the live probe of BEL (BE03), 2026-12-12.
BEL_REVENUE = {"quarter": "Sep 2026", "actual": "7,328", "estimates": "6,696",
               "surprise": "9.44%", "type": "positive"}


class TestParse:
    def test_strips_thousands_comma_and_percent_sign(self):
        row = mqe.parse_estimate("BEL", "revenue", "C", BEL_REVENUE)
        assert row["actual"] == 7328.0
        assert row["estimate"] == 6696.0
        assert row["surprise_pct"] == 9.44
        assert row["label"] == "positive"
        assert row["period_end"] == "2026-09-30"

    def test_empty_string_is_null_never_zero(self):
        # hits-misses sends "" for estimates/surprise; the number must stay NULL, not become 0.0.
        row = mqe.parse_estimate("BEL", "revenue", "C", {**BEL_REVENUE, "estimates": "", "surprise": ""})
        assert row["actual"] == 7328.0
        assert row["estimate"] is None and row["surprise_pct"] is None

    def test_nan_and_garbage_are_null(self):
        row = mqe.parse_estimate("BEL", "revenue", "C", {**BEL_REVENUE, "estimates": "nan", "surprise": "n/a"})
        assert row["estimate"] is None and row["surprise_pct"] is None

    def test_no_numbers_or_bad_quarter_yields_no_row(self):
        assert mqe.parse_estimate("BEL", "revenue", "C", None) is None
        assert mqe.parse_estimate("BEL", "revenue", "C", {**BEL_REVENUE, "actual": "", "estimates": ""}) is None
        assert mqe.parse_estimate("BEL", "revenue", "C", {**BEL_REVENUE, "quarter": "FY26"}) is None

    def test_period_end_is_the_last_day_of_the_quarter_month(self):
        assert mqe._period_end("Mar 2028") == "2028-03-31"
        assert mqe._period_end("Jun 2026") == "2026-06-30"
        assert mqe._period_end("Dec 2025") == "2025-12-31"
        assert mqe._period_end("Foo 2026") is None

    def test_eps_is_not_fetched(self):
        # eps comes back rounded to whole rupees (BEL actual "2" vs estimate "2"), so its surprise is noise.
        assert "eps" not in mqe.METRICS


class TestStore:
    def _row(self, **kw):
        return {**mqe.parse_estimate("BEL", "revenue", "C", BEL_REVENUE), **kw}

    def test_unchanged_rows_are_not_rewritten_and_first_seen_never_moves(self):
        con = pg_memory_conn()
        mqe.ensure_schema(con)
        assert mqe.store(con, [self._row()]) == 1
        first = con.execute("SELECT first_seen_at, fetched_at FROM mc_quarterly_estimates").fetchone()

        assert mqe.store(con, [self._row()]) == 0  # identical payload next week: nothing touched
        assert con.execute("SELECT first_seen_at, fetched_at FROM mc_quarterly_estimates").fetchone() == first

    def test_a_changed_value_updates_the_row_but_keeps_first_seen_at(self):
        con = pg_memory_conn()
        mqe.ensure_schema(con)
        mqe.store(con, [self._row()])
        first_seen = con.execute("SELECT first_seen_at FROM mc_quarterly_estimates").fetchone()[0]

        assert mqe.store(con, [self._row(estimate=6700.0, surprise_pct=9.37)]) == 1
        estimate, first_seen_after = con.execute(
            "SELECT estimate, first_seen_at FROM mc_quarterly_estimates").fetchone()
        assert estimate == 6700.0
        assert first_seen_after == first_seen

    def test_consolidated_and_standalone_rows_coexist(self):
        con = pg_memory_conn()
        mqe.ensure_schema(con)
        mqe.store(con, [self._row(basis="C"), self._row(basis="S", actual=1.0)])
        assert con.execute("SELECT count(*) FROM mc_quarterly_estimates").fetchone()[0] == 2
