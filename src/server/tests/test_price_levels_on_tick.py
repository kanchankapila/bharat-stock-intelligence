"""AF-20261227-12: stops and targets were rounded to the paisa, so above Rs 250 most were prices NSE rejects.
Grid: NSE circular CMTR67133, in force since 2025-04-15."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from technical_analysis_engine import compute_atr_barriers, round_to_tick  # noqa: E402


@pytest.mark.parametrize("price, expected", [
    (123.456, 123.46), (612.37, 612.35), (1234.57, 1234.6), (7321.3, 7321.5), (15432.4, 15432.0), (88123.0, 88125.0)])
def test_grid(price, expected):
    assert round_to_tick(price) == expected


def test_barriers_are_orderable_prices():
    target, stop = compute_atr_barriers(1351.0, 27.3, 'long')
    assert (target, stop) == (1419.3, 1310.1)   # 1419.25 and 1310.05 before
