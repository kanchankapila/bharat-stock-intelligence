"""AF-20261227-01: risk_metrics_engine and multi_factor_scorer run after quantScoringService and
must not re-stamp a row it did not write, nor compute risk on quarantined bars."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def _seed(conn):
    days = pd.bdate_range(end='2026-12-24', periods=130)
    rng = np.random.default_rng(1)
    nifty = 100 * np.cumprod(1 + rng.normal(0, 0.01, 130))
    stock = 100 * np.cumprod(1 + rng.normal(0, 0.02, 130))
    rows = []
    for i, d in enumerate(days):
        rows += [('NIFTY50', d.date(), float(nifty[i]), 0), ('CLEAN', d.date(), float(stock[i]), 0),
                 ('GHOST', d.date(), float(stock[i]), 0)]
    rows += [('GHOST', d, 5000.0, 1) for d in ('2026-11-14', '2026-11-28')]  # quarantined weekend prints
    conn.executemany("INSERT INTO stock_ohlcv (symbol, date, close, is_suspect) VALUES (?,?,?,?)", rows)
    conn.execute("INSERT INTO quant_scores (symbol, last_computed, return_12m, ohlcv_days) "
                 "VALUES ('CLEAN', '2026-08-24', 5, 250), ('GHOST', '2026-08-24', 9, 250)")
    conn.commit()


def _stamps(conn):
    conn.rollback()
    return {r[0] for r in conn.execute("SELECT last_computed::date::text FROM quant_scores").fetchall()}


def test_risk_metrics_ignores_suspect_bars_and_keeps_the_row_stamp(pg_db_conn, monkeypatch):
    import risk_metrics_engine as rme
    monkeypatch.setattr(rme, 'logical_trading_date', lambda: '2026-12-24')
    _seed(pg_db_conn)
    assert rme.run()['processed'] == 2
    assert _stamps(pg_db_conn) == {'2026-08-24'}
    rows = {r[0]: r for r in pg_db_conn.execute(
        "SELECT symbol, var_95, sortino_ratio, beta_6m FROM quant_scores").fetchall()}
    assert rows['CLEAN'][1] is not None
    assert list(rows['GHOST'])[1:] == pytest.approx(list(rows['CLEAN'])[1:])


def test_multi_factor_scorer_keeps_the_row_stamp(pg_db_conn, monkeypatch):
    import multi_factor_scorer as mfs
    monkeypatch.setattr(mfs, 'logical_trading_date', lambda: '2026-12-24')
    pg_db_conn.execute("INSERT INTO quant_scores (symbol, last_computed, return_12m, ohlcv_days) "
                       "SELECT 'S' || g, '2026-08-24', g, 250 FROM generate_series(1, 30) g")
    pg_db_conn.commit()
    assert mfs.run()['processed'] == 30
    assert _stamps(pg_db_conn) == {'2026-08-24'}
    assert pg_db_conn.execute("SELECT count(mf_composite_score) FROM quant_scores").fetchone()[0] == 30
