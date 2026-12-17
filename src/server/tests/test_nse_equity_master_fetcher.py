import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nse_equity_master_fetcher as master


def test_parsers_use_official_identifier_fields_not_name_heuristics(monkeypatch):
    monkeypatch.setattr(master, "MIN_EQUITY_ROWS", 1)
    monkeypatch.setattr(master, "MIN_ETF_ROWS", 1)
    equities = master.parse_equity_master(
        "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, ISIN NUMBER\n"
        "REALCO,Real Company Limited, EQ,01-JAN-2020, INE000A01001\n"
    )
    etfs = master.parse_etf_master(
        "Symbol,SecurityName,ISINNumber\nFUNDX,Index Tracker,INF000A01001\n"
    )
    assert equities[0]["symbol"] == "REALCO"
    assert equities[0]["listing_date"] == "2020-01-01"
    assert etfs[0]["symbol"] == "FUNDX"


def test_partial_master_is_rejected_before_reconciliation():
    with pytest.raises(ValueError, match="incomplete"):
        master.parse_equity_master("SYMBOL,NAME OF COMPANY\nONE,One Ltd\n")


def test_reconcile_admits_mature_equity_and_deactivates_alias_and_etf(pg_conn):
    pg_conn.execute("""
        CREATE TABLE nse_stocks (
          symbol TEXT PRIMARY KEY, name TEXT NOT NULL, isin TEXT, listing_date DATE,
          exchange TEXT, status TEXT, instrument_type TEXT,
          exchange_master_updated_at TIMESTAMPTZ, admission_sessions BIGINT,
          admission_reason TEXT, last_updated TIMESTAMPTZ
        )
    """)
    pg_conn.execute("""
        CREATE TABLE nse_universe_history (
          date DATE NOT NULL, symbol TEXT NOT NULL, series TEXT NOT NULL, close DOUBLE PRECISION,
          PRIMARY KEY(date,symbol,series)
        )
    """)
    old = (date(2026, 10, 15) - timedelta(days=80))
    pg_conn.execute(
        "INSERT INTO nse_stocks(symbol,name,status,instrument_type) VALUES "
        "('OLDALIAS','Old Alias','ACTIVE','equity'),('FUNDX','Fund','ACTIVE','equity'),"
        "('YOUNG','Young Company','ACTIVE','equity')"
    )
    for i in range(60):
        d = old + timedelta(days=i)
        pg_conn.execute(
            "INSERT INTO nse_universe_history(date,symbol,series,close) VALUES (?, 'NEWCO', 'EQ', 100)",
            (d,),
        )
    # Make the table's latest session current and NEWCO recent; 59-session YOUNG stays out.
    latest = date(2026, 10, 15)
    pg_conn.execute(
        "INSERT INTO nse_universe_history(date,symbol,series,close) VALUES (?, 'NEWCO', 'EQ', 101)",
        (latest,),
    )
    for i in range(59):
        pg_conn.execute(
            "INSERT INTO nse_universe_history(date,symbol,series,close) VALUES (?, 'YOUNG', 'EQ', 10)",
            (latest - timedelta(days=i),),
        )
    equities = [
        {"symbol": "NEWCO", "name": "New Company", "isin": "INE000A01001",
         "series": "EQ", "listing_date": "2020-01-01"},
        {"symbol": "YOUNG", "name": "Young Company", "isin": "INE000A01002",
         "series": "EQ", "listing_date": "2026-08-01"},
    ]
    equities.extend(
        {"symbol": f"DUMMY{i:04d}", "name": f"Dummy {i}", "isin": f"INE{i:09d}",
         "series": "EQ", "listing_date": "2020-01-01"}
        for i in range(master.MIN_EQUITY_ROWS - len(equities))
    )
    etfs = [
        {"symbol": "FUNDX", "name": "Index Tracker", "isin": "INF000A01001"}
    ]
    etfs.extend(
        {"symbol": f"ETF{i:04d}", "name": f"ETF {i}", "isin": f"INF{i:09d}"}
        for i in range(master.MIN_ETF_ROWS - len(etfs))
    )

    result = master.reconcile_master(pg_conn, equities, etfs)
    states = dict(pg_conn.execute(
        "SELECT symbol,status FROM nse_stocks WHERE symbol IN ('NEWCO','YOUNG','OLDALIAS','FUNDX')"
    ).fetchall())
    assert states == {"NEWCO": "ACTIVE", "YOUNG": "INACTIVE",
                      "OLDALIAS": "INACTIVE", "FUNDX": "INACTIVE"}
    assert result["eligible_snapshot"] == 1
    assert pg_conn.execute("SELECT instrument_type FROM nse_stocks WHERE symbol='FUNDX'").fetchone()[0] == "etf"


def test_checked_in_schema_uses_lossless_bhavcopy_types():
    schema = (os.path.join(os.path.dirname(__file__), "..", "..", "..", "db", "schema.postgres.sql"))
    text = open(schema, encoding="utf-8").read()
    block = text.split('CREATE TABLE IF NOT EXISTS "nse_universe_history"', 1)[1].split(");", 1)[0]
    for col in ("volume", "num_trades", "deliv_qty"):
        assert f'"{col}" BIGINT' in block
    for col in ("open", "high", "low", "close", "avg_price", "turnover_lacs", "deliv_pct"):
        assert f'"{col}" DOUBLE PRECISION' in block



def test_symbol_change_parser_follows_chains_and_skips_old_changes():
    text = ("NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE\n"
            "Alpha Ltd,AAA,BBB,01-MAR-2026\n"
            "Alpha Ltd,BBB,CCC,01-OCT-2026\n"
            "Old Ltd,OLD1,NEW1,01-JAN-2010\n"
            "Same Ltd,SAME,SAME,01-OCT-2026\n")
    got = master.parse_symbol_changes(text, since=date(2024, 1, 1))
    assert got == {"CCC": ["BBB", "AAA"]}   # only the current symbol, with every predecessor


def test_rename_keeps_its_admission_history(pg_conn):
    """AF-20261120-07: ICICIPRULI -> ICICILIFE (2026-10-23) restarted the 60-session count, so
    ICICI Prudential Life fell out of nse_stocks and every ACTIVE read for weeks."""
    pg_conn.execute("""
        CREATE TABLE nse_stocks (
          symbol TEXT PRIMARY KEY, name TEXT NOT NULL, isin TEXT, listing_date DATE,
          exchange TEXT, status TEXT, instrument_type TEXT,
          exchange_master_updated_at TIMESTAMPTZ, admission_sessions BIGINT,
          admission_reason TEXT, last_updated TIMESTAMPTZ
        )
    """)
    pg_conn.execute("""
        CREATE TABLE nse_universe_history (
          date DATE NOT NULL, symbol TEXT NOT NULL, series TEXT NOT NULL, close DOUBLE PRECISION,
          PRIMARY KEY(date,symbol,series)
        )
    """)
    latest = date(2026, 11, 19)
    for i in range(70):
        sym = "RENAMED" if i < 20 else "OLDSYM"
        pg_conn.execute("INSERT INTO nse_universe_history(date,symbol,series,close) VALUES (?, ?, 'EQ', 50)",
                        (latest - timedelta(days=i), sym))
    equities = [{"symbol": "RENAMED", "name": "Renamed Ltd", "isin": "INE000A01009",
                 "series": "EQ", "listing_date": "2015-01-01"}]
    equities.extend({"symbol": f"DUMMY{i:04d}", "name": f"Dummy {i}", "isin": f"INE{i:09d}",
                     "series": "EQ", "listing_date": "2020-01-01"} for i in range(master.MIN_EQUITY_ROWS - 1))
    etfs = [{"symbol": f"ETF{i:04d}", "name": f"ETF {i}", "isin": f"INF{i:09d}"} for i in range(master.MIN_ETF_ROWS)]

    master.reconcile_master(pg_conn, equities, etfs)
    assert pg_conn.execute("SELECT count(*) FROM nse_stocks WHERE symbol='RENAMED'").fetchone()[0] == 0

    master.reconcile_master(pg_conn, equities, etfs, predecessors={"RENAMED": ["OLDSYM"]})
    row = pg_conn.execute("SELECT status, admission_sessions FROM nse_stocks WHERE symbol='RENAMED'").fetchone()
    assert tuple(row) == ("ACTIVE", 70)


def test_unreadable_symbol_change_file_still_updates_master_but_fails_the_step(monkeypatch):
    """AF-20261120-07, 2026-12-17: the fallback was silent (exit 0), so a dead symbol-change file
    would restart the 60-session clock on every rename with no alert. The master must still be
    reconciled, then the step must fail so the job digest shows it."""
    import contextlib
    calls = []
    monkeypatch.setattr(master, "fetch_official_masters", lambda: (["E"], ["T"]))

    def boom(*a, **k):
        raise ConnectionError("403")
    monkeypatch.setattr(master, "retry_get", boom)
    monkeypatch.setattr(master, "connect", lambda: contextlib.nullcontext("conn"))
    monkeypatch.setattr(master, "reconcile_master", lambda conn, e, t, p: calls.append(p) or
                        {"eligible_snapshot": 1, "active_after": 1, "inactive_total": 0})
    with pytest.raises(SystemExit) as exc:
        master.main()
    assert calls == [{}]
    assert exc.value.code not in (0, None)
