"""AF-20261227-10: the nightly grid stored one 14-bar DX as technical_signals.adx, while the scanner
stores Wilder's ADX in the same column (60% of grid rows read above 25, against 46% of scanner rows).
Expected values are technicalSignalsService.computeADX's own output on these bars (2026-12-27)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backfill_technical_features import _adx  # noqa: E402

CLOSES = [100, 102, 101, 105, 107, 104, 103, 108, 110, 109, 111, 115, 114, 112, 116, 118, 117, 121, 119, 118,
          122, 125, 120, 119, 123, 124, 128, 126, 127, 131, 129, 125, 126, 122, 118, 119, 121, 117, 115, 116]
BARS = [{'high': c + 1 + i % 3, 'low': c - 1 - (i % 4) * 0.5, 'close': c} for i, c in enumerate(CLOSES)]


@pytest.mark.parametrize("bars, expected", [(29, 39.24227929857752), (30, 39.460582628557326), (40, 25.005745389260216)])
def test_adx_matches_the_typescript_definition(bars, expected):
    assert _adx(BARS[:bars]) == pytest.approx(expected, abs=0.005)


def test_too_short_a_history_has_no_adx():
    assert _adx(BARS[:28]) is None
