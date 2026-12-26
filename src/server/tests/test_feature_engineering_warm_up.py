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
