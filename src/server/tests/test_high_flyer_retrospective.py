"""
Tests for high_flyer_retrospective — pure-function coverage of flyer detection,
precursor flags, lift computation, and candidate scoring (no DB).
"""

import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import high_flyer_retrospective as hfr
from high_flyer_retrospective import (
    detect_flyers,
    entry_metrics,
    detect_divers,
    ohlcv_precursor_flags,
    ts_precursor_flags,
    compute_lifts,
    score_candidates,
    eligible_candidate_flags,
    summarize_candidate_edge,
    MIN_SUPPORT,
    MIN_DIRECTION_T,
    _SELL_CLASSES,
    _BUY_CLASSES,
)


def _frames(n_days=80, flyer_ret=0.06, flyer_volx=3.0):
    """Universe of 3 symbols: FLY jumps +6% on 3x volume on the last day,
    FLAT does nothing, CHEAP is a penny stock that also jumps."""
    dates = pd.date_range("2026-01-01", periods=n_days, freq="B").strftime("%Y-%m-%d")
    base = np.full(n_days, 100.0)
    fly = base.copy(); fly[-1] = 100.0 * (1 + flyer_ret)
    cheap = np.full(n_days, 5.0); cheap[-1] = 5.5
    close = pd.DataFrame({"FLY": fly, "FLAT": base, "CHEAP": cheap}, index=dates)
    vol = pd.DataFrame(
        {"FLY": np.full(n_days, 1000.0), "FLAT": np.full(n_days, 1000.0),
         "CHEAP": np.full(n_days, 1000.0)}, index=dates)
    vol.iloc[-1, vol.columns.get_loc("FLY")] = 1000.0 * flyer_volx
    vol.iloc[-1, vol.columns.get_loc("CHEAP")] = 5000.0
    return close, vol


class TestDetectFlyers:
    def test_detects_big_move_on_volume(self):
        close, vol = _frames()
        out = detect_flyers(close, vol, close.index[-1])
        assert list(out["symbol"]) == ["FLY"]
        assert out.iloc[0]["return_pct"] == 6.0

    def test_penny_stock_excluded(self):
        close, vol = _frames()
        out = detect_flyers(close, vol, close.index[-1])
        assert "CHEAP" not in set(out["symbol"])

    def test_price_floor_uses_the_close_known_before_the_open(self):
        """AF-20261030-09: crossing Rs 20 on the evaluated day is an outcome, not a filter."""
        close, vol = _frames()
        vol["CHEAP"] = vol["FLY"]
        close["CHEAP"] = [19.69] * (len(close) - 1) + [21.65]
        assert list(detect_flyers(close, vol, close.index[-1])["symbol"]) == ["FLY"]
        close["CHEAP"] = [20.5] * (len(close) - 1) + [18.9]
        assert list(detect_divers(close, vol, close.index[-1])["symbol"]) == ["CHEAP"]

    def test_big_move_without_volume_not_flyer_unless_new_high(self):
        close, vol = _frames(flyer_volx=1.0)
        # +6% IS a new 252d high here (flat history), so still a flyer via that path
        out = detect_flyers(close, vol, close.index[-1])
        assert out.iloc[0]["new_52w_high"] == 1

    def test_short_history_excluded(self):
        close, vol = _frames(n_days=30)
        out = detect_flyers(close, vol, close.index[-1])
        assert out.empty

    def test_missing_day_returns_empty(self):
        close, vol = _frames()
        assert detect_flyers(close, vol, "1999-01-01").empty


def _diver_frames(n_days=80, diver_ret=-0.06, vol_x=3.0):
    """Mirror of _frames() for down-moves: DIVE crashes -6% on 3x volume."""
    dates = pd.date_range("2026-01-01", periods=n_days, freq="B").strftime("%Y-%m-%d")
    base = np.full(n_days, 100.0)
    dive = base.copy(); dive[-1] = 100.0 * (1 + diver_ret)
    close = pd.DataFrame({"DIVE": dive, "FLAT": base}, index=dates)
    vol = pd.DataFrame({"DIVE": np.full(n_days, 1000.0), "FLAT": np.full(n_days, 1000.0)}, index=dates)
    vol.iloc[-1, vol.columns.get_loc("DIVE")] = 1000.0 * vol_x
    return close, vol


class TestDetectDivers:
    def test_detects_big_down_move_on_volume(self):
        close, vol = _diver_frames()
        out = detect_divers(close, vol, close.index[-1])
        assert list(out["symbol"]) == ["DIVE"]
        assert out.iloc[0]["return_pct"] == -6.0

    def test_up_move_is_not_a_diver(self):
        close, vol = _frames()   # FLY jumps +6% — must never show up as a diver
        out = detect_divers(close, vol, close.index[-1])
        assert out.empty

    def test_short_history_excluded(self):
        close, vol = _diver_frames(n_days=30)
        assert detect_divers(close, vol, close.index[-1]).empty

    def test_new_52w_low_without_volume_still_a_diver(self):
        close, vol = _diver_frames(vol_x=1.0)
        # -6% on flat history IS a new 252d low, so still a diver via that path
        out = detect_divers(close, vol, close.index[-1])
        assert out.iloc[0]["new_52w_high"] == 1   # column reused to mean "new low" for divers


def test_prior_calls_use_latest_frozen_batch_published_before_market_open(pg_db_conn):
    pg_db_conn.execute(
        "INSERT INTO unified_recommendations "
        "(symbol, computed_at, regime, unified_score, conviction_level, classification) "
        "VALUES ('AAA','2026-10-28','BULL',90,'S','Strong Buy')"
    )
    pg_db_conn.execute(
        "INSERT INTO unified_recommendations_history "
        "(symbol,computed_at,generated_at,classification) VALUES "
        "('AAA','2026-10-28','2026-10-27T17:00:00Z','Strong Buy'), "
        "('AAA','2026-10-29','2026-10-28T17:00:00Z','Sell'), "
        "('BBB','2026-10-29','2026-10-28T17:00:00Z','Buy'), "
        "('AAA','2026-10-29','2026-10-29T03:45:00Z','Strong Buy')"
    )
    pg_db_conn.commit()
    assert hfr._load_prior_classification(pg_db_conn, '2026-10-29') == {'AAA': 'Sell', 'BBB': 'Buy'}
    assert hfr._load_predicted_sets(pg_db_conn, '2026-10-29', '2026-10-28')['unified'] == {'BBB'}


def test_prediction_sources_exclude_post_open_and_unknown_observation_times(pg_db_conn):
    pg_db_conn.execute(
        "INSERT INTO early_hours_predictions (symbol,date,score,computed_at) VALUES "
        "('EARLY','2026-10-29',1,'2026-10-29T03:40:00Z'), "
        "('LATE','2026-10-29',1,'2026-10-29T03:46:00Z'), "
        "('UNKNOWN','2026-10-29',1,NULL)"
    )
    pg_db_conn.execute(
        "INSERT INTO high_flyer_candidates (symbol,date,score,computed_at) VALUES "
        "('BEFORE','2026-10-28',1,'2026-10-28T17:00:00Z'), "
        "('AFTER','2026-10-28',1,'2026-10-29T04:00:00Z')"
    )
    pg_db_conn.execute(
        "INSERT INTO unified_signals (symbol,signal_source,signal_type,signal_date,signal_generated_at,created_at) VALUES "
        "('ON_TIME','technical','Bullish','2026-10-28T00:00:00Z','2026-10-28T17:00:00Z','2026-10-28T17:00:00Z'), "
        "('BACKDATED','technical','Bullish','2026-10-28T00:00:00Z','2026-10-29T04:00:00Z','2026-10-29T04:00:00Z'), "
        "('BACKFILLED','technical','Bullish','2026-10-28T00:00:00Z','2026-10-28T17:00:00Z','2026-10-29T04:00:00Z')"
    )
    pg_db_conn.commit()
    sources = hfr._load_predicted_sets(pg_db_conn, '2026-10-29', '2026-10-28')
    assert sources['early_hours'] == {'EARLY'}
    assert sources['candidates'] == {'BEFORE'}
    assert sources['signals'] == {'ON_TIME'}


class TestWrongDirectionClassSets:
    """Guards against the exact string-matching typo class this repo has hit before
    (e.g. querying 'BUY' against a title-case 'Buy' column silently matches nothing)."""

    def test_sell_classes_match_unified_ranker_classify_output(self):
        # unified_ranker._classify emits title-case 'Sell'/'Strong Sell', never SCREAMING_CASE.
        assert _SELL_CLASSES == {"Sell", "Strong Sell"}

    def test_buy_classes_match_unified_ranker_classify_output(self):
        assert _BUY_CLASSES == {"Buy", "Strong Buy"}

    def test_hold_is_in_neither_class(self):
        assert "Hold" not in _SELL_CLASSES
        assert "Hold" not in _BUY_CLASSES


class TestOhlcvPrecursorFlags:
    def test_near_high_and_sma200(self):
        close, vol = _frames(n_days=260)
        flags = ohlcv_precursor_flags(close, vol, close.index[-2])
        assert bool(flags.loc["FLAT", "near_52w_high"])   # flat series sits at its high
        assert not bool(flags.loc["FLAT", "above_sma200"])  # equal, not above
        assert bool(flags.loc["FLAT", "tight_range_10d"])

    def test_vol_buildup(self):
        close, vol = _frames(n_days=260)
        vol.iloc[-7:-1, vol.columns.get_loc("FLY")] = 2000.0  # 5d avg 2x the 20d avg
        flags = ohlcv_precursor_flags(close, vol, close.index[-2])
        assert bool(flags.loc["FLY", "vol_buildup_5v20"])


class TestTsPrecursorFlags:
    def test_thresholds(self):
        ts = pd.DataFrame({
            "symbol": ["A", "B"],
            "rs_rank_63d": [0.9, 0.2],
            "rs_rank_21d": [0.5, None],
            "adx": [30, 10],
            "delivery_pct": [70, 20],
            "calibrated_win_probability": [0.6, 0.4],
            "screener_bull_count": [5, 0],
            "eps_beat_last_q": [1, 0],
            "insider_buy_flag": [None, None],
        })
        flags = ts_precursor_flags(ts)
        assert bool(flags.loc["A", "rs_rank_63d_top"])
        assert bool(flags.loc["A", "adx_trending"])
        assert bool(flags.loc["A", "calib_winprob_55"])
        assert not bool(flags.loc["B", "rs_rank_63d_top"])
        assert not bool(flags.loc["B", "insider_buying"])  # NaN → False

    def test_empty(self):
        assert ts_precursor_flags(pd.DataFrame()).empty


class TestComputeLifts:
    def test_lift_math(self):
        # 100 flyers of 1000 universe; precursor present in 50% of flyers, 10% of universe → lift 5
        rows = [{"flyer_n": 100, "diver_n": 100, "universe_n": 1000,
                 "precursor_counts": {"p": {"universe": 100, "flyers": 50, "divers": 10}}}]
        lifts = compute_lifts(rows)
        assert lifts["p"]["lift"] > 4.0
        assert lifts["p"]["support"] == 60
        assert lifts["p"]["direction_t"] == 0.0  # one date cannot establish repeatability
        assert lifts["p"]["flyer_lift"] == 5.0

    def test_aggregates_across_days(self):
        rows = [{"flyer_n": 10, "diver_n": 10, "universe_n": 100,
                 "precursor_counts": {"p": {"universe": 10, "flyers": 5, "divers": 1}}}] * 4
        assert compute_lifts(rows)["p"]["support"] == 24

    def test_movement_only_feature_is_not_directional(self):
        rows = [{"flyer_n": 100, "diver_n": 100, "universe_n": 1000,
                 "precursor_counts": {"p": {"universe": 100, "flyers": 40, "divers": 40}}}]
        lift = compute_lifts(rows)["p"]
        assert lift["movement_lift"] == 4.0
        assert lift["lift"] == 1.0
        assert lift["direction_t"] == 0.0

    def test_empty_or_zero(self):
        assert compute_lifts([]) == {}
        assert compute_lifts([{"flyer_n": 0, "universe_n": 0, "precursor_counts": {}}]) == {}


class TestScoreCandidates:
    def _lifts(self, lift=2.0, support=MIN_SUPPORT):
        return {"a": {"lift": lift, "support": support, "direction_t": MIN_DIRECTION_T},
                "b": {"lift": 3.0, "support": support, "direction_t": MIN_DIRECTION_T}}

    def test_scores_sum_of_log_lifts(self):
        flags = pd.DataFrame({"a": [True, False], "b": [True, True]}, index=["X", "Y"])
        out = score_candidates(flags, self._lifts())
        x = out[out["symbol"] == "X"].iloc[0]
        assert abs(x["score"] - (math.log(2.0) + math.log(3.0))) < 1e-3
        assert out.iloc[0]["symbol"] == "X"  # highest score first
        assert x["precursors"] == "a,b"

    def test_low_support_precursor_ignored(self):
        flags = pd.DataFrame({"a": [True]}, index=["X"])
        out = score_candidates(flags, self._lifts(support=MIN_SUPPORT - 1))
        assert out.empty or "a" not in out.iloc[0]["precursors"].split(",")

    def test_low_lift_precursor_ignored(self):
        flags = pd.DataFrame({"a": [True]}, index=["X"])
        out = score_candidates(flags, {"a": {"lift": 1.05, "support": 100,
                                               "direction_t": MIN_DIRECTION_T}})
        assert out.empty

    def test_movement_only_lift_cannot_make_a_bullish_candidate(self):
        flags = pd.DataFrame({"a": [True]}, index=["X"])
        out = score_candidates(flags, {"a": {"lift": 2.0, "support": 100,
                                               "direction_t": 0.0,
                                               "movement_lift": 3.0}})
        assert out.empty

    def test_no_flags_no_candidates(self):
        assert score_candidates(pd.DataFrame(), self._lifts()).empty

    def test_freshness_gate_drops_chronically_active(self):
        flags = pd.DataFrame({"a": [True, True], "b": [True, False]}, index=["FRESH", "STALE"])
        # STALE had 'a' active 5 sessions ago too; FRESH newly activated 'b'
        prev = pd.DataFrame({"a": [True, True], "b": [False, False]}, index=["FRESH", "STALE"])
        out = score_candidates(flags, self._lifts(), prev_flags=prev)
        assert list(out["symbol"]) == ["FRESH"]

    def test_freshness_gate_handles_new_symbol(self):
        flags = pd.DataFrame({"a": [True]}, index=["NEWLIST"])
        prev = pd.DataFrame({"a": []}, index=pd.Index([], dtype=object))
        out = score_candidates(flags, self._lifts(), prev_flags=prev)
        # absent from prev == not previously active == fresh
        assert list(out["symbol"]) == ["NEWLIST"]

    def test_no_prev_flags_keeps_old_behaviour(self):
        flags = pd.DataFrame({"a": [True]}, index=["X"])
        assert not score_candidates(flags, self._lifts()).empty


class TestEligibleCandidateFlags:
    def test_requires_active_equity_and_tradeable_adt(self):
        dates = pd.date_range("2026-01-01", periods=21, freq="B").strftime("%Y-%m-%d")
        close = pd.DataFrame({"LIQ": [100.0] * 21, "ILLIQ": [100.0] * 21,
                              "ETF": [100.0] * 21}, index=dates)
        volume = pd.DataFrame({"LIQ": [2_000_000] * 21, "ILLIQ": [10_000] * 21,
                               "ETF": [2_000_000] * 21}, index=dates)
        flags = pd.DataFrame({"p": [True, True, True]}, index=["LIQ", "ILLIQ", "ETF"])
        out = eligible_candidate_flags(flags, close, volume, dates[-1], {"LIQ", "ILLIQ"})
        assert list(out.index) == ["LIQ"]

    def test_requires_full_twenty_observation_window(self):
        dates = pd.date_range("2026-01-01", periods=21, freq="B").strftime("%Y-%m-%d")
        close = pd.DataFrame({"PATCHY": [None] + [100.0] * 20}, index=dates)
        volume = pd.DataFrame({"PATCHY": [None] + [2_000_000] * 20}, index=dates)
        flags = pd.DataFrame({"p": [True]}, index=["PATCHY"])
        assert eligible_candidate_flags(flags, close, volume, dates[-1], {"PATCHY"}).empty

    def test_signal_day_volume_spike_cannot_manufacture_liquidity(self):
        dates = pd.date_range("2026-01-01", periods=21, freq="B").strftime("%Y-%m-%d")
        close = pd.DataFrame({"SPIKE": [100.0] * 21}, index=dates)
        volume = pd.DataFrame({"SPIKE": [10_000] * 20 + [20_000_000]}, index=dates)
        flags = pd.DataFrame({"p": [True]}, index=["SPIKE"])
        assert eligible_candidate_flags(flags, close, volume, dates[-1], {"SPIKE"}).empty


class TestCandidateEdgeSummary:
    def test_daily_clusters_and_costs_block_an_uncapturable_list(self):
        rows = pd.DataFrame([
            {"signal_date": f"2026-01-{d:02d}", "symbol": s,
             "return_pct": 0.2, "excess_pct": 0.1}
            for d in range(1, 21) for s in ("A", "B")
        ])
        result = summarize_candidate_edge(rows)
        assert result["n_dates"] == 20
        assert result["n_candidates"] == 40
        assert result["net_excess_pct"] == pytest.approx(-0.2)
        assert result["is_edge"] is False

    def test_requires_minimum_dates_and_positive_cost_aware_t_stat(self):
        rows = pd.DataFrame([
            {"signal_date": f"2026-{1 + d // 28:02d}-{1 + d % 28:02d}", "symbol": "A",
             "return_pct": 1.0 + (d % 2) * 0.1, "excess_pct": 0.8 + (d % 2) * 0.1}
            for d in range(40)
        ])
        result = summarize_candidate_edge(rows)
        assert result["n_dates"] == 40
        assert result["net_excess_pct"] > 0
        assert result["net_excess_t"] >= 2.0
        assert result["is_edge"] is True

    def test_edge_query_filters_to_the_current_candidate_method(self, monkeypatch):
        seen = {}

        def fake_read(sql, params):
            seen["sql"], seen["params"] = sql, params
            return pd.DataFrame(columns=["computed_at", "next_date"])

        monkeypatch.setattr(hfr, "read_df", fake_read)
        hfr._candidate_edge_rows("2026-10-16")
        assert "c.method_version = ?" in seen["sql"]
        assert seen["params"][-1] == hfr.CANDIDATE_METHOD_VERSION

    def test_a_list_written_after_the_open_it_is_graded_at_is_not_graded(self, monkeypatch):
        # 09:15 IST on 14 Dec is 03:45 UTC.
        monkeypatch.setattr(hfr, "read_df", lambda *_: pd.DataFrame({
            "symbol": ["NIGHT", "LATE", "BACKFILLED"],
            "computed_at": ["2026-12-11 16:10:24.88+00", "2026-12-14 03:45:00+00", "2026-12-21 18:02:23.397+00"],
            "next_date": [pd.Timestamp("2026-12-14").date()] * 3,
        }))
        assert list(hfr._candidate_edge_rows("2026-12-21")["symbol"]) == ["NIGHT"]


# ─────────────────────────────────────────────────────────────────────────────
# AF-20261007-06: the report's return_pct is close-to-close, which for a mover
# detected on day D includes the overnight gap nobody could have bought. These
# cover the capturable split that is now stored beside it.
# ─────────────────────────────────────────────────────────────────────────────
class TestEntryMetrics:
    @staticmethod
    def _frames_with_open(gap_pct=2.0, o2c_pct=3.0, px=100.0, vol=1000.0, n_days=30):
        dates = pd.date_range("2026-01-01", periods=n_days, freq="B").strftime("%Y-%m-%d")
        close = pd.DataFrame({"A": np.full(n_days, px)}, index=dates)
        open_px = pd.DataFrame({"A": np.full(n_days, px)}, index=dates)
        # Last day: open gaps up `gap_pct` from the prior close, then runs `o2c_pct` more.
        last_open = px * (1 + gap_pct / 100.0)
        open_px.iloc[-1, 0] = last_open
        close.iloc[-1, 0] = last_open * (1 + o2c_pct / 100.0)
        volume = pd.DataFrame({"A": np.full(n_days, vol)}, index=dates)
        return close, volume, open_px, dates[-1]

    def test_splits_the_move_into_the_gap_and_the_capturable_part(self):
        close, volume, open_px, day = self._frames_with_open(gap_pct=2.0, o2c_pct=3.0)
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        # close-to-close is 1.02*1.03 - 1 = 5.06%, of which only 3.0 was buyable at the open.
        assert m.loc["A", "open_to_close_pct"] == pytest.approx(3.0, abs=0.01)

    def test_a_pure_gap_leaves_nothing_to_capture(self):
        close, volume, open_px, day = self._frames_with_open(gap_pct=5.0, o2c_pct=0.0)
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        assert m.loc["A", "open_to_close_pct"] == pytest.approx(0.0, abs=0.01)

    def test_a_gap_that_fades_is_negative_from_the_open(self):
        close, volume, open_px, day = self._frames_with_open(gap_pct=6.0, o2c_pct=-2.0)
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        assert m.loc["A", "open_to_close_pct"] < 0

    def test_adt_excludes_the_move_day_itself(self):
        # No look-ahead: ADT is the trailing window BEFORE `day`, so a volume spike on
        # `day` must not inflate it. 20 sessions at 100 x 1000 = 100,000.
        close, volume, open_px, day = self._frames_with_open(px=100.0, vol=1000.0)
        volume.iloc[-1, 0] = 1_000_000.0
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        assert m.loc["A", "adt_20d"] == pytest.approx(100_000.0, rel=0.01)

    def test_missing_open_is_null_not_zero(self):
        close, volume, open_px, day = self._frames_with_open()
        open_px.iloc[-1, 0] = np.nan
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        assert pd.isna(m.loc["A", "open_to_close_pct"])

    def test_zero_open_does_not_divide(self):
        close, volume, open_px, day = self._frames_with_open()
        open_px.iloc[-1, 0] = 0.0
        m = entry_metrics(close, volume, open_px, day).set_index("symbol")
        v = m.loc["A", "open_to_close_pct"]
        assert pd.isna(v) or math.isfinite(v)

    def test_missing_day_returns_empty(self):
        close, volume, open_px, _ = self._frames_with_open()
        assert entry_metrics(close, volume, open_px, "2099-01-01").empty


class TestSessionsToGrade:
    """AF-20261221-21: a session whose nightly run was lost was never graded."""
    idx = pd.Index(["2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"])

    def test_nightly_run_also_grades_sessions_missed_since_the_last_stored_one(self):
        assert list(hfr.sessions_to_grade(self.idx, "2026-12-21", 0, "2026-12-17")) == ["2026-12-18", "2026-12-21"]

    def test_nothing_missed_or_nothing_stored_grades_only_the_newest(self):
        assert list(hfr.sessions_to_grade(self.idx, "2026-12-21", 0, "2026-12-18")) == ["2026-12-21"]
        assert list(hfr.sessions_to_grade(self.idx, "2026-12-21", 0, None)) == ["2026-12-21"]

    def test_an_explicit_backfill_still_wins_and_a_long_gap_is_capped(self):
        assert list(hfr.sessions_to_grade(self.idx, "2026-12-21", 2, "2026-12-18")) == ["2026-12-17", "2026-12-18", "2026-12-21"]
        long = pd.Index([f"2026-01-{d:02d}" for d in range(1, 32)])
        assert len(hfr.sessions_to_grade(long, "2026-01-31", 0, "2026-01-01")) == hfr.MAX_CATCH_UP + 1
