"""Tests for the asyncio/httpx gap-fill helpers in backfill_ohlcv."""
import asyncio
import sqlite3
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import src.server.backfill_ohlcv as mod
from pg_test_support import pg_memory_conn  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_yf_response(timestamps, opens, highs, lows, closes, volumes):
    """Build a minimal YF v8 chart JSON payload."""
    return {
        "chart": {
            "result": [
                {
                    "timestamp": timestamps,
                    "indicators": {
                        "quote": [
                            {
                                "open": opens,
                                "high": highs,
                                "low": lows,
                                "close": closes,
                                "volume": volumes,
                            }
                        ]
                    },
                }
            ]
        }
    }


class TestGapFillAsync:
    def test_fetch_ohlcv_async_parses_response(self):
        """_fetch_ohlcv_async returns tuples when YF API response is well-formed."""
        # 2024-01-02 00:00:00 UTC → 1704153600
        fake_ts = 1704153600
        payload = _make_yf_response(
            timestamps=[fake_ts],
            opens=[100.0],
            highs=[105.0],
            lows=[99.0],
            closes=[102.5],
            volumes=[1000000],
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = payload

        async def run():
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            return await mod._fetch_ohlcv_async(
                mock_client, "INFY", "INFY.NS", "2024-01-01", "2024-01-31",
                asyncio.Semaphore(1),
            )

        result = asyncio.run(run())

        assert isinstance(result, list)
        assert len(result) == 1
        rec = result[0]
        # 8-tuple: (symbol, date, open, high, low, close, volume, adjustment_basis) --
        # adjustment_basis added 2026-07-30 (Finding #6, full-stack audit): this path reads
        # Yahoo's v8 chart API directly (raw `quote.close`, no split/dividend adjustment),
        # a third distinct basis from this file's other writer (_extract_records, which
        # downloads via yf.download(..., auto_adjust=True)) and from mc_ohlcv_backfill.py
        # (split-only) -- tagged "unadjusted" to keep that honest.
        assert len(rec) == 8
        assert rec[0] == "INFY"
        assert rec[1] == "2024-01-02"
        assert rec[2] == pytest.approx(100.0)
        assert rec[3] == pytest.approx(105.0)
        assert rec[4] == pytest.approx(99.0)
        assert rec[5] == pytest.approx(102.5)
        assert rec[6] == 1000000
        assert rec[7] == "unadjusted"

    def test_fetch_ohlcv_async_handles_404(self):
        """Returns empty list when API returns non-200 status."""
        mock_response = MagicMock()
        mock_response.status_code = 404

        async def run():
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            return await mod._fetch_ohlcv_async(
                mock_client, "INFY", "INFY.NS", "2024-01-01", "2024-01-31",
                asyncio.Semaphore(1),
            )

        result = asyncio.run(run())
        assert result == []

    def test_gap_fill_async_filters_existing(self):
        """_gap_fill_async skips rows that already exist in `existing` dict."""
        fake_ts_jan2 = 1704153600  # 2024-01-02 UTC
        fake_ts_jan3 = 1704240000  # 2024-01-03 UTC
        payload = _make_yf_response(
            timestamps=[fake_ts_jan2, fake_ts_jan3],
            opens=[100.0, 101.0],
            highs=[105.0, 106.0],
            lows=[99.0, 100.0],
            closes=[102.5, 103.5],
            volumes=[1000000, 1100000],
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = payload

        conn = pg_memory_conn()
        conn.execute(
            "CREATE TABLE stock_ohlcv "
            "(symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER, "
            "adjustment_basis TEXT, "
            "PRIMARY KEY (symbol, date))"
        )
        # _upsert -> filter_holiday_records -> _load_holidays reads this. Its `except Exception`
        # hides a missing table on SQLite, but on Postgres the failed SELECT aborts the whole
        # transaction and every later statement fails, so the table has to actually exist.
        conn.execute("CREATE TABLE market_holidays (date TEXT, exchange TEXT)")
        conn.commit()

        existing = {"INFY": {"2024-01-02"}}  # jan2 already present

        async def run():
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            # Patch httpx.AsyncClient to return our mock_client
            with patch("src.server.backfill_ohlcv.httpx.AsyncClient") as MockClient:
                MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_client)
                MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
                return await mod._gap_fill_async(
                    conn,
                    symbols=["INFY"],
                    tickers=["INFY.NS"],
                    existing=existing,
                    cutoff="2024-01-01",
                    today="2024-01-31",
                )

        inserted = asyncio.run(run())

        # Only 2024-01-03 should be inserted (jan2 was in existing)
        assert inserted == 1
        rows = conn.execute(
            "SELECT date FROM stock_ohlcv WHERE symbol='INFY'"
        ).fetchall()
        dates = {r[0] for r in rows}
        assert "2024-01-02" not in dates
        assert "2024-01-03" in dates

        conn.close()

    def test_semaphore_limit(self):
        """Gap-fill concurrency is capped at 20."""
        assert mod._GAP_FILL_CONCURRENCY == 20


def test_canonical_gap_fill_universe_excludes_retired_aliases_and_keeps_indices(pg_conn):
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE)")
    pg_conn.execute("CREATE TABLE nse_stocks (symbol TEXT, status TEXT)")
    pg_conn.executemany(
        "INSERT INTO stock_ohlcv(symbol,date) VALUES (?, '2026-10-19')",
        [("RELIANCE",), ("FSN",), ("ZZTEST",), ("NIFTY50",)],
    )
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('RELIANCE', 'ACTIVE')")
    pg_conn.commit()

    symbols, skipped = mod._canonical_gap_fill_symbols(pg_conn, {"NIFTY50"})

    assert set(symbols) == {"RELIANCE", "NIFTY50"}
    assert skipped == 2


def test_gap_fill_leaves_sessions_the_exchange_file_holds_to_the_official_fill(pg_conn):
    """Yahoo scales bars before a rights issue even with auto_adjust=False (ADANIENT 2025-11-10..14, 3% low)."""
    row = lambda sym, day: (sym, day, 1, 1, 1, 1, 1, "split_only")
    records = [row("ADANIENT", "2025-11-10"), row("ADANIENT", "2025-11-14"), row("SMENAME", "2025-11-14"),
               row("NIFTY50", "2025-11-14")]
    since = __import__("datetime").date(2025, 11, 1)
    assert mod._without_official_bars(pg_conn, records, since) == records            # no exchange table: fail open

    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, close FLOAT8)")
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('ADANIENT','2025-11-14','EQ',2500), "
                    "('SMENAME','2025-11-14','SM',90)")
    pg_conn.commit()
    kept = mod._without_official_bars(pg_conn, records, since)
    assert [(r[0], r[1]) for r in kept] == [("ADANIENT", "2025-11-10"), ("SMENAME", "2025-11-14"), ("NIFTY50", "2025-11-14")]


def test_gap_fill_writes_only_what_the_exchange_file_lacks(pg_conn):
    import datetime as dt

    import pandas as pd
    days = [dt.date.today() - dt.timedelta(days=n) for n in (5, 4)]
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE)")
    pg_conn.execute("INSERT INTO stock_ohlcv VALUES ('ADANIENT', ?)", (days[0] - dt.timedelta(days=9),))
    pg_conn.execute("CREATE TABLE nse_stocks (symbol TEXT, status TEXT)")
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('ADANIENT', 'ACTIVE')")
    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, close FLOAT8)")
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('ADANIENT', ?, 'EQ', 2500)", (days[0],))
    pg_conn.commit()
    yahoo = pd.DataFrame({c: [2425.0, 2430.0] for c in ("Open", "High", "Low", "Close")} | {"Volume": [10, 10]},
                         index=pd.DatetimeIndex([pd.Timestamp(d) for d in days], name="Date"))
    written = []
    with patch.object(mod.yf, "download", return_value=yahoo), patch.object(mod, "_get_index_tickers", return_value={}), \
         patch.object(mod, "_upsert", side_effect=lambda conn, recs: written.extend(recs)), patch.object(mod.time, "sleep"):
        mod.gap_fill(pg_conn, lookback_days=30)
    assert [r[1] for r in written] == [str(days[1])]
