"""The combined avoid filter (AF-20261230-24): rule boundaries, and a planted effect through the whole grading path. No database."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SPEC = importlib.util.spec_from_file_location(
    "avoid_filter", Path(__file__).resolve().parents[3] / "research" / "out" / "avoid-filter-20261230" / "run.py")
A = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(A)
S = pd.bdate_range("2026-01-01", periods=160)
EMPTY = {"results": {}, "bonus": {}, "ipo": {}, "cash": {}}


def flag_one(k, day=0.0, mkt=0.0, **events):
    d = pd.DataFrame(day, index=S, columns=["X"])
    calls = pd.DataFrame({"symbol": ["X"], "session": [S[k]]})
    return A.flag(calls, S, d, pd.Series(mkt, index=S), EMPTY | events, A.P).iloc[0]


def test_strong_stock_on_a_weak_day_needs_both():
    assert flag_one(50, 0.03, -0.01).up_weak_market
    assert not flag_one(50, 0.029, -0.02).up_weak_market
    assert not flag_one(50, 0.05, -0.009).up_weak_market


def test_up_without_results_counts_against_the_market_and_ends_at_20_sessions():
    assert flag_one(50, 0.04, 0.01).up_no_results
    assert not flag_one(50, 0.035, 0.01).up_no_results
    assert not flag_one(50, 0.04, 0.0, results={"X": [30]}).up_no_results
    assert flag_one(50, 0.04, 0.0, results={"X": [29]}).up_no_results
    assert flag_one(50, 0.04, 0.0, results={"X": [51]}).up_no_results   # not filed yet


@pytest.mark.parametrize("k,hit", [(49, False), (50, True), (54, True), (55, False)])
def test_bonus_and_cash_block_five_entries(k, hit):
    assert flag_one(k, bonus={"X": [50]}).bonus_split == hit
    assert flag_one(k, cash={"X": [50]}).weak_cash == hit


@pytest.mark.parametrize("k,hit", [(58, False), (59, True), (66, True), (67, False)])
def test_ipo_blocks_eight_entry_sessions(k, hit):
    assert flag_one(k, ipo={"X": 60}).ipo_lockin == hit   # the entry is session k + 1


def test_later_notices_of_the_same_bonus_do_not_restart_the_wait():
    d = pd.to_datetime(["2026-01-01", "2026-01-20", "2026-02-05"])
    assert A.first_per_month(d) == [d[0], d[2]]


def made_up(planted, seed=1, names=700):
    """Random prices. Every session 12 Buys are skipped; those fall `planted` over the hold, starting after the entry open."""
    rng = np.random.default_rng(seed)
    cols = [f"S{i}" for i in range(names)]
    r = rng.normal(0, 0.02, (len(S), names))
    pick = np.stack([rng.permutation(names)[:72] for _ in S])
    for k in range(len(S) - 1):
        r[k + 1, pick[k, :12]] += planted
    c = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=S, columns=cols)
    o = c.shift(1).fillna(100.0)
    bars = {"open": o, "high": pd.DataFrame(np.maximum(o, c) * 1.001, S, cols), "low": pd.DataFrame(np.minimum(o, c) * .999, S, cols), "close": c}
    rows = [dict(session=S[k], symbol=y, buy=y in b, skip=y in w) for k in range(20, len(S))
            for b, w in [({cols[i] for i in pick[k]}, {cols[i] for i in pick[k, :12]})] for y in cols]
    f = pd.DataFrame(rows)
    return f.assign(**{x: f["skip"] for x in A.RULES}), bars


def result(planted):
    f, bars = made_up(planted)
    g = A.add_returns(f, S, bars, A.P)
    d = A.gap_by_session(g, A.P)
    return g, d, A.judge(d, A.gap_by_session(g, A.P, "raw"), A.random_removal(g, d.index, A.P), A.P)


def test_a_planted_loss_is_found_at_its_size():
    g, d, j = result(-0.02)
    assert len(d) == 160 - 20 - 6 and g.session.max() == S[-7]   # the last call with an exit open
    assert 1.5 < j["gap_pct"] < 2.5 and j["verdict"] == "PASS" and j["beats_random_removals"] == 1.0
    lv = A.levels(g, d.index)
    assert lv.loc["kept Buys", "own, before costs"] > lv.loc["all Buys", "own, before costs"] > lv.loc["skipped Buys", "own, before costs"]


def test_nothing_planted_reads_about_zero():
    _, _, j = result(0.0)
    assert abs(j["gap_pct"]) < 0.5 and j["verdict"] == "FAIL"


def test_random_removal_is_centred_on_zero():
    f, bars = made_up(-0.02)
    g = A.add_returns(f, S, bars, A.P)
    r = A.random_removal(g, A.gap_by_session(g, A.P).index, A.P)
    assert abs(r.mean()) < 0.02 and r.std() > 0


def test_a_locked_open_is_left_out_of_every_group():
    f, bars = made_up(0.0)
    k = 30
    y = f[(f.session == S[k]) & f.buy].symbol.iloc[0]
    bars["high"].loc[S[k + 1], y] = bars["low"].loc[S[k + 1], y] = bars["open"].loc[S[k + 1], y]
    g = A.add_returns(f, S, bars, A.P)
    x = g[(g.session == S[k]) & (g.symbol == y)].iloc[0]
    assert x.locked and np.isnan(x.fwd)


def test_forward_shows_no_result_before_it_is_due():
    f, bars = made_up(-0.02)
    p = A.P | {"futility_sessions": 50, "verdict_sessions": 200}
    assert A.forward(f, S, bars, p) == "WAIT: 134 of 200 sessions graded; past the futility point, continues"
    f2, bars2 = made_up(0.02)
    assert A.forward(f2, S, bars2, p).startswith("STOPPED")
    assert "'verdict': 'PASS'" in A.forward(f, S, bars, p | {"verdict_sessions": 120})
