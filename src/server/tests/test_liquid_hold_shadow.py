"""AF-20261225-01: published Buys held 10 sessions in names trading Rs 50 crore or more a day."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import liquid_hold_shadow as L  # noqa: E402


def _panel(sessions, edge, n=40, late_edge=None):
    """`edge` is what Buys earn over the rest per trade; `late_edge` replaces it from session 201."""
    rng = np.random.default_rng(1)
    rows = []
    for i, d in enumerate(pd.bdate_range("2026-12-28", periods=sessions)):
        e = late_edge if late_edge is not None and i >= 200 else edge
        for s in range(n):
            buy = s < 10
            r = rng.normal(0, 0.03) + (e if buy else 0.0)
            rows.append((d, f"S{s}", 80.0 if buy else 40.0, "Buy" if buy else "Hold", r, r))
    return pd.DataFrame(rows, columns=["date", "symbol", "unified_score", "classification", "fwd_10", "raw_fwd_10"])


def test_no_verdict_before_the_early_stop_point():
    assert L.grade(_panel(99, edge=-0.05))["verdict"] == "LOW-DATA"


def test_a_losing_rule_stops_early_and_stays_stopped():
    assert L.grade(_panel(100, edge=0.0))["verdict"] == "STOPPED"      # costs alone make the excess negative
    late = _panel(260, edge=0.0)
    late.loc[(late["date"] > sorted(late["date"].unique())[120]) & (late["classification"] == "Buy"), ["fwd_10", "raw_fwd_10"]] += 0.10
    assert L.grade(late)["verdict"] == "STOPPED"


def test_a_winning_rule_waits_for_the_full_sample_then_passes():
    assert L.grade(_panel(199, edge=0.03))["verdict"] == "LOW-DATA"
    assert L.grade(_panel(200, edge=0.03))["verdict"] == "PASS"


def test_sessions_after_the_verdict_do_not_change_it():
    a, b = L.grade(_panel(200, edge=0.03)), L.grade(_panel(300, edge=0.03, late_edge=-0.20))
    assert b["verdict"] == "PASS" and b["primary"] == a["primary"]


def test_cost_is_charged_and_the_cheaper_reading_sits_beside_it():
    r = L.grade(_panel(60, edge=0.03))
    assert abs(r["at_0.30%"]["mean_excess_pct"] - r["primary"]["mean_excess_pct"] - 0.20) < 1e-9


def test_ungraded_sessions_and_an_empty_start_are_not_results():
    p = _panel(20, edge=0.03)
    p.loc[p["date"] >= sorted(p["date"].unique())[10], ["fwd_10", "raw_fwd_10"]] = np.nan
    assert L.grade(p)["graded_sessions"] == 10
    empty = L.grade(p.iloc[0:0])
    assert empty["graded_sessions"] == 0 and empty["verdict"] == "LOW-DATA"


def test_the_frozen_rules():
    p = L.PROTOCOL
    assert (p["start_date"], p["min_adt"], p["horizon"], p["cost_round_trip"]) == ("2026-12-28", 500_000_000, 10, 0.005)
    assert (p["early_stop_sessions"], p["verdict_sessions"]) == (100, 200)
