"""
AF-20261119-15: technical_signals.rsi had two definitions, a plain 14-bar mean here and Wilder smoothing in
technicalSignalsService.computeRSI. The expected values below are computeRSI's own output on CLOSES
(the function evaluated from the .ts source, 2026-12-05).
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backfill_technical_features import _rsi  # noqa: E402

CLOSES = [100, 102, 101, 105, 107, 104, 103, 108, 110, 109, 111, 115, 114, 112, 116, 118, 117, 121, 119, 118,
          122, 125, 120, 119, 123, 124, 128, 126, 127, 131]


@pytest.mark.parametrize("bars, expected", [(15, 73.52941176470588), (20, 69.21645454046785), (30, 72.07155383655802)])
def test_rsi_matches_the_typescript_definition(bars, expected):
    assert _rsi(CLOSES[:bars]) == pytest.approx(expected, abs=0.005)


def test_short_and_one_way_series():
    assert _rsi(CLOSES[:14]) is None
    assert _rsi(list(range(1, 40))) == 100.0
