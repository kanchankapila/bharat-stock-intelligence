"""AF-20261222-10: a renamed company is one company in the factor panel and in the breakout training panel."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
import pandas as pd
import pytest

import breakout_classifier as bc
import movement_predictor as mp
import factor_backtest as fb
import renamed_symbols as rs

DAYS = pd.bdate_range('2023-01-02', periods=320).strftime('%Y-%m-%d')
RENAME = 200        # first session under the new ticker
OTHERS = [f'S{i:02d}' for i in range(12)]


def _bars(symbol, closes, days):
    c = np.asarray(closes, float)
    return pd.DataFrame({'symbol': symbol, 'date': list(days), 'open': c, 'high': c * 1.01, 'low': c * 0.99,
                         'close': c, 'volume': 5_000_000})


def _walk(seed, drift=0.0):
    return 100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(drift, 0.01, len(DAYS))))


TAJ = _walk(1, 0.004)
STOCKS = pd.DataFrame(
    [('TAJGVK', 'INE586B01026', 'DELISTED'), ('KRISHNAGVK', 'INE586B01026', 'ACTIVE')]
    + [(s, f'INE0000010{i:02d}', 'ACTIVE') for i, s in enumerate(OTHERS)], columns=['symbol', 'isin', 'status'])
ISINS = pd.DataFrame([('TAJGVK', 'INE586B01026', DAYS[RENAME - 1]), ('KRISHNAGVK', 'INE586B01026', DAYS[-1])],
                     columns=['symbol', 'isin', 'last_seen'])


def _ohlcv():
    return pd.concat([_bars('TAJGVK', TAJ[:RENAME], DAYS[:RENAME]), _bars('KRISHNAGVK', TAJ, DAYS)]
                     + [_bars(s, _walk(10 + i), DAYS) for i, s in enumerate(OTHERS)], ignore_index=True)


def _delivery():
    parts = [('TAJGVK', DAYS[:RENAME], 70.0), ('KRISHNAGVK', DAYS[RENAME:], 71.0)]
    return pd.concat([pd.DataFrame({'symbol': s, 'date': d, 'deliv_pct': v, 'deliv_qty': 1, 'num_trades': 1,
                                    'turnover_lacs': 1.0}) for s, d, v in parts], ignore_index=True)


def _read_df(sql, params=()):
    if 'FROM stock_ohlcv' in sql:
        return _ohlcv()
    if 'DISTINCT symbol FROM nse_universe_history' in sql:
        return pd.DataFrame({'symbol': ['TAJGVK', 'KRISHNAGVK'] + OTHERS})
    if 'deliv_pct' in sql:
        return _delivery()
    if 'bool_and' in sql:
        return pd.DataFrame({'symbol': []})
    if 'FROM nse_symbol_isin' in sql:
        return ISINS.copy()
    if 'isin, status FROM nse_stocks' in sql:
        return STOCKS.copy()
    raise RuntimeError(f'table not in this test: {sql[:60]}')


@pytest.fixture
def no_fill(monkeypatch):
    import backtester
    asked = []
    monkeypatch.setattr(backtester, 'connect', lambda: type('C', (), {'close': lambda self: None})())
    monkeypatch.setattr(backtester.Backtester, 'load_bhavcopy_adjusted',
                        lambda self, symbols, start, end: asked.extend(symbols) or pd.DataFrame())
    return asked


@pytest.fixture
def panel(monkeypatch, no_fill):
    monkeypatch.setattr(fb, 'read_df', _read_df)
    return fb.load_price_panel(DAYS[0], DAYS[-1], 1e7)


def test_factor_panel_holds_a_renamed_company_once(panel, no_fill):
    assert 'TAJGVK' not in set(panel['symbol'])
    assert (panel['symbol'] == 'KRISHNAGVK').sum() == len(DAYS)
    assert 'TAJGVK' not in no_fill      # and the survivorship fill is not asked to bring it back


def test_a_rename_is_not_booked_as_a_total_loss(panel):
    r = fb.run_backtest(panel, 'momentum_21d', 21, 3)
    assert r['missing_exits'] == 0
    assert min(r['_periods_df']['gross_pct']) > -30


def test_delivery_history_follows_the_company_to_its_new_ticker(panel):
    d = panel[panel['symbol'] == 'KRISHNAGVK'].set_index('date')['deliv_pct']
    assert d[DAYS[RENAME - 1]] == 70.0 and d[DAYS[RENAME]] == 71.0


def test_breakout_training_bars_hold_a_renamed_company_once(monkeypatch, no_fill):
    monkeypatch.setattr(bc, 'read_df', _read_df)
    monkeypatch.setattr(bc, 'logical_trading_date', lambda: DAYS[-1])
    out = bc._load_ohlcv(DAYS[0])
    assert 'TAJGVK' not in set(out['symbol']) and 'TAJGVK' not in no_fill
    assert (out['symbol'] == 'KRISHNAGVK').sum() == len(DAYS)


def test_movement_training_bars_hold_a_renamed_company_once(monkeypatch):
    monkeypatch.setattr(mp, 'read_df', _read_df)
    out = mp._load_ohlcv(DAYS[0])
    assert 'TAJGVK' not in set(out['symbol'])
    assert (out['symbol'] == 'KRISHNAGVK').sum() == len(DAYS)


def test_a_ticker_reused_by_another_company_keeps_its_own_bars():
    # TATAMOTORS: its first ISIN went to TMPV, and the ticker now belongs to the demerged company.
    first, second = _walk(3), _walk(4)
    bars = pd.concat([_bars('TMPV', first, DAYS), _bars('TATAMOTORS', first[:RENAME], DAYS[:RENAME]),
                      _bars('TATAMOTORS', second[RENAME:] * 3, DAYS[RENAME:])], ignore_index=True)
    isins = pd.DataFrame([('TATAMOTORS', 'INE1', DAYS[RENAME - 1]), ('TMPV', 'INE1', DAYS[-1]),
                          ('TATAMOTORS', 'INE2', DAYS[-1])], columns=['symbol', 'isin', 'last_seen'])
    stocks = pd.DataFrame([('TMPV', 'INE1', 'ACTIVE'), ('TATAMOTORS', 'INE2', 'ACTIVE')],
                          columns=['symbol', 'isin', 'status'])
    out, _ = rs.drop_renamed_duplicates(bars, lambda sql, p=(): isins if 'symbol_isin' in sql else stocks)
    assert list(out.loc[out['symbol'] == 'TATAMOTORS', 'date']) == list(DAYS[RENAME:])
    assert (out['symbol'] == 'TMPV').sum() == len(DAYS)


def test_a_history_on_another_price_scale_is_kept():
    bars = pd.concat([_bars('TAJGVK', TAJ[:RENAME] * 1.78, DAYS[:RENAME]), _bars('KRISHNAGVK', TAJ, DAYS)],
                     ignore_index=True)
    out, plan = rs.drop_renamed_duplicates(bars, _read_df)
    assert len(out) == len(bars) and plan == {}


def test_missing_isin_table_leaves_the_panel_untouched():
    def boom(*a, **k):
        raise Exception('relation "nse_symbol_isin" does not exist')
    bars = _bars('TCS', TAJ, DAYS)
    out, plan = rs.drop_renamed_duplicates(bars, boom)
    assert len(out) == len(bars) and plan == {}


def test_event_rows_keep_every_filing_of_a_day():
    ev = pd.DataFrame({'symbol': ['TAJGVK', 'TAJGVK', 'KRISHNAGVK'], 'date_iso': [DAYS[5]] * 3, 'val': [1, 2, 3]})
    out = rs.carry_to_new_symbol(ev, {'TAJGVK': {'new': 'KRISHNAGVK', 'upto': rs.NEVER}}, 'date_iso', unique=False)
    assert set(out['symbol']) == {'KRISHNAGVK'} and sorted(out['val']) == [1, 2, 3]


def test_a_retired_spelling_the_exchange_never_listed_is_dropped():
    # LARSEN: a vendor's dividend-adjusted copy of LT, 0.967% apart, so no bar-by-bar match can prove it.
    bars = pd.concat([_bars('LT', TAJ, DAYS), _bars('LARSEN', TAJ * 0.99, DAYS), _bars('GONE', _walk(5), DAYS),
                      _bars('NIFTY50', _walk(6), DAYS)], ignore_index=True)
    isins = pd.DataFrame([('LT', 'INE018A01030', DAYS[-1]), ('GONE', 'INE999A01011', DAYS[50])],
                         columns=['symbol', 'isin', 'last_seen'])
    stocks = pd.DataFrame([('LT', 'INE018A01030', 'ACTIVE'), ('LARSEN', 'INE018A01030', 'INACTIVE'),
                           ('GONE', 'INE999A01011', 'DELISTED'), ('NIFTY50', None, 'INACTIVE')],
                          columns=['symbol', 'isin', 'status'])
    out, _ = rs.drop_renamed_duplicates(bars, lambda sql, p=(): isins if 'symbol_isin' in sql else stocks)
    assert set(out['symbol']) == {'LT', 'GONE', 'NIFTY50'}
