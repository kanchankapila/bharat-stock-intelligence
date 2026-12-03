"""combo_reversal_shadow: the forward arm for the combined sector-relative + delivery book (AF-20261203-01).
Rules are frozen by docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import combo_reversal_shadow as crs  # noqa: E402

P = crs.PROTOCOL


def _market(n_sessions=40):
    """Two sectors of 10 names; close grows at a per-name rate, delivery rises linearly. Fully deterministic."""
    dates = pd.bdate_range("2026-09-01", periods=n_sessions)
    rows, deliv, secs = [], [], []
    for s in range(20):
        sym = f"{'X' if s < 10 else 'Y'}{s}"
        secs.append((sym, "SecX" if s < 10 else "SecY"))
        g = 0.001 * (s + 1)
        for t, d in enumerate(dates):
            close = 100.0 * (1 + g) ** t
            rows.append((sym, d, close * 0.99, close, 5e7))   # ADT = 100 * 5e7 / 1e7 = 500 cr
            deliv.append((sym, d, 10.0 + t * (0.1 + 0.01 * s)))
    px = pd.DataFrame(rows, columns=["symbol", "date", "open", "close", "volume"])
    return (px, pd.DataFrame(secs, columns=["symbol", "sector"]),
            pd.DataFrame(deliv, columns=["symbol", "date", "deliv_pct"]), dates)


def test_formation_sessions_are_every_fifth_from_the_first_session_on_or_after_start():
    sess = pd.bdate_range("2026-12-01", periods=30)
    f = crs.formation_sessions(sess, "2026-12-04")
    i0 = list(sess).index(pd.Timestamp("2026-12-04"))
    assert f == [sess[i] for i in range(i0, 30, 5)]
    assert crs.formation_sessions(sess, "2026-12-06")[0] == pd.Timestamp("2026-12-07")  # Sunday start -> Monday


def test_build_scores_matches_an_independent_computation():
    px, sectors, deliv, dates = _market()
    sc = crs.build_scores(px, sectors, deliv, P)
    last = dates[-1]
    d = sc[sc.date == last].set_index("symbol")
    assert d.elig.all() and len(d) == 20
    # rel5: 5-session return minus the sector median, in percent
    close = px.pivot(index="date", columns="symbol", values="close")
    ret5 = (close.loc[last] / close.loc[dates[-6]] - 1)
    sec = sectors.set_index("symbol").sector
    expected = (ret5 - ret5.groupby(sec).transform("median")) * 100
    assert d.rel5.sub(expected.reindex(d.index)).abs().max() < 1e-9
    # dtrend: mean of last 5 minus mean of last 20 session delivery
    dp = deliv.pivot(index="date", columns="symbol", values="deliv_pct")
    exp_dt = dp.iloc[-5:].mean() - dp.iloc[-20:].mean()
    assert d.dtrend.sub(exp_dt.reindex(d.index)).abs().max() < 1e-9
    # score: mean of the percentile ranks of (-rel5) and dtrend
    ra = (-d.rel5).rank(pct=True)
    rb = d.dtrend.rank(pct=True)
    assert d.score.sub((ra + rb) / 2).abs().max() < 1e-9


def test_a_low_priced_or_illiquid_name_is_not_eligible():
    px, sectors, deliv, dates = _market()
    px.loc[px.symbol == "X0", ["open", "close"]] = 15.0          # below the Rs 20 floor
    px.loc[px.symbol == "Y19", "volume"] = 1000.0                 # ADT far below Rs 10 cr
    sc = crs.build_scores(px, sectors, deliv, P)
    d = sc[sc.date == dates[-1]].set_index("symbol")
    assert "X0" not in d.index and "Y19" not in d.index and "X1" in d.index and d.elig.all()


def test_a_sector_with_fewer_than_five_eligible_names_gets_no_rel5():
    px, sectors, deliv, dates = _market()
    px.loc[px.symbol.isin([f"Y{i}" for i in range(10, 17)]), "volume"] = 1000.0   # leaves 3 eligible in SecY
    sc = crs.build_scores(px, sectors, deliv, P)
    d = sc[sc.date == dates[-1]].set_index("symbol")
    assert d.loc[["Y17", "Y18", "Y19"], "rel5"].isna().all() and d.loc["X1", "rel5"] == d.loc["X1", "rel5"]
    # still eligible, so still in the benchmark, but unscored and never picked
    assert d.loc[["Y17", "Y18", "Y19"], "score"].isna().all() and d.loc[["Y17", "Y18", "Y19"], "elig"].all()


def _day(n=100):
    return pd.DataFrame({"symbol": [f"S{i}" for i in range(n)], "elig": True,
                         "score": [float(i) for i in range(n)], "score_n": [float(i) for i in range(n)]})


def test_grade_cohort_numbers_and_first_cohort_is_a_full_build():
    day = _day()
    ret = pd.Series({f"S{i}": i / 10.0 for i in range(100)})        # percent, rises with the score
    out = crs.grade_cohort(day, ret, {}, P)
    a = out["A"]
    assert a["turnover"] == 1.0 and a["n"] == 10
    assert a["gross"] == pytest.approx(np.mean([i / 10 for i in range(90, 100)]))
    assert a["net"] == pytest.approx(a["gross"] - 0.30)
    assert a["universe"] == pytest.approx(np.mean([i / 10 for i in range(100)]))
    assert a["excess"] == pytest.approx(a["net"] - a["universe"])
    assert out["A"]["holdings"] == [f"S{i}" for i in range(90, 100)] or set(out["A"]["holdings"]) == {f"S{i}" for i in range(90, 100)}


def test_buffer_arm_trades_less_than_the_rebuilt_arm():
    day = _day()
    day.loc[day.symbol == "S99", ["score", "score_n"]] = 84.5
    ret = pd.Series({f"S{i}": 0.0 for i in range(100)})
    prev = {arm: {f"S{i}" for i in range(90, 100)} for arm in "ABC"}
    out = crs.grade_cohort(day, ret, prev, P)
    assert out["A"]["turnover"] == pytest.approx(0.1)
    assert out["B"]["turnover"] == pytest.approx(0.0)


def test_universe_mean_uses_only_eligible_names_with_a_return():
    day = _day(50)
    day.loc[day.symbol == "S0", "elig"] = False
    ret = pd.Series({f"S{i}": float(i) for i in range(1, 50)})
    ret = ret.drop("S7")                                              # no exit open for S7
    out = crs.grade_cohort(day, ret, {}, P)
    expected = np.mean([i for i in range(1, 50) if i != 7])
    assert out["A"]["universe"] == pytest.approx(expected)


def test_pending_formations_skip_stored_cohorts_and_wait_for_the_exit_open():
    sess = pd.bdate_range("2026-12-01", periods=30)
    forms = crs.formation_sessions(sess, "2026-12-01")
    stored = {forms[0].date().isoformat()}
    ready, waiting = crs.pending_formations(forms, sess, stored)
    # formation index i needs session i+6 to exist
    assert forms[0] not in ready
    assert all(list(sess).index(f) + 6 < len(sess) for f in ready)
    assert all(list(sess).index(f) + 6 >= len(sess) for f in waiting)
    assert set(ready) | set(waiting) | {forms[0]} == set(forms)


def _cohorts(arm_excess, years=None):
    out = []
    for i, e in enumerate(arm_excess):
        formed = pd.Timestamp("2027-01-04") + pd.Timedelta(days=7 * i)
        out.append({"formed": formed.date().isoformat(),
                    "arms": {a: {"excess": e if a == "A" else 0.0} for a in "ABC"}})
    return out


def test_summary_is_low_data_below_the_futility_look():
    s = crs.summarise(_cohorts([0.5] * 51), P)
    assert s["arms"]["A"]["status"] == "LOW-DATA" and s["arms"]["A"]["n"] == 51


def test_futility_look_retires_a_non_positive_arm_and_continues_a_positive_one():
    neg = crs.summarise(_cohorts([-0.2, 0.1] * 26), P)          # mean -0.05
    pos = crs.summarise(_cohorts([0.3, 0.1] * 26), P)           # mean +0.20
    assert neg["arms"]["A"]["status"] == "RETIRED (futile at 52)"
    assert pos["arms"]["A"]["status"] == "CONTINUE"


def test_retirement_is_permanent_even_if_later_cohorts_recover():
    ex = [-0.2, 0.1] * 26 + [5.0] * 98                           # first 52 negative mean, then huge
    s = crs.summarise(_cohorts(ex), P)
    assert s["arms"]["A"]["status"] == "RETIRED (futile at 52)"


def test_verdict_at_150_uses_exactly_the_first_150_and_holm():
    rng = np.random.default_rng(0)
    strong = list(0.6 + rng.normal(0, 0.3, 150))                 # t about 24
    s = crs.summarise(_cohorts(strong + [-9.0] * 20), P)          # later cohorts must not matter
    assert s["arms"]["A"]["n_verdict"] == 150
    assert s["arms"]["A"]["status"] == "PASS"
    weak = list(rng.normal(0.0, 1.0, 150))
    assert crs.summarise(_cohorts(weak), P)["arms"]["A"]["status"] in ("NOT SHOWN", "RETIRED (futile at 52)")


def test_protocol_hash_changes_when_a_rule_changes():
    import forward_test_report as F
    h = F.protocol_hash(P)
    changed = dict(P, cost_round_trip_pct=0.40)
    assert F.protocol_hash(changed) != h and F.protocol_hash(P) == h


def test_a_no_signal_cohort_is_excluded_from_every_statistic_and_from_the_carried_book():
    good = _cohorts([0.4] * 60)
    skipped = {"formed": "2026-12-01", "status": "no_signal"}
    s = crs.summarise(good[:30] + [skipped] + good[30:], P)
    assert s["arms"]["A"]["n"] == 60 and s["cohorts"] == 60
    held = {a: {"arms": {a: {"holdings": ["X1", "X2"]}}} for a in "ABC"}
    c1 = {"formed": "2026-12-04", "arms": {a: {"holdings": ["S1", "S2"], "excess": 0.1} for a in "ABC"}}
    prev = crs.last_holdings([c1, skipped])
    assert prev == {a: {"S1", "S2"} for a in "ABC"}
    assert crs.last_holdings([skipped]) == {}


def test_scored_day_detection_treats_an_all_nan_score_day_as_no_signal():
    day = _day(10)
    assert crs.has_signals(day)
    day["score"] = np.nan
    assert not crs.has_signals(day)
