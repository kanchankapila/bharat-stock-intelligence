"""A moving average is unknown until its whole window exists.

The evening grid averaged whatever bars a stock had: ARCIL, with 67 bars, carried a "200-day average"
and above_sma200 = 1, which the confluence trend score and the models read as a real uptrend.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _bars(n):
    return [{"date": str(i), "open": 100 + i, "high": 101 + i, "low": 99 + i, "close": 100.0 + i, "volume": 1000}
            for i in range(n)]


def test_short_history_has_no_long_average():
    from backfill_technical_features import compute_indicators
    ind = compute_indicators(_bars(67))
    assert ind["sma50"] is not None
    assert ind["sma200"] is None
    assert ind["above_sma200"] is None
    assert compute_indicators(_bars(49))["sma50"] is None


def test_full_window_is_unchanged():
    from backfill_technical_features import compute_indicators
    ind = compute_indicators(_bars(210))
    assert ind["sma200"] == round(sum(100.0 + i for i in range(10, 210)) / 200, 2)
    assert ind["above_sma200"] == 1
    falling = [{**b, "close": 400.0 - i} for i, b in enumerate(_bars(210))]
    assert compute_indicators(falling)["above_sma200"] == 0
