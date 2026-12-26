"""AF-20261021-03: an indicator without enough bars is unknown, not 0."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import feature_engineering as fe  # noqa: E402

FIRST_VALID_BAR = {"above_sma200": 199, "adx": 27, "di_plus": 15, "di_minus": 15, "atr_14": 13, "atr_pct": 13}


def _features(n):
    close = 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, n)))
    df = pd.DataFrame(
        {"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1000.0 + np.arange(n)},
        index=pd.date_range("2026-01-01", periods=n),
    )
    engine = next(c for c in vars(fe).values() if isinstance(c, type) and hasattr(c, "_compute_ohlcv_features"))
    return engine._compute_ohlcv_features(engine.__new__(engine), df)


def test_warm_up_is_null_and_every_later_bar_has_a_value():
    out = _features(260)
    for col, first in FIRST_VALID_BAR.items():
        assert out[col].iloc[:first].isna().all(), col
        assert out[col].iloc[first:].notna().all(), col
    assert set(out["above_sma200"].dropna()) <= {0.0, 1.0}


def test_a_rebuild_fills_the_first_row_it_rewrites(monkeypatch):
    """AF-20261227-15: the window's own first year was rewritten with blanks every night, over good values."""
    days = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=900)
    close = 100 * np.exp(np.cumsum(np.random.default_rng(2).normal(0, 0.01, len(days))))
    bars = pd.DataFrame({"date": days, "open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1000.0})
    monkeypatch.setattr(fe, "read_df", lambda sql, params: bars[bars["date"] >= pd.Timestamp(params[1])].copy())
    for name in [n for n in vars(fe.FeatureEngineer) if n.startswith("_merge_")]:
        monkeypatch.setattr(fe.FeatureEngineer, name, lambda self, feat, *a: feat)
    _, feat = fe._compute_symbol_unscaled(("X", 504, None))
    start = pd.Timestamp.today().normalize() - pd.Timedelta(days=504)
    assert start <= feat.index[0] <= start + pd.Timedelta(days=4)
    assert feat[["sma200", "ret_252d", "ret_12m_ex1m", "ret_126d", "rsi_14"]].notna().all().all()


def test_global_returns_come_from_closes_not_the_stored_column(monkeypatch):
    """AF-20261227-16: the stored ret_5d was blank from August to November 2026."""
    days = pd.bdate_range("2026-09-01", periods=20)
    monkeypatch.setattr(fe, "_read_global", lambda sql, params=(): pd.DataFrame(
        {"date": days, "close": np.arange(100.0, 120.0), "ret_5d": np.nan}))
    e = fe.FeatureEngineer.__new__(fe.FeatureEngineer)
    out = e._merge_macro(pd.DataFrame(index=days))
    assert abs(out["dxy"].iloc[5] - 0.05) < 1e-12 and out["sp500_ret_5d"].iloc[5:].notna().all()


def test_rolling_slope_is_the_least_squares_slope():
    s = pd.Series(np.random.default_rng(4).normal(100, 5, 40))
    got = fe.rolling_slope(s, 10)
    assert got.iloc[:9].isna().all()
    for i in (9, 25, 39):
        assert abs(got.iloc[i] - np.polyfit(range(10), s.iloc[i - 9:i + 1], 1)[0]) < 1e-9
    assert fe.rolling_slope(s.iloc[:4], 10).isna().all()
