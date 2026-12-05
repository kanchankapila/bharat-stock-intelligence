"""
Tests for market_breadth — market internals computed from our own stock_ohlcv universe.
Pure-function coverage of compute_breadth (no DB). Windows are parameterised so the
fixtures stay tiny (real defaults are 200/20/252 trading days).
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import market_breadth
from market_breadth import compute_breadth


def _wide(rows: dict, dates) -> pd.DataFrame:
    """rows = {symbol: [closes...]} → dates×symbols wide frame."""
    return pd.DataFrame(rows, index=list(dates))


class TestComputeBreadth:
    def test_pct_above_200dma_fraction(self):
        # 5 symbols, 4 days, sma_window=3. On the last day 3 of 5 sit above their 3-day SMA.
        dates = ["d0", "d1", "d2", "d3"]
        rows = {
            "A": [1, 2, 3, 4],   # close 4 > SMA(2,3,4)=3   above
            "B": [1, 2, 3, 5],   # close 5 > SMA(2,3,5)=3.3 above
            "C": [1, 2, 3, 6],   # close 6 > SMA(2,3,6)=3.6 above
            "D": [6, 5, 4, 2],   # close 2 < SMA(5,4,2)=3.6 below
            "E": [6, 5, 4, 1],   # close 1 < SMA(5,4,1)=3.3 below
        }
        out = compute_breadth(_wide(rows, dates), sma_window=3, high_window=2,
                              hl_window=3, min_universe=3)
        assert out.loc["d3", "pct_above_200dma"] == pytest.approx(3 / 5)

    def test_adv_decline_ratio(self):
        # On d3, 4 symbols advance vs prior close, 1 declines → ratio 4/(4+1).
        dates = ["d0", "d1", "d2", "d3"]
        rows = {
            "A": [1, 1, 1, 2],   # +1 advance
            "B": [1, 1, 1, 2],   # +1 advance
            "C": [1, 1, 1, 2],   # +1 advance
            "D": [1, 1, 1, 2],   # +1 advance
            "E": [5, 5, 5, 4],   # -1 decline
        }
        out = compute_breadth(_wide(rows, dates), sma_window=2, high_window=2,
                              hl_window=2, min_universe=3)
        assert out.loc["d3", "adv_decline_ratio"] == pytest.approx(4 / 5)

    def test_pct_at_20d_high(self):
        # high_window=2. On d3 a symbol whose close is the max of the last 2 days is "at high".
        dates = ["d0", "d1", "d2", "d3"]
        rows = {
            "A": [1, 2, 3, 9],   # 9 == rolling-2 max  at-high
            "B": [1, 2, 3, 9],   # at-high
            "C": [9, 8, 7, 6],   # 6 < max(7,6)=7      not at-high
            "D": [9, 8, 7, 6],   # not at-high
            "E": [9, 8, 7, 6],   # not at-high
        }
        out = compute_breadth(_wide(rows, dates), sma_window=2, high_window=2,
                              hl_window=2, min_universe=3)
        assert out.loc["d3", "pct_at_20d_high"] == pytest.approx(2 / 5)

    def test_net_highs_lows_signed_and_bounded(self):
        # hl_window=3. On the last day: 2 names at a fresh 3-day high, 1 at a fresh low.
        dates = ["d0", "d1", "d2", "d3"]
        rows = {
            "A": [1, 2, 3, 4],   # 4 == max(2,3,4)  new high
            "B": [1, 2, 3, 4],   # new high
            "C": [4, 3, 2, 1],   # 1 == min(3,2,1)  new low
            "D": [2, 2, 2, 2],   # flat: 2 == both max and min → counts as both, nets 0
            "E": [2, 2, 2, 2],   # flat
        }
        out = compute_breadth(_wide(rows, dates), sma_window=2, high_window=2,
                              hl_window=3, min_universe=3)
        val = out.loc["d3", "net_highs_lows"]
        # highs: A,B,D,E (D/E flat hit max) = 4 ; lows: C,D,E = 3 ; net = (4-3)/5
        assert -1.0 <= val <= 1.0
        assert val == pytest.approx((4 - 3) / 5)

    def test_thin_universe_is_dropped(self):
        # Universe of 2 < min_universe=3 → that day's breadth is NaN (too thin to be meaningful).
        dates = ["d0", "d1", "d2", "d3"]
        rows = {"A": [1, 2, 3, 4], "B": [4, 3, 2, 1]}
        out = compute_breadth(_wide(rows, dates), sma_window=2, high_window=2,
                              hl_window=2, min_universe=3)
        assert out.loc["d3"].isna().all()

    def test_empty_input(self):
        out = compute_breadth(pd.DataFrame(), sma_window=3, high_window=2,
                              hl_window=3, min_universe=3)
        assert out.empty
        assert list(out.columns) == [
            "pct_above_200dma", "adv_decline_ratio", "pct_at_20d_high", "net_highs_lows",
        ]

    def test_output_columns_and_index(self):
        dates = ["d0", "d1", "d2", "d3", "d4"]
        rng = np.random.default_rng(0)
        rows = {f"S{i}": list(100 + rng.standard_normal(5).cumsum()) for i in range(6)}
        out = compute_breadth(_wide(rows, dates), sma_window=2, high_window=2,
                              hl_window=3, min_universe=3)
        assert list(out.columns) == [
            "pct_above_200dma", "adv_decline_ratio", "pct_at_20d_high", "net_highs_lows",
        ]
        assert out.index.name == "date"


def test_run_skips_a_thin_date_without_being_told_its_date(monkeypatch):
    # AF-20261129-03: 2026-02-01 had 322 names against ~2,250, and a fixed date list missed it.
    names = [f"S{i}" for i in range(100)]
    rows = [(d, s, 100.0 + k) for k, d in enumerate(["2026-01-29", "2026-01-30"]) for s in names]
    rows += [("2026-02-01", s, 200.0) for s in names[:22]]    # thin capture, still above MIN_UNIVERSE
    rows += [("2026-02-02", s, 110.0) for s in names]
    written = []
    monkeypatch.setattr(market_breadth, "read_df",
                        lambda *a, **k: pd.DataFrame(rows, columns=["date", "symbol", "close"]))
    monkeypatch.setattr(market_breadth, "executemany", lambda sql, r: written.extend(r) or len(r))

    market_breadth.run()

    by_date = {r[0]: r for r in written}
    assert "2026-02-01" not in by_date
    assert by_date["2026-02-02"][2] == pytest.approx(1.0)     # every name advanced against 01-30


def test_top_up_keeps_a_stored_value_it_cannot_recompute(monkeypatch):
    # AF-20261129-03: `--days 420` wrote NULL over older rows inside its own warm-up window.
    from pg_test_support import pg_memory_conn
    conn = pg_memory_conn()
    conn.execute("""CREATE TABLE market_breadth (date TEXT PRIMARY KEY, pct_above_200dma REAL,
                    adv_decline_ratio REAL, pct_at_20d_high REAL, net_highs_lows REAL, computed_at TEXT)""")
    conn.execute("INSERT INTO market_breadth VALUES ('2026-01-30', 0.25, 0.9, 0.5, -0.25, 'old')")
    names = [f"S{i}" for i in range(25)]
    rows = [(d, s, 100.0 + k) for k, d in enumerate(["2026-01-29", "2026-01-30"]) for s in names]
    monkeypatch.setattr(market_breadth, "read_df",
                        lambda *a, **k: pd.DataFrame(rows, columns=["date", "symbol", "close"]))

    def _executemany(sql, r):
        for row in r:
            conn.execute(sql, row)
        return len(r)
    monkeypatch.setattr(market_breadth, "executemany", _executemany)

    market_breadth.run(days=420)

    got = conn.execute("SELECT * FROM market_breadth WHERE date = '2026-01-30'").fetchone()
    assert got["pct_above_200dma"] == pytest.approx(0.25)     # 2 bars cannot recompute a 200-day average
    assert got["net_highs_lows"] == pytest.approx(-0.25)
    assert got["adv_decline_ratio"] == pytest.approx(1.0)     # a value it can compute still replaces
