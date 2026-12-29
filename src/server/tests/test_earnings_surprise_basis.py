"""AF-20261229-17: earnings surprises come from consolidated accounts, one basis per stock."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import earnings_surprise_fetcher as esf  # noqa: E402


def _answers(monkeypatch, by_basis):
    asked = []

    def fake(_session, url):
        basis = url[-1]
        asked.append(basis)
        eps = by_basis[basis]
        if eps in (None, {}):
            return eps
        return {"data": {"list": []}} if "hits-misses" in url else {"data": {"eps": eps}}

    monkeypatch.setattr(esf, "_get", fake)
    return asked


def _year(actual, avg):
    return [{"date": "Mar 2026", "actual": actual, "avg": avg, "high": avg, "low": avg}]


def test_consolidated_wins_and_standalone_is_not_asked(monkeypatch):
    asked = _answers(monkeypatch, {"C": _year("60", "59"), "S": _year("32", "27")})
    basis, rows = esf.fetch_stock(None, "RI")
    assert (basis, rows[0]["eps_actual"], rows[0]["beat_type"]) == ("C", 60.0, "inline")
    assert set(asked) == {"C"}


def test_standalone_only_when_the_vendor_has_no_consolidated_figures(monkeypatch):
    _answers(monkeypatch, {"C": {}, "S": _year("48", "48")})
    assert esf.fetch_stock(None, "HDF01")[0] == "S"


def test_a_failed_request_is_not_read_as_no_consolidated_figures(monkeypatch):
    asked = _answers(monkeypatch, {"C": None, "S": _year("32", "27")})
    assert esf.fetch_stock(None, "RI") == (None, [])
    assert set(asked) == {"C"}


def test_storing_one_basis_removes_the_other(pg_conn):
    pg_conn.execute("""CREATE TABLE stock_earnings_beats (symbol TEXT, quarter_date DATE, period_type TEXT, beat_type TEXT,
        beat_score BIGINT, eps_actual REAL, eps_avg REAL, eps_high REAL, eps_low REAL, surprise_pct REAL, fetched_at TEXT,
        basis TEXT, UNIQUE (symbol, quarter_date))""")
    pg_conn.executemany("INSERT INTO stock_earnings_beats (symbol, quarter_date, surprise_pct, basis) VALUES (?, ?, ?, ?)",
                        [("RELIANCE", "2026-03-31", 18.52, None), ("RELIANCE", "2024-03-31", 0, None),
                         ("RELIANCE", "2023-03-31", 1, "C"), ("TCS", "2026-03-31", 2, None)])
    row = dict(period_date="2026-03-31", period_type="annual", beat_type="inline", beat_score=0, eps_actual=60.0,
               eps_avg=None, eps_high=None, eps_low=None, surprise_pct=None)
    esf.upsert_rows(pg_conn._conn, "RELIANCE", [row], "C")
    got = pg_conn.execute("SELECT symbol, quarter_date, surprise_pct, basis FROM stock_earnings_beats ORDER BY 1, 2").fetchall()
    assert [tuple(r) for r in got] == [("RELIANCE", "2023-03-31", 1.0, "C"), ("RELIANCE", "2026-03-31", None, "C"),
                                       ("TCS", "2026-03-31", 2.0, None)]
