"""AF-20261224-90: nse_stocks.fno_eligible was only ever set, never cleared. Throwaway schema only."""
import datetime as dt

import db_compat
import pytest
import sync_nt_fno_symbols as snf


@pytest.fixture
def stocks(pg_db_conn, monkeypatch):
    conn = pg_db_conn
    for s, flag in [("STAYS", 1), ("LEFT", 1), ("JOINED", 0), ("NULLFLAG", None), ("NEVER", 0)]:
        conn.execute("INSERT INTO nse_stocks (symbol, name, fno_eligible) VALUES (?, ?, ?)", (s, s, flag))
    conn.commit()
    monkeypatch.setattr(snf, "query_all", lambda sql, p=(): [dict(r) for r in conn.execute(sql, p).fetchall()])
    monkeypatch.setattr(snf, "executemany", lambda sql, rows: [conn.execute(sql, r) for r in rows])
    monkeypatch.setattr(db_compat, "execute", lambda sql, p=(): conn.execute(sql, p))
    monkeypatch.setattr(snf, "sync_index_map", lambda dry_run=False: 0)
    monkeypatch.setattr(snf, "sync_fno_expiries", lambda dry_run=False: 0)
    # NiftyTrader still lists the stock that left and omits the ones that joined.
    monkeypatch.setattr(snf, "_fetch", lambda *a, **k: [{"symbol_name": s, "lot_size": 10} for s in ("STAYS", "LEFT")])
    return conn


def _future(conn, symbol, expiry_in, instrument="STK"):
    today = dt.date.fromisoformat(str(conn.execute("SELECT CURRENT_DATE").fetchone()[0]))
    conn.execute("INSERT INTO stock_futures_eod_history (symbol, trade_date, expiry, instrument, expiry_rank, is_expiry_day, source) "
                 "VALUES (?, ?, ?, ?, 1, FALSE, 'test')",
                 (symbol, today - dt.timedelta(days=3), today + dt.timedelta(days=expiry_in), instrument))


def _flags(conn):
    return {r[0]: r[1] for r in conn.execute("SELECT symbol, fno_eligible FROM nse_stocks").fetchall()}


def test_flag_follows_the_exchange_futures_file_both_ways(stocks, monkeypatch):
    monkeypatch.setattr(snf, "MIN_FNO_MEMBERS", 3, raising=False)
    for s in ("STAYS", "JOINED", "NULLFLAG"):
        _future(stocks, s, 20)
    _future(stocks, "LEFT", -1)             # its last contract has expired
    _future(stocks, "NEVER", 20, "IDX")     # an index row is not a stock future
    snf.sync()
    assert _flags(stocks) == {"STAYS": 1, "LEFT": 0, "JOINED": 1, "NULLFLAG": 1, "NEVER": 0}


def test_a_thin_futures_file_clears_nothing(stocks):
    _future(stocks, "STAYS", 20)
    before = _flags(stocks)
    snf.sync()
    assert _flags(stocks) == before


def test_dry_run_writes_nothing(stocks, monkeypatch):
    monkeypatch.setattr(snf, "MIN_FNO_MEMBERS", 1, raising=False)
    _future(stocks, "JOINED", 20)
    before = _flags(stocks)
    snf.sync(dry_run=True)
    assert _flags(stocks) == before
