"""The other three InvestSights fetchers stop before runPython kills them and keep what they fetched.

2026-12-09/10: investsights.in hung on connect for many requests. pe_band (20 min kill),
investor_activity (5 min) and factor_scores (2 min; 64-76 s on normal days, and it stored nothing
until the last page) were killed with no summary. Same pattern as AF-20261210-11 (fundamentals).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import investsights_factor_scores_fetcher as fs  # noqa: E402
import investsights_investor_activity_fetcher as ia  # noqa: E402
import investsights_pe_band_fetcher as pb  # noqa: E402


class _Conn:
    def close(self):
        pass

    def execute(self, *a, **k):
        return self

    def fetchall(self):
        return []


def _clock(step):
    t = {"t": 0.0}

    def tick():
        t["t"] += step
    return t, tick


def test_pe_band_stops_at_budget_and_reports_deferred(monkeypatch, capsys):
    universe = [f"S{i}" for i in range(40)]
    t, tick = _clock(1.0)
    calls = []

    def fetch(session, symbol):
        calls.append(symbol)
        tick()
        return None

    monkeypatch.setattr(pb, "fetch_pe_band", fetch)
    monkeypatch.setattr(pb, "connect", lambda: _Conn())
    monkeypatch.setattr(pb, "ensure_schema", lambda c: None)
    monkeypatch.setattr(pb, "load_known_max_dates", lambda c: {})
    monkeypatch.setattr(pb, "logical_write_floor", lambda c: "2026-12-10")
    monkeypatch.setattr(pb, "_load_universe", lambda c, s, n: universe)
    monkeypatch.setattr(pb, "RATE_LIMIT_SEC", 0)
    # A slow vendor that still answers: the existing 10-consecutive-failure abort must not fire.
    monkeypatch.setattr(pb, "parse_chart_rows", lambda symbol, data: [{"symbol": symbol}])
    monkeypatch.setattr(pb, "store_rows", lambda conn, rows, known, through: 0)

    result = pb.run(budget_sec=10, now=lambda: t["t"])

    assert len(calls) <= 11
    assert result["attempted"] + result["deferred"] == len(universe)
    assert result["deferred"] > 0
    assert "deferred" in capsys.readouterr().err


def test_pe_band_universe_is_top_by_market_cap_then_stalest_first(pg_conn):
    pg_conn.execute("CREATE TABLE nse_stocks (symbol TEXT, status TEXT, market_cap REAL)")
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('BIG','ACTIVE',900),('MID','ACTIVE',500),"
                    "('SMALL','ACTIVE',100),('TINY','ACTIVE',10),('GONE','DELISTED',999)")
    pb.ensure_schema(pg_conn)
    pg_conn.execute("INSERT INTO investsights_pe_band_history (symbol, date) VALUES "
                    "('BIG','2026-12-10'),('MID','2026-12-08'),('TINY','2026-11-01')")
    pg_conn.commit()
    # TINY is stalest but outside the top 3 by market cap, so it stays out.
    assert pb._load_universe(pg_conn, None, 3) == ["SMALL", "MID", "BIG"]


def test_investor_activity_stops_at_budget(monkeypatch, capsys):
    investors = [{"slug": f"inv{i}", "canonical_name": f"I{i}"} for i in range(30)]
    t, tick = _clock(5.0)
    calls = []

    def activity(session, slug, limit=100):
        calls.append(slug)
        tick()
        return []

    monkeypatch.setattr(ia, "connect", lambda: _Conn())
    monkeypatch.setattr(ia, "ensure_schema", lambda c: None)
    monkeypatch.setattr(ia, "load_nse_universe", lambda: set())
    monkeypatch.setattr(ia, "fetch_superstar_investors", lambda s, limit=60: investors)
    monkeypatch.setattr(ia, "fetch_investor_activity", activity)

    rc = ia.run(budget_sec=20, now=lambda: t["t"])

    assert rc == 0
    assert len(calls) <= 5
    assert "deferred" in capsys.readouterr().err


def test_factor_scores_keeps_pages_fetched_before_the_deadline(monkeypatch, capsys):
    t = {"t": 0.0}
    served = []

    def page(session, offset):
        served.append(offset)
        if offset >= 300:
            t["t"] = 100.0  # the vendor stalls; later pages must not start
        return {"success": True, "total": 1000,
                "data": [{"symbol": f"S{offset + i}"} for i in range(100)]}

    monkeypatch.setattr(fs, "fetch_page", page)
    monkeypatch.setattr(fs, "MAX_WORKERS", 1)

    rows = fs.fetch_all_rows(None, deadline=50, now=lambda: t["t"])

    assert served == [0, 100, 200, 300]
    assert [r["symbol"] for r in rows][:1] == ["S0"] and len(rows) == 400
    assert "pages not fetched" in capsys.readouterr().err


def test_factor_scores_fetches_every_page_on_a_normal_day(monkeypatch):
    def page(session, offset):
        n = 100 if offset < 500 else 54
        return {"success": True, "total": 554,
                "data": [{"symbol": f"S{offset + i}"} for i in range(n)]}

    monkeypatch.setattr(fs, "fetch_page", page)
    rows = fs.fetch_all_rows(None)
    assert [r["symbol"] for r in rows] == [f"S{i}" for i in range(554)]


def test_pe_band_no_eps_envelope_is_an_answer_not_an_outage(monkeypatch):
    """AF-20261212-01: 10 newly listed top-300 names reply success:true, data:null ("EPS data not
    available"). They never store a row, so they sort first every night; counting them as failures
    tripped the 10-consecutive abort before any real symbol was fetched (ml-daily-ops red 7/7)."""
    universe = [f"NEW{i}" for i in range(10)] + ["REAL"]
    seen = []

    class _Resp:
        def __init__(self, payload):
            self._p = payload

        def json(self):
            return self._p

    def get(session, url, **k):
        sym = url.rsplit("/", 1)[1]
        seen.append(sym)
        if sym == "REAL":
            return _Resp({"success": True, "data": {"chart": [{"date": "2026-12-10", "price": 1}]}})
        return _Resp({"success": True, "data": None, "message": "EPS data not available"})

    monkeypatch.setattr(pb, "retry_get", get)
    monkeypatch.setattr(pb, "connect", lambda: _Conn())
    monkeypatch.setattr(pb, "ensure_schema", lambda c: None)
    monkeypatch.setattr(pb, "load_known_max_dates", lambda c: {})
    monkeypatch.setattr(pb, "logical_write_floor", lambda c: "2026-12-10")
    monkeypatch.setattr(pb, "_load_universe", lambda c, s, n: universe)
    monkeypatch.setattr(pb, "RATE_LIMIT_SEC", 0)
    monkeypatch.setattr(pb, "store_rows", lambda conn, rows, known, through: len(rows))

    result = pb.run()

    assert seen[-1] == "REAL"
    assert result["symbols_stored"] == 1
