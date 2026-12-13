"""Screener oscillator-label policy (AF-20261213-04, wired 2026-12-13 after the pre-registered replay
read SHIP) and the benchmark candidate (AF-20261213-05, still unwired)."""
import pytest

from pg_test_support import pg_memory_conn
from screener_catalog_enricher import classify_screener, resolve_screener_defaults
from screener_features_fetcher import _name_to_signal
from screener_performance import _write_phase_b_row
from screener_policy_candidates import (
    apply_oscillator_policy, date_mean_benchmark, excess_outcome, measured_oscillator_bias)

OVERSOLD = ["CCI Oversold", "15 min Willaims %R in Oversold zone",
            "Oversold by 2H Money Flow Index (MFI)", "Oversold on both Month RSI and Month MFI"]
OVERBOUGHT = ["15 min Williams %R in Overbought zone", "Month Stochastic oscillator overbought"]


@pytest.mark.parametrize("name", OVERSOLD)
def test_oversold_is_bearish_on_the_measured_rule(name):
    assert measured_oscillator_bias(name) == "bearish"


@pytest.mark.parametrize("name", OVERBOUGHT)
def test_overbought_carries_no_direction(name):
    assert measured_oscillator_bias(name) == "neutral"


@pytest.mark.parametrize("name", ["Golden Cross", "Stocks with their SMA150 trading above their SMA200", ""])
def test_other_screeners_have_no_opinion(name):
    assert measured_oscillator_bias(name) is None


@pytest.mark.parametrize("name", OVERSOLD + OVERBOUGHT)
def test_enricher_label_agrees_with_measured_rule(name):
    assert resolve_screener_defaults("technical", None, name, "trendlyne")[0] == measured_oscillator_bias(name)
    assert classify_screener(name) == measured_oscillator_bias(name)


@pytest.mark.parametrize("name,expected", [(n, 0.0) for n in OVERSOLD] + [(n, 1.0) for n in OVERBOUGHT])
def test_feature_builder_name_signal_agrees(name, expected):
    # compute_features counts a name signal of 2.0 as bullish and 0.0 as bearish, beside the stored label
    assert _name_to_signal(name) == expected


def test_apply_relabels_only_oscillator_rows_in_both_tables():
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE screener_master (scan_id TEXT, source TEXT, name TEXT, inferred_sentiment TEXT);
        CREATE TABLE screener_catalog (screener_id TEXT, source TEXT, screener_name TEXT, signal_bias TEXT);
        INSERT INTO screener_master VALUES
          ('1','Trendlyne','CCI Oversold','bullish'), ('2','Trendlyne','Month Stochastic oscillator overbought','bearish'),
          ('3','Trendlyne','Golden Cross','bullish'), ('4','Trendlyne','RSI Oversold','bearish');
        INSERT INTO screener_catalog VALUES
          ('1','trendlyne','CCI Oversold','bullish'), ('2','trendlyne','Month Stochastic oscillator overbought','bearish'),
          ('3','trendlyne','Golden Cross','bullish');
    """)
    assert apply_oscillator_policy(conn) == 4
    assert dict(conn.execute("SELECT scan_id, inferred_sentiment FROM screener_master").fetchall()) == {
        "1": "bearish", "2": "neutral", "3": "bullish", "4": "bearish"}
    assert dict(conn.execute("SELECT screener_id, signal_bias FROM screener_catalog").fetchall()) == {
        "1": "bearish", "2": "neutral", "3": "bullish"}
    assert apply_oscillator_policy(conn) == 0


def test_date_mean_benchmark_counts_each_symbol_once_per_date():
    rows = [("A", "d1", 2.0), ("A", "d1", 2.0), ("B", "d1", 0.0), ("A", "d2", -4.0)]
    assert date_mean_benchmark(rows) == {"d1": 1.0, "d2": -4.0}


def test_stock_matching_its_universe_is_not_a_win_when_nifty_fell():
    # 2026-05..11: Nifty 20d mean -0.99%, screened stocks +0.97%. A stock that merely matched
    # the screened universe was labelled WIN against Nifty.
    assert excess_outcome(1.0, -1.0, band=0.5) == "WIN"
    assert excess_outcome(1.0, 1.0, band=0.5) == "NEUTRAL"
    assert excess_outcome(-1.0, 1.0, band=0.5) == "LOSS"


def test_phase_b_today_labels_the_universe_average_a_win():
    seen = {}

    class Conn:
        def execute(self, sql, params):
            seen["outcome"] = params[6]

    _write_phase_b_row(Conn(), "trendlyne", "s", "A", "2026-06-01",
                       {"return_5d": 0, "return_10d": 0, "return_20d": 1.0, "return_60d": 0, "return_120d": 0},
                       -1.0)
    assert seen["outcome"] == "WIN"
