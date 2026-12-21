"""AF-20261221-10: a "NOT significant" verdict must say what edge the sample could have missed.

The 2026-12-21 controls planted a score of known strength through run_backtest: an IC of 0.03 (a normal size for a real
factor) was detected in 3 of 20 runs, and each miss printed the same words as a score with no information at all.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import factor_backtest as fb  # noqa: E402


def test_smallest_provable_edge_is_what_four_in_five_samples_would_detect():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 1.6, 60)
    edge = fb.smallest_provable_edge(pd.Series(x))
    sims = rng.normal(edge, x.std(ddof=1), (4000, 60))
    t = sims.mean(axis=1) / (sims.std(axis=1, ddof=1) / 60 ** 0.5)
    assert 0.75 < (t >= 2).mean() < 0.85


def test_undefined_without_dispersion():
    assert np.isnan(fb.smallest_provable_edge(pd.Series([1.0])))
    assert np.isnan(fb.smallest_provable_edge(pd.Series([1.0, 1.0, 1.0])))


def _result(t, net, edge):
    r = dict.fromkeys(("gross_per_period_pct", "cost_per_period_pct", "net_per_period_pct", "universe_per_period_pct",
                       "universe_annualised_pct", "pct_periods_beating_universe", "avg_oneway_turnover", "annual_cost_drag_pct",
                       "cagr_net_pct", "sharpe_net", "max_drawdown_pct", "clamped_returns"), 0)
    return r | {"factor": "x", "long_short": False, "rebalance_days": 21, "top_k": 50, "cost_bps_per_side": 25, "periods": 70,
                "years": 5.8, "years_positive": "3/6", "excess_by_year_pct": {}, "benchmark_sane": True, "missing_exit_pct": 0,
                "net_excess_vs_universe_pct": net, "excess_t_stat": t, "smallest_provable_edge_pct": edge}


def test_not_significant_states_the_edge_it_could_have_missed(capsys):
    fb._print(_result(0.8, 0.17, 0.55))
    out = capsys.readouterr().out
    assert "NOT significant" in out and "Do not trade" in out
    assert "0.55" in out and "not evidence of no edge" in out


def test_a_significant_loss_is_not_softened(capsys):
    fb._print(_result(-3.1, -0.6, 0.55))
    assert "not evidence of no edge" not in capsys.readouterr().out
