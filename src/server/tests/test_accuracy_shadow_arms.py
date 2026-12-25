"""Shadow arms rebuilt from unified_recommendations_history (spec 2026-10-08 section 2.C.1)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import accuracy_shadow_arms as A
from unified_ranker import REGIME_WEIGHTS, _normalize_to_100


def _panel(n_dates=60, n=200, seed=1):
    rng = np.random.default_rng(seed)
    frames = []
    for d in pd.bdate_range("2026-01-05", periods=n_dates):
        sig = rng.normal(size=n)
        frames.append(pd.DataFrame({
            "session": d, "symbol": [f"S{i}" for i in range(n)], "regime": "SIDEWAYS",
            "confluence_score": sig + 0.5 * rng.normal(size=n),
            "ml_score": rng.normal(size=n), "technical_score": rng.normal(size=n), "breakout_score": rng.normal(size=n),
            "fwd": 0.02 * sig + 0.02 * rng.normal(size=n),
        }))
    p = pd.concat(frames, ignore_index=True)
    p["unified_score"] = p["confluence_score"] + rng.normal(size=len(p))
    p["classification"] = np.where(p["unified_score"] > 1, "Buy", "Hold")
    return p


def _mean_ic(p, s):
    return float(A.session_ic(p, s, p["fwd"]).mean())


def test_reblend_is_the_percentile_normalised_regime_blend_over_present_engines():
    p = pd.DataFrame({
        "session": pd.Timestamp("2026-01-05"), "symbol": list("ABCD"), "regime": "bear",
        "ml_score": [10.0, 20.0, 30.0, 40.0], "confluence_score": [5.0, np.nan, 1.0, 9.0],
        "technical_score": [3.0, 3.0, 2.0, 1.0], "breakout_score": [1.0, 2.0, 3.0, 4.0],
        "unified_score": [1.0, 2.0, 3.0, 4.0], "classification": "Hold",
    })
    w = REGIME_WEIGHTS["BEAR"]
    norm = {e: _normalize_to_100({s: v for s, v in zip(p.symbol, p[f"{e}_score"]) if v == v}) for e in A.ENGINES}
    for sym, got in zip(p.symbol, A.reblend(p)):
        present = [e for e in A.ENGINES if sym in norm[e] and w[e] > 0]
        exp = sum(w[e] * norm[e][sym] for e in present) / sum(w[e] for e in present)
        assert abs(got - exp) < 1e-9, sym


def test_dropping_a_noise_engine_cannot_lower_ic_when_only_confluence_carries_signal():
    p = _panel()
    ic_all, ic_no_ml = _mean_ic(p, A.reblend(p)), _mean_ic(p, A.reblend_no_ml(p))
    assert ic_no_ml >= ic_all > 0.1


def test_random_control_carries_no_ic_and_keeps_the_published_distribution():
    p = _panel()
    r = A.random_control(p, seed=7)
    assert abs(_mean_ic(p, r)) < 0.05
    assert (A.random_control(p, seed=7) == r).all()                       # seeded, reproducible
    for _, g in p.assign(r=r).groupby("session"):
        assert np.allclose(np.sort(g["r"].values), np.sort(g["unified_score"].values))


def test_vol_veto_haircuts_only_the_top_vol_quintile_of_each_session():
    p = _panel(n_dates=2, n=10)
    vol = pd.Series(np.tile(np.arange(10, dtype=float), 2), index=p.index)
    base, vv = A.reblend(p), A.reblend_vol_veto(p, vol)
    top = vol >= 8                                                          # top 20% of 10 names
    assert np.allclose(vv[top], base[top] * 0.7) and np.allclose(vv[~top], base[~top])


def test_published_is_the_stored_score():
    p = _panel(n_dates=2, n=10)
    assert A.published(p).equals(p["unified_score"])


def test_arm_scores_returns_every_arm():
    p = _panel(n_dates=3, n=20)
    out = A.arm_scores(p, vol=pd.Series(1.0, index=p.index), seed=3)
    assert set(out.columns) == set(A.ARMS) and len(out) == len(p)


# ── reblend_no_sector_slot: the confluence "sector" slot is the stock's own momentum (AF-20261008-24) ──

def _slot_session(n=40, seed=3):
    """One session whose confluence_score is the ranker's own build: percentile of trend+vol+sector+fund."""
    rng = np.random.default_rng(seed)
    p = pd.DataFrame({
        "session": pd.Timestamp("2026-10-30"), "symbol": [f"S{i}" for i in range(n)], "regime": "SIDEWAYS",
        "cs_trend": rng.uniform(0, 15, n), "cs_vol": rng.choice([0.0, 2.0, 5.0, 7.0, 10.0], n),
        "cs_sector": rng.uniform(0, 8, n), "cs_fund": rng.uniform(0, 12, n),
        "ml_score": rng.normal(size=n), "technical_score": rng.normal(size=n), "breakout_score": rng.normal(size=n),
        "unified_score": rng.normal(size=n), "classification": "Hold",
    })
    p["confluence_score"] = pd.Series(_normalize_to_100(dict(enumerate(p[["cs_trend", "cs_vol", "cs_sector", "cs_fund"]].sum(axis=1))))).values
    return p


def test_no_sector_slot_arm_is_the_reblend_with_exactly_the_slot_removed_from_confluence():
    p = _slot_session()
    ref = p.assign(confluence_score=pd.Series(_normalize_to_100(dict(enumerate(p.cs_trend + p.cs_vol + p.cs_fund)))).values)
    assert np.allclose(A.reblend_no_sector_slot(p), A.reblend(ref))


def test_no_sector_slot_arm_ranks_differently_when_own_momentum_is_the_only_difference():
    p = _slot_session(n=6)
    for c in ("cs_trend", "cs_vol", "cs_fund", "ml_score", "technical_score", "breakout_score"):
        p[c] = 1.0
    p["cs_sector"] = [8.0, 6.0, 4.0, 2.0, 1.0, 0.0]
    p["confluence_score"] = pd.Series(_normalize_to_100(dict(enumerate(p.cs_trend + p.cs_vol + p.cs_sector + p.cs_fund)))).values
    base, arm = A.reblend(p), A.reblend_no_sector_slot(p)
    assert base.is_unique and arm.nunique() == 1                      # momentum was the whole spread; with the slot gone, a tie


def test_no_sector_slot_arm_is_blank_where_the_rebuild_does_not_reproduce_the_stored_confluence_score():
    p = _slot_session()
    p["confluence_score"] = p["confluence_score"].to_numpy()[::-1]    # the stored score is not this rebuild's: no proxy
    assert A.reblend_no_sector_slot(p).isna().all()


def test_no_sector_slot_arm_is_blank_for_a_session_whose_slot_columns_are_all_nan_and_leaves_others_computed():
    a, b = _slot_session(seed=3), _slot_session(seed=4)
    b["session"] = pd.Timestamp("2026-10-29")
    b[["cs_trend", "cs_vol", "cs_sector", "cs_fund"]] = np.nan       # sum(axis=1) skips NaN: confluence would be zeroed, not absent
    p = pd.concat([a, b], ignore_index=True)
    out = A.reblend_no_sector_slot(p)
    assert out[p.session == b.session.iloc[0]].isna().all() and out[p.session == a.session.iloc[0]].notna().all()


def test_no_sector_slot_arm_keeps_confluence_absent_where_the_ranker_had_none():
    p = _slot_session()
    p.loc[0, "confluence_score"] = np.nan
    out = A.reblend_no_sector_slot(p)
    others = A.reblend(p.assign(confluence_score=np.nan))                # row 0 is blended over the other engines only
    assert out.notna().all() and abs(out[0] - others[0]) < 1e-9


def test_new_arm_leaves_every_existing_arm_unchanged_and_is_blank_without_the_confluence_columns():
    p = _panel(n_dates=3, n=20)
    vol = pd.Series(np.linspace(0, 1, len(p)), index=p.index)
    out = A.arm_scores(p, vol=vol, seed=3)
    assert out["reblend_no_sector_slot"].isna().all()
    withcols = p.assign(**{c: 1.0 for c in A.SLOT_COLS})
    out2 = A.arm_scores(withcols, vol=vol, seed=3)
    pd.testing.assert_frame_equal(out.drop(columns="reblend_no_sector_slot"), out2.drop(columns="reblend_no_sector_slot"))


# ── reblend_learned (AF-20261119: learn the blend from realised outcomes, no look-ahead) ──────────────

def test_learned_weights_use_only_windows_closed_before_the_session():
    p = _panel(n_dates=40)
    sessions = pd.DatetimeIndex(sorted(p["session"].unique()))
    ic = A.engine_session_ic(p, p["fwd"])
    regimes = pd.Series("SIDEWAYS", index=ic.index)
    i = 30
    w = A.learned_weights(ic, regimes, sessions, sessions[i], "SIDEWAYS")
    # Poison every window that had NOT closed by session i: the weights must not move.
    poisoned = ic.copy()
    late = sessions[i - A.LEARN_HORIZON:]
    poisoned.loc[poisoned.index.isin(late), :] = 0.0
    poisoned.loc[poisoned.index.isin(late), "breakout"] = 1.0
    assert A.learned_weights(poisoned, regimes, sessions, sessions[i], "SIDEWAYS") == w
    # The earliest sessions have nothing closed yet: the live weights are returned unchanged.
    assert A.learned_weights(ic, regimes, sessions, sessions[3], "SIDEWAYS") == REGIME_WEIGHTS["SIDEWAYS"]


def test_learned_weights_move_towards_the_engine_that_predicted_and_are_shrunk():
    p = _panel(n_dates=60)
    sessions = pd.DatetimeIndex(sorted(p["session"].unique()))
    ic = A.engine_session_ic(p, p["fwd"])
    w = A.learned_weights(ic, pd.Series("SIDEWAYS", index=ic.index), sessions, sessions[-1], "SIDEWAYS")
    live = REGIME_WEIGHTS["SIDEWAYS"]
    assert abs(sum(w.values()) - 1) < 1e-9
    assert w["confluence"] > live["confluence"]          # confluence carries the signal in _panel
    assert w["confluence"] < 1.0                         # shrunk: ~11 independent windows is not certainty


def test_reblend_learned_is_nan_without_forward_returns_and_present_with_them():
    p = _panel(n_dates=30)
    sessions = pd.DatetimeIndex(sorted(p["session"].unique()))
    assert A.reblend_learned(p, None, sessions).isna().all()
    out = A.arm_scores(p, vol=pd.Series(1.0, index=p.index), fwd=p["fwd"], sessions=sessions)
    assert out["reblend_learned"].notna().all()
    first = p["session"] == sessions[0]                  # nothing closed yet -> identical to the live reblend
    assert np.allclose(out.loc[first, "reblend_learned"], out.loc[first, "reblend"])


# ── reblend_sector_rs_gate (AF-20261119-08: gate names lagging their sector) ─────────

def test_sector_rs_gate_haircuts_only_lagging_names_and_fails_open_on_nan():
    p = _panel(n_dates=2, n=10)
    # Give half the names positive RS, half negative, and one NaN
    rs = pd.Series([0.05, -0.02, 0.01, -0.08, 0.00, -0.01, 0.10, -0.04, np.nan, 0.03] * 2, index=p.index)
    base = A.reblend(p)
    gated = A.reblend_sector_rs_gate(p, rs)
    lagging = rs < 0.0
    # Stocks with rs < 0 must be haircut by exactly SECTOR_RS_GATE_MULT (0.7)
    assert np.allclose(gated[lagging], base[lagging] * A.SECTOR_RS_GATE_MULT)
    # Non-lagging (>= 0 or NaN) must keep the exact base score (fail-open)
    assert np.allclose(gated[~lagging], base[~lagging])


def test_sector_rs_gate_reads_column_from_dataframe_if_series_not_passed():
    p = _panel(n_dates=2, n=10)
    rs_vals = [0.05, -0.02, 0.01, -0.08, 0.00, -0.01, 0.10, -0.04, np.nan, 0.03] * 2
    p_with_col = p.assign(rs_vs_sector_21d=rs_vals)
    base = A.reblend(p)
    gated = A.reblend_sector_rs_gate(p_with_col)
    lagging = pd.Series(rs_vals, index=p.index) < 0.0
    assert np.allclose(gated[lagging], base[lagging] * A.SECTOR_RS_GATE_MULT)
    assert np.allclose(gated[~lagging], base[~lagging])


def test_sector_rs_gate_is_blank_for_unpopulated_sessions():
    a, b = _panel(n_dates=1, n=10, seed=1), _panel(n_dates=1, n=10, seed=2)
    b["session"] = pd.Timestamp("2026-01-06")
    p = pd.concat([a, b], ignore_index=True)
    # Session a has RS data; session b has all-NaN
    rs = pd.Series([0.05, -0.02, 0.01, -0.08, 0.00, -0.01, 0.10, -0.04, 0.02, 0.03] + [np.nan] * 10, index=p.index)
    out = A.reblend_sector_rs_gate(p, rs)
    # Session a has values; session b is all-NaN
    assert out[p.session == a.session.iloc[0]].notna().all()
    assert out[p.session == b.session.iloc[0]].isna().all()


def test_sector_rs_gate_is_blank_when_feature_absent():
    p = _panel(n_dates=2, n=10)
    assert A.reblend_sector_rs_gate(p).isna().all()


def test_sector_rs_gate_negative_control_fails_if_haircut_or_threshold_mutated():
    p = _panel(n_dates=1, n=10)
    rs = pd.Series([0.05, -0.02, 0.01, -0.08, 0.00, -0.01, 0.10, -0.04, 0.02, 0.03], index=p.index)
    base = A.reblend(p)
    gated = A.reblend_sector_rs_gate(p, rs)
    # Negative control: lagging stocks must strictly be lower than base
    lagging_idx = p.index[rs < 0.0]
    for idx in lagging_idx:
        assert gated.loc[idx] < base.loc[idx]
        assert abs(gated.loc[idx] - base.loc[idx] * 0.7) < 1e-9


# -- AF-20261222-16: the arms use the regime the ranker weighted by, not the raw stored label --

def _runs(*stamps):
    return pd.Series(pd.to_datetime(list(stamps)).tz_localize("Asia/Kolkata"))


def test_weight_regime_uses_only_the_vix_close_known_at_the_run():
    vix = pd.Series([13.0, 15.0], index=["2026-12-17", "2026-12-18"])
    got = A.weight_regime(pd.Series(["HIGH_VOL"] * 4), _runs("2026-12-18 08:00", "2026-12-18 22:30", "2026-12-19 18:00",
                                                          "2026-12-17 08:00"), vix)
    assert list(got) == ["SIDEWAYS", "HIGH_VOL", "HIGH_VOL", "HIGH_VOL"]      # the last run has no earlier close


def test_weight_regime_agrees_with_the_ranker_for_every_label():
    from types import SimpleNamespace as NS
    from unified_ranker import UnifiedRanker as R
    for label in ("HIGH_VOL", "CRASH", "BULL", "BEAR", "SIDEWAYS"):
        for v in (12.0, 14.0, 16.0, 17.2, 20.0):
            con = NS(execute=lambda *_: NS(fetchone=lambda: {"close": v}))
            ranker = R._effective_regime_for_weights(NS(conn=con, _HIGH_VOL_VIX_FLOOR=R._HIGH_VOL_VIX_FLOOR,
                                                        _CRASH_VIX_FLOOR=R._CRASH_VIX_FLOOR), label)
            got = A.weight_regime(pd.Series([label]), _runs("2026-12-18 22:30"), pd.Series([v], index=["2026-12-18"]))
            assert got.iat[0] == ranker, (label, v)


# -- live_* arms: the published score rebuilt exactly, with one thing changed (signal rescue 2026-12-25) --

LIVE_ARMS = ("live_raw_ml", "live_red_flag_label_only", "live_momentum_merged", "live_no_volume")


def _live_session(n=60, seed=5, day="2026-12-01", regime="BULL"):
    """One session whose unified_score is the ranker's own build: confluence + technical, then the recorded penalties."""
    import unified_ranker as R
    rng = np.random.default_rng(seed)
    p = _slot_session(n, seed).assign(session=pd.Timestamp(day), regime=regime, ml_score=50.0)
    p["technical_score"] = pd.Series(_normalize_to_100(dict(enumerate(rng.integers(0, 5, n).astype(float))))).values
    p["pen_quality"], p["pen_crowding"] = rng.choice([1.0, 0.85], n), 1.0
    p["pen_red_flag"], p["pen_high_vol"] = np.arange(n) % 5 == 0, np.arange(n) % 7 == 0
    p["raw_ml"] = rng.normal(55, 4.3, n)
    eng = {e: dict(enumerate(p[f"{e}_score"])) for e in ("confluence", "technical")}
    p["unified_score"] = [round(R._blend({e: eng[e][i] for e in eng}, set(eng), R.REGIME_WEIGHTS[regime])
                                * p.pen_quality[i] * (R.RED_FLAG_VETO_MULT if p.pen_red_flag[i] else 1)
                                * (R.HIGH_VOL_VETO_MULT if p.pen_high_vol[i] else 1), 2) for i in range(n)]
    return p


def test_live_replay_with_nothing_changed_is_the_published_score():
    p = _live_session()
    assert (A.live_replay(p) - p["unified_score"]).abs().max() < 0.011


def test_red_flag_label_only_undoes_only_the_halving():
    p = _live_session()
    got, red = A.live_red_flag_label_only(p), p["pen_red_flag"]
    assert red.any() and np.allclose(got[red], 2 * p["unified_score"][red], atol=0.021)
    assert np.allclose(got[~red], p["unified_score"][~red], atol=0.011)


def test_raw_ml_enters_at_its_live_weight_and_keeps_the_penalties():
    p = _live_session()
    w = REGIME_WEIGHTS["BULL"]
    ml = pd.Series(_normalize_to_100(dict(enumerate(p["raw_ml"]))))
    blend = (w["ml"] * ml + w["confluence"] * p["confluence_score"] + w["technical"] * p["technical_score"]) / \
        (w["ml"] + w["confluence"] + w["technical"])
    mult = p["pen_quality"] * np.where(p["pen_red_flag"], .5, 1) * np.where(p["pen_high_vol"], .7, 1)
    assert np.allclose(A.live_raw_ml(p), blend * mult)


def test_raw_ml_flatter_than_the_live_floor_is_dropped_as_the_ranker_would():
    p = _live_session()
    p["raw_ml"] = 50 + (p["raw_ml"] - 55) / 10
    assert np.allclose(A.live_raw_ml(p), A.live_replay(p))


def test_raw_ml_is_blank_for_a_session_without_point_in_time_probabilities():
    p = _live_session()
    p.loc[p.index[: len(p) // 2], "raw_ml"] = np.nan                    # half the session was re-scored after the call
    assert A.live_raw_ml(p).isna().all()


def test_slot_arms_change_only_their_slot():
    p = _live_session()
    pct = lambda s: pd.Series(_normalize_to_100(dict(enumerate(s)))).values
    no_vol = p.assign(confluence_score=pct(p.cs_trend + p.cs_sector + p.cs_fund))
    merged = p.assign(confluence_score=pct((p.cs_trend + p.cs_sector * 15 / 8) / 2 + p.cs_vol + p.cs_fund))
    assert np.allclose(A.live_no_volume(p), A.live_replay(no_vol, check=False))
    assert np.allclose(A.live_momentum_merged(p), A.live_replay(merged, check=False))
    assert not np.allclose(A.live_no_volume(p), A.live_replay(p))


def test_live_arms_are_blank_where_the_published_score_cannot_be_rebuilt_and_leave_other_sessions_alone():
    a, b = _live_session(seed=5), _live_session(seed=6, day="2026-12-02")
    b["unified_score"] = b["unified_score"].to_numpy()[::-1]
    out = A.arm_scores(pd.concat([a, b], ignore_index=True), vol=pd.Series(1.0, index=range(len(a) + len(b))))
    for arm in LIVE_ARMS:
        assert out[arm][: len(a)].notna().all() and out[arm][len(a):].isna().all(), arm


def test_live_arms_are_blank_before_penalties_were_recorded_and_do_not_touch_the_existing_arms():
    p = _live_session()
    bare = p.drop(columns=["pen_quality", "pen_red_flag", "pen_high_vol", "pen_crowding", "raw_ml"])
    vol = pd.Series(np.linspace(0, 1, len(p)), index=p.index)
    old, new = A.arm_scores(bare, vol=vol), A.arm_scores(p, vol=vol)
    assert old[list(LIVE_ARMS)].isna().all().all() and new[list(LIVE_ARMS)].notna().all().all()
    pd.testing.assert_frame_equal(old.drop(columns=list(LIVE_ARMS)), new.drop(columns=list(LIVE_ARMS)))
