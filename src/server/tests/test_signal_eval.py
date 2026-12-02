"""signal_eval: the shared maths every short-horizon study should use (AF-20261202-12)."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import signal_eval as se  # noqa: E402


def _panel(n_dates=120, n_syms=200, beta=0.05, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2025-01-01", periods=n_dates)
    rows = []
    for d in dates:
        sig = rng.normal(size=n_syms)
        ret = beta * sig + rng.normal(size=n_syms)
        rows += [(d, f"S{i}", sig[i], ret[i], f"SEC{i % 8}") for i in range(n_syms)]
    return pd.DataFrame(rows, columns=["date", "symbol", "sig", "ret", "sector"])


def test_daily_rank_ic_matches_spearman():
    p = _panel(n_dates=3)
    ic = se.daily_rank_ic(p, "sig", "ret")
    d0 = p[p.date == p.date.iloc[0]]
    from scipy.stats import spearmanr
    assert ic.iloc[0] == pytest.approx(spearmanr(d0.sig, d0.ret).statistic, abs=1e-12)


def test_newey_west_equals_naive_t_at_lag_zero_and_shrinks_for_overlap():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(0.1, 1, 2000))
    _, _, t0 = se.newey_west_t(x, lags=0)
    naive = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    assert t0 == pytest.approx(naive, rel=1e-3)
    # A 5-period moving sum (what overlapping 5-day returns look like) is autocorrelated:
    # the naive t overstates, the HAC t must come down by roughly sqrt(5).
    ma = pd.Series(np.convolve(rng.normal(0.02, 1, 5000), np.ones(5), "valid"))
    t_naive = ma.mean() / (ma.std(ddof=1) / np.sqrt(len(ma)))
    _, _, t_nw = se.newey_west_t(ma, lags=4)
    assert abs(t_nw) < abs(t_naive) / 1.8


def test_ic_summary_detects_planted_signal_and_reports_power():
    s = se.ic_summary(se.daily_rank_ic(_panel(beta=0.08), "sig", "ret"), horizon=1)
    assert s["mean_ic"] > 0.04 and s["t_nw"] > 3
    assert s["n_dates"] == 120 and s["eff_dates"] == 120
    null = se.ic_summary(se.daily_rank_ic(_panel(beta=0.0, seed=3), "sig", "ret"), horizon=1)
    assert abs(null["t_nw"]) < 3


def test_turnover_aware_cost_charges_only_names_that_change():
    dates = pd.bdate_range("2025-01-01", periods=4)
    rows = []
    for d in dates:  # the same top decile every date -> after the first period no trades
        rows += [(d, f"S{i}", float(i), 1.0 if i >= 90 else 0.0) for i in range(100)]
    p = pd.DataFrame(rows, columns=["date", "symbol", "sig", "ret"])
    b = se.turnover_book(p, "sig", "ret", step=1, q=0.1, side="top", cost_rt=0.30)
    assert b["turnover"].iloc[0] == pytest.approx(1.0)
    assert (b["turnover"].iloc[1:] == 0).all()
    assert b["net"].iloc[1:].tolist() == pytest.approx([1.0] * 3)
    assert b["net"].iloc[0] == pytest.approx(1.0 - 0.30)


def test_neutralize_removes_a_sector_tilt():
    p = _panel(beta=0.0)
    p["tilted"] = p["sig"] + p["sector"].str[-1].astype(int) * 2.0
    p["tilted_n"] = se.neutralize(p, "tilted", groups=["sector"])
    by_sec = p.groupby(["date", "sector"])["tilted_n"].mean().abs().max()
    assert by_sec < 1e-9
    # Demeaning within 25-name sectors also removes each sector's sampled mean of sig: sqrt(1 - 1/25) = 0.98.
    assert p["tilted_n"].corr(p["sig"]) > 0.97


def test_holm_and_bh_known_values():
    pv = [0.01, 0.04, 0.03, 0.005]
    assert se.holm(pv) == [True, False, False, True]
    assert se.benjamini_hochberg(pv, q=0.05) == [True, True, True, True]


def test_deflated_sharpe_reduces_to_psr_with_one_trial_and_falls_with_more():
    r = pd.Series(np.random.default_rng(5).normal(0.001, 0.01, 750))
    one = se.deflated_sharpe(r, n_trials=1, var_trial_sr=0.0)
    psr0 = se.probabilistic_sharpe(r, sr_benchmark=0.0)
    assert one == pytest.approx(psr0, abs=1e-12)
    many = se.deflated_sharpe(r, n_trials=50, var_trial_sr=0.0005)
    assert many < one


def test_placebo_shuffled_signal_has_no_ic():
    p = _panel(beta=0.08)
    plac = se.placebo_ic(p, "sig", "ret", seeds=3)
    assert abs(plac) < 0.02
