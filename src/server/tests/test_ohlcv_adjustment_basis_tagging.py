"""Regression tests for Finding #6 (2026-07-28 full-stack audit): mc_ohlcv_backfill.py
writes SPLIT-ONLY adjusted stock_ohlcv rows; backfill_ohlcv.py's yfinance leg (auto_adjust=
True until 2026-12-21) wrote SPLIT+DIVIDEND adjusted rows for the same table -- live-verified (ITC.NS,
2026-07-30) that yfinance's dividend component alone shifts a 90-day-old bar by ~2.65%, a
real discontinuity wherever the two writers' date ranges meet. Every row-producing path in
both files now tags its rows with which basis wrote them (adjustment_basis column) so
downstream consumers can detect/correct a straddling return window -- this test only proves
the tagging itself is correct and consistent per code path; it does not (and does not
attempt to) validate the underlying price-adjustment math.
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pg_test_support import pg_memory_conn  # noqa: E402
import backfill_ohlcv as bo


class TestExtractRecordsTagging:
    def test_yfinance_records_tagged_split_only(self):
        df = pd.DataFrame({
            "Open": [100.0], "High": [105.0], "Low": [99.0], "Close": [102.0], "Volume": [1000],
        }, index=pd.to_datetime(["2026-07-29"]))
        df.index.name = "Date"
        records = bo._extract_records("TCS", df)
        assert len(records) == 1
        assert records[0][-1] == "split_only"
        assert len(records[0]) == 8  # symbol, date, o, h, l, c, v, adjustment_basis

    def test_empty_dataframe_returns_no_records(self):
        assert bo._extract_records("TCS", pd.DataFrame()) == []


def _fake_yahoo(tickers, **kw):
    """yfinance's contract, checked live 2026-12-21 on RELIANCE.NS across its June 2026 dividend: `auto_adjust=True` (the
    library default) scales every bar before the ex-date down by the dividend; False returns the exchange price."""
    k = 1297.70 / 1303.70 if kw.get("auto_adjust", True) else 1.0
    df = pd.DataFrame({c: [1303.70 * k, 1291.00] for c in ("Open", "High", "Low", "Close")} | {"Volume": [1000, 1000]},
                      index=pd.DatetimeIndex(["2026-06-04", "2026-06-05"], name="Date"))
    names = [tickers] if isinstance(tickers, str) else tickers
    return pd.concat({t: df for t in names}, axis=1) if len(names) > 1 else df


class TestStoredPriceIsTheExchangePrice:
    """AF-20261221-10: 1,056 names stepped down by 1.07% on average on 2025-05-12 because these writers stored
    dividend-adjusted closes beside split-only ones. Asserts the value stored, not the argument passed."""

    def _conn(self):
        con = pg_memory_conn()
        con.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, "
                    "volume BIGINT, adjustment_basis TEXT, is_suspect INTEGER DEFAULT 0, suspect_reason TEXT, PRIMARY KEY (symbol, date))")
        con.commit()
        return con

    def _check(self, con, sym):
        rows = con.execute("SELECT close, adjustment_basis FROM stock_ohlcv WHERE symbol = ? AND date = '2026-06-04'", (sym,)).fetchall()
        assert len(rows) == 1
        assert abs(float(rows[0][0]) - 1303.70) < 0.01, "a dividend-adjusted close was stored"
        assert rows[0][1] == "split_only"

    def test_screener_backfill(self, monkeypatch):
        import screener_ohlcv_backfill as sob
        con = self._conn()
        monkeypatch.setattr(sob.yf, "download", _fake_yahoo)
        monkeypatch.setattr(sob, "filter_stock_ohlcv_records", lambda r, c: (r, {}))
        assert sob.fetch_and_store(con, ["RELIANCE", "TCS"]) == 4
        self._check(con, "RELIANCE")

    def test_single_ticker_retry(self, monkeypatch):
        monkeypatch.setattr(bo.yf, "download", _fake_yahoo)
        recs = bo._extract_records("RELIANCE", bo._try_download("RELIANCE"))
        assert abs(recs[0][5] - 1303.70) < 0.01 and recs[0][-1] == "split_only"

    def test_no_stock_ohlcv_writer_asks_yahoo_for_dividend_adjusted_prices(self):
        import re
        here = os.path.join(os.path.dirname(__file__), "..")
        for name in ("backfill_ohlcv.py", "screener_ohlcv_backfill.py"):
            code = re.sub(r"#.*", "", open(os.path.join(here, name), encoding="utf-8").read())
            calls = re.findall(r"yf\.download\((?:[^()]|\([^()]*\))*\)", code)
            assert calls, name
            assert all("auto_adjust=False" in c for c in calls), (name, calls)


class TestMcOhlcvBackfillTagging:
    def test_ensure_adjustment_basis_column_is_idempotent(self):
        import sqlite3
        con = pg_memory_conn()
        con.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER)")
        con.commit()

        import mc_ohlcv_backfill as mob
        # First call adds the column
        mob.ensure_adjustment_basis_column(con)
        cols = [r[1] for r in con.execute("PRAGMA table_info(stock_ohlcv)").fetchall()]
        assert "adjustment_basis" in cols
        # Second call must not raise (already exists)
        mob.ensure_adjustment_basis_column(con)


def test_listed_names_are_asked_for_under_their_own_yahoo_ticker():
    """AF-20261225-08: FSN.NS, ONE97.NS and SURYODAYBNK.NS do not exist on Yahoo (read live 2026-12-25)."""
    from backfill_ohlcv import YAHOO_SYMBOL_MAP
    assert {s: YAHOO_SYMBOL_MAP.get(s, s) for s in ("NYKAA", "PAYTM", "SURYODAY")} == {
        "NYKAA": "NYKAA", "PAYTM": "PAYTM", "SURYODAY": "SURYODAY"}
