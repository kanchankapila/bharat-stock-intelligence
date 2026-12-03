"""forward_test_hac: a read-only Newey-West companion to the frozen forward test (AF-20261202-16).

The frozen arbiter (`forward_test_report`, protocol hash in app_settings) judges on dates / horizon independent
windows and must not change in place. This companion only reports what a HAC t on ALL dates says beside that
verdict; it never decides one."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import forward_test_report as ftr
import forward_test_hac as hac


def _panel(n_dates=40, n_syms=60, edge=0.0, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for d in pd.bdate_range("2026-03-02", periods=n_dates):
        score = rng.normal(size=n_syms)
        fwd = edge * score / 100 + rng.normal(0, 0.02, n_syms)
        rows += [(d, f"S{i}", score[i], fwd[i]) for i in range(n_syms)]
    return pd.DataFrame(rows, columns=["date", "symbol", "score", "fwd"])


def test_series_out_changes_nothing_about_the_frozen_result():
    p = _panel()
    plain = ftr.selective_accuracy(p, 5, cost=0.005)
    captured = []
    with_series = ftr.selective_accuracy(p, 5, cost=0.005, series_out=captured)
    # NaN-aware: the 100% tier has zero variance, so its t is NaN by design and NaN != NaN in a dict compare.
    assert json.dumps(plain, sort_keys=True, default=str) == json.dumps(with_series, sort_keys=True, default=str), (
        "the frozen arbiter's output must be identical with and without the capture")
    assert [c[0] for c in captured] == [r["tier"] for r in plain]
    assert all(len(c[1]) == len(c[2]) == 40 for c in captured)


def test_captured_series_is_what_the_arbiter_averaged():
    p = _panel(edge=3.0)
    captured = []
    res = ftr.selective_accuracy(p, 5, cost=0.005, series_out=captured)
    for (label, dates, per_date), r in zip(captured, res):
        assert np.mean([x[0] for x in per_date]) * 100 == np.float64(r["mean_excess_pct"]) or \
            abs(np.mean([x[0] for x in per_date]) * 100 - r["mean_excess_pct"]) < 1e-9


def test_hac_rows_sit_beside_the_frozen_verdict_and_never_replace_it():
    p = _panel(n_dates=60, edge=0.0)
    captured = []
    res = ftr.selective_accuracy(p, 5, cost=0.005, series_out=captured)
    rows = hac.hac_rows(captured, res, horizon=5)
    assert [r["tier"] for r in rows] == [r["tier"] for r in res]
    for r, frozen in zip(rows, res):
        assert r["frozen_verdict"] == frozen["verdict"]
        assert r["dates"] == 60 and "t_nw" in r and "eff_frozen" in r
    # 60 daily dates at h=5 is 12 independent windows: the frozen gate says LOW-DATA, the HAC t is still reported.
    assert {r["frozen_verdict"] for r in rows} == {"LOW-DATA"}


def test_hac_t_is_not_larger_than_the_naive_t_for_overlapping_windows():
    # An overlapping 5-day excess series is an MA(4): the naive t overstates, so the HAC t must be smaller.
    rng = np.random.default_rng(7)
    x = pd.Series(np.convolve(rng.normal(0.001, 0.01, 400), np.ones(5), "valid"))
    naive = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    from signal_eval import newey_west_t, nw_lags
    _, _, t = newey_west_t(x, nw_lags(len(x), 5))
    assert abs(t) < abs(naive)
