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


def test_intraday_and_exit_policy_levels():
    from exit_policy import suggest_levels
    from intraday_ranker import _atr_barriers, _atr_barriers_short
    levels = [*_atr_barriers(1351.37, 27.31)[:2], *_atr_barriers_short(1351.37, 27.31)[:2], *suggest_levels(1351.37, 6.13, -3.17)]
    assert levels == [round_to_tick(v) for v in levels]


@pytest.mark.parametrize("path", ["unified_ranker.py", "screener_signal_generator.py", "agents/strategist_agent.py"])
def test_published_levels_are_not_rounded_to_the_paisa(path):
    """These build levels inline, so the source is scanned: no `round(<price> * 0.99, 2)` style level."""
    import re
    src = open(os.path.join(os.path.dirname(__file__), '..', path), encoding='utf8').read()
    assert not re.findall(r"(?<!\w)round\((?:ep|price|cmp|entry_mid) [*+-] [^\n]*?, 2\)", src)
