"""Live-datasource test for nse_symbol_isin_fetcher.py (CLAUDE.md "Adding a New Data Source": mandatory per fetcher).

The survivorship fill admits a symbol only when this table says its ISIN is an equity (INE...), so a bhavcopy
that parses into the wrong columns would silently admit funds or reject every equity. This hits the real NSE
archive through the fetcher's own fetch_day(), checks the parsed shape against stocks whose ISIN is public
knowledge, and reads a stored row back.
"""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import nse_symbol_isin_fetcher as f
from live_datasource_helpers import assert_non_empty_response
from pg_test_support import pg_memory_conn

KNOWN_EQUITIES = {"RELIANCE": "INE002A01018", "TCS": "INE467B01029", "INFY": "INE009A01021"}


def _latest_session(lookback: int = 10):
    today = dt.date.today()
    for n in range(lookback):
        d = today - dt.timedelta(days=n)
        if d.weekday() >= 5:
            continue
        rows = f.fetch_day(d)
        if rows:
            return d, rows
    pytest.fail(f"no NSE CM bhavcopy found in the {lookback} days to {today}: the archive route or its shape changed")


@pytest.mark.live_datasource
class TestNseSymbolIsinLiveDataSource:
    def test_real_bhavcopy_parses_into_symbol_isin_series(self):
        _, rows = _latest_session()
        assert_non_empty_response(rows, "fetch_day")
        assert len(rows) > 1500, f"a CM bhavcopy lists thousands of securities, parsed {len(rows)}"
        for sym, isin, _ser in rows[:200]:
            assert sym.isupper() and "://" not in sym and " " not in sym, f"not a ticker: {sym!r}"
            assert len(isin) == 12 and isin[:2] == "IN", f"not an ISIN: {isin!r} for {sym}"
        by_symbol = {}
        for sym, isin, _ser in rows:
            by_symbol.setdefault(sym, set()).add(isin)
        for sym, isin in KNOWN_EQUITIES.items():
            assert isin in by_symbol.get(sym, set()), f"{sym} should carry {isin}, got {by_symbol.get(sym)}"
        assert any(i.startswith("INF") for ids in by_symbol.values() for i in ids), \
            "no fund ISIN (INF...) parsed: the fund drop in factor_backtest would have nothing to drop"

    def test_real_rows_store_and_read_back_ml_usable(self):
        day, rows = _latest_session()
        conn = pg_memory_conn()
        conn.execute("""CREATE TABLE nse_symbol_isin (symbol TEXT NOT NULL, isin TEXT NOT NULL, series TEXT,
            first_seen DATE NOT NULL, last_seen DATE NOT NULL, PRIMARY KEY (symbol, isin))""")
        picked = [r for r in rows if r[0] in KNOWN_EQUITIES]
        assert picked, "none of the known equities were in the parsed bhavcopy"
        f.upsert(conn, picked, day)
        stored = conn.execute(
            "SELECT symbol, isin, series, first_seen::text, last_seen::text FROM nse_symbol_isin ORDER BY symbol").fetchall()
        assert {r[0]: r[1] for r in stored} == {s: KNOWN_EQUITIES[s] for s in {p[0] for p in picked}}
        for _sym, isin, series, first_seen, last_seen in stored:
            assert isin.startswith("INE") and series, f"stored row not usable: {isin!r} {series!r}"
            assert first_seen == last_seen == day.isoformat()
