"""AF-20261213-08: a symbol whose every recorded ISIN is a fund is dropped from the base panel; unknowns stay."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pandas as pd

import factor_backtest as fb


def _px(*symbols):
    return pd.DataFrame({'symbol': list(symbols), 'date': '2024-01-01', 'open': 1.0, 'close': 1.0, 'volume': 1})


def test_provable_funds_are_dropped_and_unknown_symbols_stay(monkeypatch):
    monkeypatch.setattr(fb, 'read_df', lambda q, *a, **k: pd.DataFrame({'symbol': ['NIFTYBEES']}))
    out = fb._drop_funds(_px('NIFTYBEES', 'TCS', 'NOISIN'))
    assert sorted(out['symbol']) == ['NOISIN', 'TCS']


def test_missing_isin_table_leaves_the_panel_untouched(monkeypatch):
    def boom(*a, **k):
        raise Exception('relation "nse_symbol_isin" does not exist')
    monkeypatch.setattr(fb, 'read_df', boom)
    assert len(fb._drop_funds(_px('NIFTYBEES', 'TCS'))) == 2
