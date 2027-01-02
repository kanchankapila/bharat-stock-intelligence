"""AF-20260929-10: the website's sector labels were copied once by hand, so every later stock stayed unknown."""
import datetime as dt

import psycopg

from bharat_alpha.pipeline import daily

D = dt.date(2027, 1, 4)


class _NoClose:
    def __init__(self, conn):
        self._c = conn

    def __enter__(self):
        return self._c

    def __exit__(self, *a):
        return False


def _instrument(conn, symbol, sector, last_seen):
    iid = conn.execute("INSERT INTO alpha.instrument(sector, first_seen, last_seen) VALUES (%s,%s,%s) RETURNING instrument_id",
                       (sector, last_seen, last_seen)).fetchone()[0]
    conn.execute("INSERT INTO alpha.symbol_history(symbol, instrument_id, valid_from) VALUES (%s,%s,%s)", (symbol, iid, last_seen))
    return iid


def test_new_stock_gets_the_website_sector_and_nse_labels_stay(conn, monkeypatch):
    new, labelled, unknown, gone = (_instrument(conn, *a) for a in (
        ("NEWCO", None, D), ("BANKCO", "Financial Services", D), ("MYSTERY", None, D), ("OLDCO", None, dt.date(2025, 1, 1))))
    conn.execute("CREATE TEMP TABLE nse_stocks (symbol text, sector text)")
    conn.execute("INSERT INTO nse_stocks VALUES ('NEWCO','Healthcare'),('BANKCO','Energy'),('MYSTERY','Unknown')")
    monkeypatch.setattr(daily, "website_dsn", lambda: "x")
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: _NoClose(conn))
    out = daily.step_sectors(conn, D)
    got = dict(conn.execute("SELECT instrument_id, sector FROM alpha.instrument").fetchall())
    assert got[new] == "Healthcare" and got[labelled] == "Financial Services" and got[unknown] is None
    assert out["filled"] == 1
    assert out["current_without_sector"] == 1          # MYSTERY; a stock no longer traded is not a gap


def test_website_dsn_changes_only_the_database_name(monkeypatch):
    for own, want in (("postgresql://u:bharat_alpha@h:5433/bharat_alpha?a=1", "postgresql://u:bharat_alpha@h:5433/bharat_intel?a=1"),
                      ("postgresql://u@h/bqa_test_1", None)):
        monkeypatch.setattr(daily, "get_settings", lambda own=own: type("S", (), {"database_url": own})())
        assert daily.website_dsn() == want
