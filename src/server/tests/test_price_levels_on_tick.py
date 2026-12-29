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


@pytest.mark.parametrize("tier", ["confluence", "rec_log", "unified"])
def test_a_plan_stored_before_the_grid_is_published_on_it(tier):
    """Rows of 24 December and earlier hold paisa levels and are republished for up to 30 days (DLF 740.02 on 2026-12-28)."""
    from unified_ranker import UnifiedRanker
    row = {"entry_zone_low": 780.02, "entry_zone_high": 790.03, "stop_loss": 740.02, "target_1": 872.23, "target_2": 954.86, "target_3": 1037.49,
           "entry_price": 785.0, "entry": 785.0, "stopLoss": 740.02, "target": 872.23, "timeframe": "SWING", "trade_reasoning": "x", "sector": "x"}
    maps = {"confluence": {}, "rec_log": {}, "unified": {}, tier: {"DLF": row}}
    et = UnifiedRanker._get_entry_targets(object.__new__(UnifiedRanker), "DLF", maps["confluence"], maps["rec_log"], maps["unified"], {})
    assert (et["stop_loss"], et["target_1"]) == (740.0, 872.25)
    if tier != "unified":
        assert (et["target_2"], et["target_3"]) == (954.85, 1037.5)
    assert all(et[k] == round_to_tick(et[k]) for k in ("entry_zone_low", "entry_zone_high"))


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
@pytest.mark.parametrize("tier", ["confluence", "rec_log", "unified"])
def test_a_stored_level_that_is_not_a_number_does_not_stop_the_ranking(tier, bad):
    """129 recommendation_log rows hold NaN; rounding one raised and would have ended the whole run."""
    from unified_ranker import UnifiedRanker
    row = {"entry_zone_low": 780.0, "entry_zone_high": 790.0, "stop_loss": bad, "target_1": 872.0, "target_2": bad, "target_3": bad,
           "entry_price": 785.0, "entry": 785.0, "stopLoss": bad, "target": 872.0, "timeframe": "SWING", "trade_reasoning": "x", "sector": "x"}
    maps = {"confluence": {}, "rec_log": {}, "unified": {}, tier: {"DLF": row}}
    et = UnifiedRanker._get_entry_targets(object.__new__(UnifiedRanker), "DLF", maps["confluence"], maps["rec_log"], maps["unified"], {})
    assert et["stop_loss"] is None
