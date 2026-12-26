"""
Tests for PerformanceTracker.compute_metrics -- the max-drawdown overflow found live
2026-08-29 (ml-weekly-retrain's performance_tracker(15) step: "RuntimeWarning: overflow
encountered in accumulate" from numpy's cumprod). No DB needed: compute_metrics is a pure
function over pandas Series.
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from performance_tracker import PerformanceTracker


def _series(returns, outcomes=None):
    r = pd.Series(returns, dtype=float)
    if outcomes is None:
        outcomes = ['WIN' if x > 0 else 'LOSS' for x in returns]
    return r, pd.Series(outcomes)


class TestMaxDrawdownOverflow:
    # Realistic reproduction of the live incident: NOT one absurd outlier (a single ×1280
    # multiplier is nowhere near float64's ~1.8e308 ceiling on its own) but many thousands of
    # signals -- 84,529 in the run that actually triggered this -- each compounded sequentially
    # as if they were one continuous equity curve. Even a modest, entirely non-pathological
    # +2%-average return overflows once compounded across that many rows: (1.02)^20000 alone
    # is already far past float64's range. That is the deeper bug clip() alone can't fully
    # cover for a large enough group -- the isfinite() guard is what actually makes this safe.
    N_LARGE = 84_529  # matches the actual row count from the incident (performance_tracker(5))

    def test_large_row_count_does_not_overflow_to_inf_or_nan(self):
        rng = np.random.default_rng(42)
        returns = rng.normal(loc=2.0, scale=3.0, size=self.N_LARGE)  # modest +2% average
        r, o = _series(returns)
        metrics = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        assert metrics
        assert metrics['max_drawdown_pct'] is None or np.isfinite(metrics['max_drawdown_pct'])

    def test_negative_control_unclipped_cumprod_over_the_same_shape_does_overflow(self):
        # Pins the actual failure mode this fix addresses, independent of compute_metrics: the
        # SAME shape of input, run through the old unguarded computation, DOES overflow. If this
        # assertion ever stops holding, the scenario above has stopped being a real regression
        # test for anything.
        rng = np.random.default_rng(42)
        returns = pd.Series(rng.normal(loc=2.0, scale=3.0, size=self.N_LARGE))
        cum_ret = (1 + returns / 100).cumprod()
        assert np.isinf(cum_ret.iloc[-1])

    def test_ordinary_returns_give_a_sane_finite_drawdown(self):
        returns = [2.0, -1.0, 3.0, -4.0, 1.0, -2.0, 5.0, -3.0]
        r, o = _series(returns)
        metrics = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        assert metrics['max_drawdown_pct'] is not None
        assert -100.0 <= metrics['max_drawdown_pct'] <= 0.0

    def test_dates_reorder_the_drawdown_path_deterministically(self):
        # Same signals, same dates, two different ROW orders -- must give the identical
        # max_drawdown once `dates` orders them chronologically (the whole point of threading
        # dates through: the result should not depend on arbitrary DataFrame row order).
        returns = [3.0, -5.0, 2.0, -1.0, 4.0]
        dates = pd.Series(pd.to_datetime(
            ['2026-01-05', '2026-01-01', '2026-01-04', '2026-01-02', '2026-01-03']))
        r, o = _series(returns)

        forward = PerformanceTracker.compute_metrics(r, o, horizon_days=5, dates=dates)

        shuffled_idx = [4, 0, 3, 1, 2]
        r2 = r.iloc[shuffled_idx].reset_index(drop=True)
        o2 = o.iloc[shuffled_idx].reset_index(drop=True)
        d2 = dates.iloc[shuffled_idx].reset_index(drop=True)
        shuffled = PerformanceTracker.compute_metrics(r2, o2, horizon_days=5, dates=d2)

        assert forward['max_drawdown_pct'] == pytest.approx(shuffled['max_drawdown_pct'])

    def test_no_dates_falls_back_to_index_order_without_crashing(self):
        returns = [1.0, -2.0, 3.0]
        r, o = _series(returns)
        metrics = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        assert metrics['max_drawdown_pct'] is not None


class TestProfitFactorZeroLosses:
    """2026-08-29: a small, all-winning segment (e.g. a 7-signal 100%-win-rate bucket) divided
    by an epsilon (1e-9) stand-in for "zero losses," producing values like 58,981,090,726.84 --
    seen live in this session's own performance_tracker.py re-run. There is no real upper bound
    on profit factor when nothing lost money; report None (NULL), not a fabricated ratio."""

    def test_all_wins_reports_none_not_a_fabricated_ratio(self):
        returns = [5.0, 3.0, 7.0, 2.0, 4.0, 6.0, 1.0]  # all positive, mirrors the live case
        r, o = _series(returns)
        metrics = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        assert metrics['profit_factor'] is None

    def test_mixed_wins_and_losses_gives_a_real_ratio(self):
        returns = [5.0, -2.0, 3.0, -1.0]
        r, o = _series(returns)
        metrics = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        # compute_metrics rounds to 4dp before returning; compare against the same rounding.
        assert metrics['profit_factor'] == pytest.approx(round(8.0 / 3.0, 4))


class TestPopulationAndSingleGrader:
    """AF-20261001-36: (a) load_outcomes kept outcome IN (WIN, LOSS, NEUTRAL), dropping every
    STOP_LOSS -- the worst losers -- from the win rate; compute_metrics did not count them as
    losses either. (b) resolve_recommendations was a second recommendation_log grader: it
    stamped the SHORTEST-horizon technical label (h1) onto 15-session recommendations and marked
    them RESOLVED -- live 1,081 scoring_engine h15 rows carry exactly the h1 exit/return."""

    def test_stop_loss_counts_as_a_loss(self):
        r, o = _series([4.0, -3.0, -1.0], ['WIN', 'STOP_LOSS', 'LOSS'])
        m = PerformanceTracker.compute_metrics(r, o, horizon_days=5)
        assert m['loss_count'] == 2
        assert m['false_positive_rate'] == pytest.approx(round(2 / 3, 4))

    def test_load_outcomes_keeps_stop_losses_and_needs_a_real_exit(self):
        import inspect
        src = inspect.getsource(PerformanceTracker.load_outcomes)
        assert "'STOP_LOSS'" in src
        assert "label_definition = 'path_barrier'" in src
        assert "exit_price IS NOT NULL" in src

    def test_no_second_recommendation_log_grader(self):
        assert not hasattr(PerformanceTracker, 'resolve_recommendations')


class TestAlphaUsesTheHoldingWindow:
    SESSIONS = pd.bdate_range("2026-11-02", periods=12)

    def _nifty(self, opens, closes):
        return pd.DataFrame({"open": opens, "close": closes}, index=self.SESSIONS, dtype=float)

    def _signal(self, check, ret=0.0):
        return pd.DataFrame({"signal_date": [str(self.SESSIONS[1].date())], "horizon_days": [1],
                             "check_date": [str(self.SESSIONS[check].date())], "return_pct": [ret]})

    def _alpha(self, sig, nifty):
        return PerformanceTracker.alpha_vs_nifty(None, sig, nifty)

    def test_moves_before_entry_and_after_exit_are_not_benchmark_return(self):
        # Entry is the open of session 2 and exit its close. The index jumps on the signal day and
        # again after the exit; it is flat while the trade is held.
        close = [100, 110, 110, 121] + [121] * 8
        nifty = self._nifty([100, 100, 110, 110] + [121] * 8, close)
        assert self._alpha(self._signal(check=2, ret=1.5), nifty) == 1.5

    def test_a_stopped_trade_is_compared_with_the_index_until_its_own_exit(self):
        nifty = self._nifty([100] * 12, [100, 100, 100, 102] + [150] * 8)
        assert self._alpha(self._signal(check=3, ret=-4.0), nifty) == -6.0

    def test_an_exit_past_the_last_index_session_is_not_compared(self):
        nifty = self._nifty([100] * 12, [100] * 12).iloc[:4]
        assert self._alpha(self._signal(check=8), nifty) is None


def test_sharpe_is_net_of_the_risk_free_rate(monkeypatch):
    """AF-20261227-06: this Sharpe was the raw mean, unlike quant_scores and the backtester, so a
    strategy earning exactly the risk-free rate looked skilled."""
    import performance_tracker
    monkeypatch.setattr(performance_tracker, "get_risk_free_annual", lambda: 0.06, raising=False)
    hold = 6.0 * 15 / 252                       # the risk-free return over one 15-session hold, in %
    r, o = _series([hold - 1, hold + 1] * 10)
    assert PerformanceTracker.compute_metrics(r, o, horizon_days=15)["sharpe_ratio"] == pytest.approx(0, abs=1e-3)
