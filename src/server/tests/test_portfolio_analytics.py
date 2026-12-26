"""AF-20261227-06: the portfolio Sharpe used its own 7% risk-free rate, read quarantined bars,
and crashed when one holding had no price history (weights no longer matched the columns)."""
import contextlib
import os
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend-python"))
pa = pytest.importorskip("app.portfolio_analytics")


def test_shared_rate_clean_bars_and_a_holding_without_history(monkeypatch):
    dates = pd.bdate_range("2026-01-01", periods=60).strftime("%Y-%m-%d")
    rets = np.where(np.arange(60) % 2, 0.012, -0.008)
    closes = 100 * np.cumprod(1 + rets)
    queries = []

    def read_sql(query, conn, params):
        queries.append(str(query))
        rows = [] if params["sym"] == "NEWLISTING" else list(zip(dates, closes))
        return pd.DataFrame(rows, columns=["date", "close"])

    monkeypatch.setattr(pa.pd, "read_sql", read_sql)
    monkeypatch.setattr(pa, "get_engine", lambda: SimpleNamespace(connect=contextlib.nullcontext))
    monkeypatch.setattr(pa, "get_nifty50_data", lambda *a: pd.DataFrame())
    monkeypatch.setattr(pa, "get_risk_free_annual", lambda: 0.03)

    out = pa.analyze_portfolio(pa.PortfolioRequest(symbols=["AAA", "NEWLISTING"], weights=[0.5, 0.5]))
    r = pd.Series(closes).pct_change().dropna()
    assert out["sharpe_ratio"] == pytest.approx((r.mean() * 252 - 0.03) / (r.std() * 252 ** 0.5), abs=0.01)
    assert out["excluded_symbols"] == ["NEWLISTING"]
    assert all("is_suspect" in q for q in queries)
