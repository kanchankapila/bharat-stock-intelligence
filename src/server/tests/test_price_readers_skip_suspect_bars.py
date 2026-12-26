"""AF-20261227-09: a quarantined bar (is_suspect = 1) is a price nobody traded. Every reader that turns
stock_ohlcv closes into a return, volatility or range must leave it out."""
import os
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

SERVER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER))

RETURN_READERS = [
    "correlationService.ts", "sector_global_corr.py", "agents/strategist_agent.py", "mover_screener_fetcher.py",
    "live_screener_resolver.py", "provider_score_reverse_engineering.py", "url_explorer/returns.py",
    "early_hours_predictor.py", "risk_metrics_engine.py", "quantScoringService.ts",
    "../../backend-python/app/portfolio_analytics.py",
]
# A price series read (a close with no MAX/LIMIT 1 around it), up to the end of the statement.
SERIES_READ = re.compile(r"SELECT(?:(?!SELECT|MAX\(|COUNT\(|DISTINCT).){0,200}?\bclose\b(?:(?!SELECT).){0,120}?FROM\s+stock_ohlcv\b.{0,420}",
                         re.S | re.I)


@pytest.mark.parametrize("name", RETURN_READERS)
def test_reader_filters_quarantined_bars(name):
    reads = SERIES_READ.findall((SERVER / name).read_text(encoding="utf8"))
    assert reads, f"{name}: no stock_ohlcv series read found; update RETURN_READERS"
    assert all("is_suspect" in r for r in reads), f"{name} reads quarantined bars"


def test_sector_return_is_the_mean_of_stock_returns():
    """It was the change in the mean PRICE, so one Rs 1,00,000 stock was the whole sector."""
    from sector_global_corr import sector_return
    px = pd.DataFrame({"MRF": [100_000.0, 110_000.0, 110_000.0], "A": [100.0, 100.0, 90.0], "B": [None, 50.0, 50.0]})
    got = sector_return(px)
    assert got.iloc[1] == pytest.approx(0.05)
    assert got.iloc[2] == pytest.approx(-0.10 / 3)
