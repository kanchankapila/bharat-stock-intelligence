import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import price_setups as ps  # noqa: E402


def _walk(n=420, seed=7):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0006, 0.018, n)))
    o = c * (1 + rng.normal(0, 0.006, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.008, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.008, n)))
    v = rng.integers(1e5, 1e6, n).astype(float)
    idx = pd.bdate_range("2021-01-01", periods=n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)


def _bars(rows):
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["volume"] = 1e5
    df.index = pd.bdate_range("2024-01-01", periods=len(df))
    return df


def test_structure_is_point_in_time_at_every_bar():
    df = _walk(n=260)
    full = ps.structure(df)
    for k in range(10, len(df)):
        pd.testing.assert_frame_equal(ps.structure(df.iloc[:k]), full.iloc[:k], obj=f"structure cut at {k}")


@pytest.mark.parametrize("k", range(262, 420, 3))
def test_swing_setups_are_point_in_time(k):
    df = _walk()
    nifty = _walk(seed=11)["close"]
    full = ps.swing_setups(df, nifty)
    part = ps.swing_setups(df.iloc[:k], nifty.iloc[:k])
    assert set(full) == set(ps.SETUPS) and len(ps.SETUPS) == 23
    for name in ps.SETUPS:
        np.testing.assert_array_equal(part[name][0], full[name][0][:k], err_msg=name)
        np.testing.assert_array_equal(part[name][1], full[name][1][:k], err_msg=name)


def test_snapshot_agrees_with_the_per_bar_columns():
    df = _walk(n=300)
    s = ps.structure(df)
    snap = ps.structure_snapshot(df)
    breaks = {(e["i"], e["type"], e["dir"]) for e in snap["events"] if e["type"] != "Sweep"}
    expect = {(i, "BOS", 1) for i in np.nonzero(s["bos_up"].to_numpy())[0]} | \
             {(i, "BOS", -1) for i in np.nonzero(s["bos_down"].to_numpy())[0]} | \
             {(i, "CHoCH", 1) for i in np.nonzero(s["choch_up"].to_numpy())[0]} | \
             {(i, "CHoCH", -1) for i in np.nonzero(s["choch_down"].to_numpy())[0]}
    assert breaks == expect and breaks
    kinds = [z["kind"] for z in snap["zones"]]
    assert kinds.count("fvg_bull") == s["fvg_bull_open"].iloc[-1]
    assert kinds.count("fvg_bear") == s["fvg_bear_open"].iloc[-1]
    assert snap["trend"] == s["struct_trend"].iloc[-1]


def test_bullish_fvg_opens_then_fills():
    rows = [(100, 101, 99, 100)] * 20 + [(100, 101, 99.5, 100.8), (101, 105, 100.9, 104.8), (105, 106, 102, 105.5),
                                         (105, 105.5, 103, 104), (104, 104.5, 100.5, 101)]
    s = ps.structure(_bars(rows))
    assert s["fvg_bull_open"].iloc[21] == 0
    assert s["fvg_bull_open"].iloc[22] == 1          # bar 22 low 102 > bar 20 high 101
    assert s["fvg_bull_open"].iloc[23] == 1
    assert s["fvg_bull_open"].iloc[24] == 0          # low 100.5 traded through the gap's bottom


def test_bos_only_after_the_swing_high_is_confirmed():
    rows = [(100, 101, 99, 100)] * 10
    rows += [(100, 103, 100, 102), (102, 108, 101, 107), (107, 107.5, 104, 105), (105, 106, 103, 104),
             (104, 105, 102, 103), (103, 104, 101, 102)]          # swing high 108 at bar 11, confirmed at bar 14
    rows += [(102, 106, 101, 105), (105, 109, 104, 108.6)]        # close 108.6 > 108 at bar 17
    s = ps.structure(_bars(rows), swing_n=3)
    assert not s["bos_up"].iloc[:17].any() and not s["choch_up"].iloc[:17].any()
    assert s["bos_up"].iloc[17] or s["choch_up"].iloc[17]
    assert s["struct_trend"].iloc[17] == 1


def test_sweep_of_confirmed_swing_low():
    rows = [(100, 101, 99, 100)] * 10
    rows += [(100, 100.5, 97, 98), (98, 99, 95, 96), (96, 98, 95.5, 97.5), (97.5, 99, 96.5, 98.5),
             (98.5, 100, 97.5, 99.5)]                             # swing low 95 at bar 11, confirmed at bar 14
    rows += [(99, 99.5, 94.5, 96)]                                # trades under 95, closes back above
    s = ps.structure(_bars(rows), swing_n=3)
    assert s["sweep_low"].iloc[15]
    assert not s["sweep_low"].iloc[:15].any()


def test_warmup_is_nan_and_never_signals():
    df = _walk(n=120)
    out = ps.swing_setups(df)
    for name, (sig, stop) in out.items():
        assert not sig.any(), name                   # 200-day trend filter is not knowable yet
    assert np.isnan(ps.indicators(df)["sma200"]).all()


def test_twenty_day_breakout_fires_in_an_uptrend():
    n = 300
    c = np.linspace(100, 200, n)
    c[-1] = c[-2] * 1.05
    df = pd.DataFrame({"open": c * 0.995, "high": c * 1.002, "low": c * 0.99, "close": c, "volume": 1e5},
                      index=pd.bdate_range("2022-01-03", periods=n))
    sig, stop = ps.swing_setups(df)["20-day breakout"]
    assert sig[-1] and stop[-1] < c[-1]
