"""investsights_fundamentals_fetcher: a slow-vendor run stops itself before the job kills it, and the
next run starts where coverage is oldest.

AF-20261210-11: the 2026-12-07..09 runs took 1,016-1,112s against runPython's 1,200s kill (the
universe grew from 2,052 to 2,493 symbols since the 2026-09-18 timing). On 2026-12-10 InvestSights
was slow, the run was killed with no summary after 310 symbols, and because the universe is
ordered by market cap every partial run would refresh the same large caps first.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import investsights_fundamentals_fetcher as f  # noqa: E402


class _Conn:
    def close(self):
        pass


def test_run_stops_at_its_budget_and_reports_the_deferred_symbols(monkeypatch, capsys):
    universe = [f"S{i}" for i in range(50)]
    calls = []
    clock = {"t": 0.0}

    def fetch(session, symbol):
        calls.append(symbol)
        clock["t"] += 1.0
        return None

    for name in ("fetch_ttm", "fetch_growth_metrics", "fetch_dcf", "fetch_fmp_ratios"):
        monkeypatch.setattr(f, name, fetch)
    monkeypatch.setattr(f, "connect", lambda: _Conn())
    monkeypatch.setattr(f, "ensure_schema", lambda conn: None)
    monkeypatch.setattr(f, "_load_universe", lambda conn, sym, limit: universe)
    monkeypatch.setattr(f, "store_row", lambda conn, row: 0)
    monkeypatch.setattr(f, "RATE_LIMIT_SEC", 0)
    monkeypatch.setattr(f, "MAX_WORKERS", 1)

    result = f.run(budget_sec=20, now=lambda: clock["t"])

    assert len(calls) <= 24  # at most one call past the deadline
    assert result["deferred"] > 0
    assert result["attempted"] + result["deferred"] == len(universe)
    assert "deferred" in capsys.readouterr().err


def test_universe_is_ordered_stalest_first_then_by_market_cap(pg_conn):
    pg_conn.execute("CREATE TABLE nse_stocks (symbol TEXT, status TEXT, market_cap REAL)")
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('BIG','ACTIVE',900),('MID','ACTIVE',500),"
                    "('SMALL','ACTIVE',100),('NEW','ACTIVE',50),('GONE','DELISTED',999)")
    f.ensure_schema(pg_conn)
    pg_conn.execute("INSERT INTO investsights_fundamentals_history (symbol, fetched_date) VALUES "
                    "('BIG','2026-12-10'),('MID','2026-12-09'),('SMALL','2026-12-09')")
    pg_conn.commit()
    assert f._load_universe(pg_conn, None, 10) == ["NEW", "MID", "SMALL", "BIG"]
    assert f._load_universe(pg_conn, None, 2) == ["NEW", "MID"]
