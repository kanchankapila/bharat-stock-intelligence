"""
AF-20261213-08: the survivorship fill must admit delisted EQUITIES only.

`load_bhavcopy_adjusted` used to take every `nse_universe_history` EQ/BE symbol absent from
`stock_ohlcv`. Classified by ISIN on 2026-12-13, 1,084 such symbols were: 496 ETFs/index funds
(INF ISIN), 219 rights entitlements (-RE), 140 old tickers of companies already in `stock_ohlcv`
under the new symbol, 216 equities, 13 unknown. The ETFs made the low-volatility book a cash
book (its recorded CAGR -2.85% was +3.96% without them); the renamed tickers were written off at
-100% on the rename date.

The fixture keeps the real shapes: LIQUIDBEES (INF), a rights entitlement (IN9), TWL -> TITAGARH
(same INE ISIN, successor holds the whole history) and a genuine delisting that must still be
admitted (the non-vacuity case: a filter that rejects everything also passes the first three).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pandas as pd
import pytest

import backtester as bt

DAYS = [f'2023-05-{d:02d}' for d in range(1, 11)]


def _bars(symbol, days=DAYS):
    return [(symbol, d, 100.0, 101.0, 99.0, 100.0, 1000) for d in days]


def _fake_read_df(isin_rows, stock_ohlcv_dates, bar_rows):
    def fake(query, *args, **kwargs):
        if 'FROM ohlcv_adjustment_factors' in query:
            return pd.DataFrame([], columns=['symbol', 'ex_date', 'factor'])
        if 'FROM nse_symbol_isin WHERE symbol IN' in query:
            rows = [r for r in isin_rows if f"'{r[0]}'" in query]
            return pd.DataFrame(rows, columns=['symbol', 'isin'])
        if 'FROM nse_symbol_isin WHERE isin IN' in query:
            rows = [r for r in isin_rows if f"'{r[1]}'" in query]
            return pd.DataFrame(rows, columns=['symbol', 'isin'])
        if 'SELECT symbol, date FROM stock_ohlcv' in query:
            rows = [(s, d) for s, d in stock_ohlcv_dates if f"'{s}'" in query]
            return pd.DataFrame(rows, columns=['symbol', 'date'])
        if 'FROM nse_universe_history' in query:
            rows = [r for r in bar_rows if f"'{r[0]}'" in query]
            return pd.DataFrame(rows, columns=['symbol', 'date', 'open', 'high', 'low', 'close', 'volume'])
        raise AssertionError(f'unexpected query: {query[:120]}')
    return fake


def _load(monkeypatch, symbols, isin_rows, stock_ohlcv_dates, bar_rows):
    monkeypatch.setattr(bt, 'read_df', _fake_read_df(isin_rows, stock_ohlcv_dates, bar_rows))
    b = bt.Backtester.__new__(bt.Backtester)
    return b.load_bhavcopy_adjusted(symbols, '2023-01-01', '2023-12-31')


def test_funds_entitlements_renamed_tickers_and_unknowns_are_not_admitted_but_a_delisting_is(monkeypatch):
    symbols = ['LIQUIDBEES', 'ABC-RE', 'TWL', 'SPLITCO', 'NOISIN', 'DELISTED1']
    isin_rows = [
        ('LIQUIDBEES', 'INF732E01037'),   # fund
        ('ABC-RE', 'IN9123A20015'),       # rights entitlement
        ('TWL', 'INE615H01020'),          # old ticker ...
        ('TITAGARH', 'INE615H01020'),     # ... of a company stock_ohlcv holds under the new symbol
        ('SPLITCO', 'INE777A01010'),      # shares an ISIN with a successor that covers little of it
        ('SPLITCO2', 'INE777A01010'),
        ('DELISTED1', 'INE111A01011'),    # a genuine delisting: must be admitted
    ]
    stock_ohlcv_dates = (
        [('TITAGARH', d) for d in DAYS]           # covers every TWL day
        + [('SPLITCO2', d) for d in DAYS[:2]]     # covers 2 of 10 SPLITCO days
    )
    bars = sum((_bars(s) for s in symbols), [])

    out = _load(monkeypatch, symbols, isin_rows, stock_ohlcv_dates, bars)

    assert sorted(out['symbol'].unique()) == ['DELISTED1', 'SPLITCO']


def test_a_symbol_with_no_isin_row_is_not_admitted(monkeypatch):
    out = _load(monkeypatch, ['NOISIN'], [], [], _bars('NOISIN'))
    assert out.empty


def test_missing_isin_table_admits_nothing_instead_of_the_old_everything(monkeypatch):
    def boom(query, *a, **k):
        if 'nse_symbol_isin' in query:
            raise Exception('relation "nse_symbol_isin" does not exist')
        return pd.DataFrame([], columns=['symbol', 'date', 'open', 'high', 'low', 'close', 'volume'])

    monkeypatch.setattr(bt, 'read_df', boom)
    b = bt.Backtester.__new__(bt.Backtester)
    assert b.load_bhavcopy_adjusted(['DELISTED1'], '2023-01-01', '2023-12-31').empty


def test_fill_rejections_reasons():
    rej = bt.fill_rejections(
        isins={'A': {'INF1'}, 'B': {'IN9X'}, 'C': set(), 'D': {'INE1'}, 'E': {'INE1', 'INF2'}},
        dates={'D': set(DAYS)},
        successor_dates={'D': set(DAYS)},
    )
    assert rej == {'A': 'not_equity', 'B': 'not_equity', 'C': 'no_isin',
                   'D': 'renamed_duplicate', 'E': 'not_equity'}
