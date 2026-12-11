"""factor_edge's USABLE bar: |rank_IC| >= 0.03 AND a calibrated significance test on the daily IC
series (owner decision 2026-12-11, AF-20261210-15). It replaced hit_AUC >= 0.55, which needs an IC
of about 0.11 under a per-date Gaussian model, so the AUC half decided every verdict: live,
win_probability h5 read IC +0.047 with AUC 0.506 pooled / 0.524 per date and could never pass.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import factor_edge as fe


def _panel(signal, dates=120, syms=150, h=5, seed=0):
    rng = np.random.default_rng(seed)
    score = rng.normal(size=(dates, syms))
    fwd = signal * score + rng.normal(size=(dates, syms))
    d = pd.DataFrame({"date": np.repeat(pd.bdate_range("2025-01-01", periods=dates), syms),
                      "symbol": np.tile(np.arange(syms), dates),
                      "score": score.ravel(), f"fwd_{h}": fwd.ravel()})
    d[f"xs_{h}"] = d.groupby("date")[f"fwd_{h}"].transform(lambda x: x - x.median())
    return d


def test_a_modest_significant_ic_is_usable_even_with_auc_near_chance():
    # The live win_probability h5 shape: IC 0.047, eff 24.4, AUC 0.524 -- "no edge" under the AUC bar.
    assert fe._verdict(mic=0.047, ic_p=0.01, dates=122, symbols=2423, horizon=5) == "USABLE"


def test_an_insignificant_ic_is_no_edge():
    assert fe._verdict(mic=0.047, ic_p=0.30, dates=122, symbols=2423, horizon=5) == "no edge"


def test_a_significant_but_tiny_ic_is_no_edge():
    # The economic floor stays: a well-powered panel makes almost any IC significant.
    assert fe._verdict(mic=0.02, ic_p=0.0001, dates=1400, symbols=2000, horizon=5) == "no edge"


def test_negative_ic_counts_as_magnitude():
    assert fe._verdict(mic=-0.06, ic_p=0.001, dates=300, symbols=500, horizon=5) == "USABLE"


def test_missing_p_is_not_a_verdict():
    assert fe._verdict(mic=0.06, ic_p=float("nan"), dates=300, symbols=500, horizon=5) == "n/a"


def test_metrics_reports_a_small_p_for_a_real_signal_and_a_large_one_for_noise():
    real = fe._metrics(_panel(0.12), "score", 5, 10, 100)
    noise = fe._metrics(_panel(0.0, seed=1), "score", 5, 10, 100)
    assert len(real) == 6, "the calibrated IC p-value is the sixth field"
    assert real[5] < 0.01, real
    assert noise[5] > 0.05, noise
    assert fe._verdict(real[0], real[5], real[3], real[4], 5) == "USABLE"
    assert fe._verdict(noise[0], noise[5], noise[3], noise[4], 5) != "USABLE"
