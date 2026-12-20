"""AF-20261220-01: the served universe is ~950 liquid, unsurveilled names; everything else stays collected."""
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import core_universe as cu
import factor_edge

LAST = date(2026, 12, 18)


def _seed(conn, stocks, held=()):
    """stocks: {symbol: (turnover_cr, is_asm, gsm_stage, currently_core)}"""
    conn.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY, status TEXT, instrument_type TEXT, "
                 "is_asm BIGINT, gsm_stage BIGINT, core_universe BOOLEAN NOT NULL DEFAULT false)")
    conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, turnover_lacs REAL, "
                 "close REAL DEFAULT 100)")
    conn.execute('CREATE TABLE portfolio_holdings (symbol TEXT, "sellDate" TEXT)')
    for s, (cr, asm, gsm, core) in stocks.items():
        conn.execute("INSERT INTO nse_stocks VALUES (?, 'ACTIVE', 'equity', ?, ?, ?)", (s, asm, gsm, core))
        for d in range(5):
            conn.execute("INSERT INTO nse_universe_history VALUES (?, ?, 'EQ', ?)", (s, LAST - timedelta(days=d), cr * 100))
    for s in held:
        conn.execute("INSERT INTO portfolio_holdings VALUES (?, NULL)", (s,))
    conn.commit()


def _flags(conn):
    return {r[0] for r in conn.execute("SELECT symbol FROM nse_stocks WHERE core_universe").fetchall()}


def test_liquidity_surveillance_and_holdings_decide_membership(pg_conn):
    _seed(pg_conn, {"LIQUID": (9, 0, 0, False), "THIN": (2, 0, 0, False), "ASM": (50, 1, 0, True),
                    "GSM": (50, 0, 2, False), "HELD": (0.5, 0, 0, False)}, held=["HELD"])
    assert cu.refresh_core_universe(pg_conn, min_size=1) == {"LIQUID", "HELD"}
    assert _flags(pg_conn) == {"LIQUID", "HELD"}


def test_buffer_keeps_a_member_between_exit_and_entry_floor(pg_conn):
    _seed(pg_conn, {"MEMBER": (4.5, 0, 0, True), "OUTSIDER": (4.5, 0, 0, False), "FADED": (3.5, 0, 0, True)})
    assert cu.refresh_core_universe(pg_conn, min_size=1) == {"MEMBER"}


def test_a_stock_too_cheap_to_be_scored_is_not_served(pg_conn):
    """AF-20261220-09: backfill_technical_features writes no row below Rs 15, so nine members (HCC, JPPOWER...)
    were ranked with no technical or ML score. Judged on the latest close, with a buffer to re-enter."""
    _seed(pg_conn, {"CHEAP": (50, 0, 0, True), "BACKATFIFTEEN": (50, 0, 0, False), "MEMBERFIFTEEN": (50, 0, 0, True),
                    "LIQUID": (9, 0, 0, False), "HELD": (50, 0, 0, False)}, held=["HELD"])
    pg_conn.execute("UPDATE nse_universe_history SET close = 14.6 WHERE symbol IN ('CHEAP', 'HELD') AND date = ?", (LAST,))
    pg_conn.execute("UPDATE nse_universe_history SET close = 15.5 WHERE symbol IN ('BACKATFIFTEEN', 'MEMBERFIFTEEN')")
    assert cu.refresh_core_universe(pg_conn, min_size=1) == {"LIQUID", "MEMBERFIFTEEN", "HELD"}


def test_one_spike_day_does_not_admit_a_thin_stock(pg_conn):
    _seed(pg_conn, {"SPIKE": (1, 0, 0, False), "LIQUID": (9, 0, 0, False)})
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('SPIKE', ?, 'EQ', 900000)", (LAST - timedelta(days=9),))
    assert cu.refresh_core_universe(pg_conn, min_size=1) == {"LIQUID"}


def test_an_implausibly_small_result_raises_and_leaves_the_flags_alone(pg_conn):
    _seed(pg_conn, {"LIQUID": (9, 0, 0, False), "OLD": (1, 0, 0, True)})
    with pytest.raises(RuntimeError):
        cu.refresh_core_universe(pg_conn)
    assert _flags(pg_conn) == {"OLD"}


def test_engine_grading_still_sees_the_names_that_are_no_longer_served(pg_conn):
    """The ranker's engine weights come from factor_edge on unified_recommendations, so serving fewer
    rows must not narrow the graded cross-section. An earlier same-session run must not leak in."""
    for t in ("unified_recommendations", "unified_recommendations_history"):
        pg_conn.execute(f"CREATE TABLE {t} (symbol TEXT, computed_at TEXT, generated_at TIMESTAMPTZ, ml_score REAL)")
    new, old = cu.SERVED_SINCE, "2026-12-01"
    rows = [("unified_recommendations", "CORE", new, 2, 70), ("unified_recommendations_history", "CORE", new, 2, 70),
            ("unified_recommendations_history", "THIN", new, 2, 30), ("unified_recommendations_history", "THIN", new, 1, 99),
            ("unified_recommendations_history", "GHOST", new, 1, 99), ("unified_recommendations_history", "PURGED", old, 1, 99),
            ("unified_recommendations", "CORE", old, 1, 60)]
    for t, s, d, h, v in rows:
        pg_conn.execute(f"INSERT INTO {t} VALUES (?, ?, ?, ?)", (s, d, f"{d} 0{h}:00:00+00", v))
    pg_conn.commit()
    df = factor_edge._load(pg_conn, "unified_recommendations", "symbol", "computed_at", ["ml_score"])
    got = {(r.symbol, str(r.date)[:10], float(r.ml_score)) for r in df.itertuples()}
    assert got == {("CORE", new, 70.0), ("THIN", new, 30.0), ("CORE", old, 60.0)}


# --- collection: per-stock vendor fetchers work through core names only (AF-20261220-05) ---

class _FlagConn:
    def __init__(self, symbols):
        self.symbols = symbols

    def execute(self, _sql):
        return self

    def fetchall(self):
        return [(s,) for s in self.symbols]

    def close(self):
        pass


def _core(monkeypatch, symbols, min_size=2):
    monkeypatch.delenv("COLLECT_FULL_UNIVERSE", raising=False)
    monkeypatch.setattr(cu, "connect", lambda: _FlagConn(symbols))
    monkeypatch.setattr(cu, "MIN_SIZE", min_size)


def test_core_only_keeps_core_names_in_order_for_every_row_shape(monkeypatch):
    _core(monkeypatch, ["TCS", "INFY"])
    assert cu.core_only(["INFY", "TINY", "TCS"]) == ["INFY", "TCS"]
    assert cu.core_only([("TINY", "1"), ("tcs", "2")]) == [("tcs", "2")]
    assert cu.core_only([{"symbol": "TINY"}, {"symbol": "INFY", "companyid": "9"}]) == [{"symbol": "INFY", "companyid": "9"}]


def test_core_only_collects_everything_when_the_flag_is_not_usable(monkeypatch):
    _core(monkeypatch, ["TCS"], min_size=2)
    assert cu.core_only(["TCS", "TINY"]) == ["TCS", "TINY"], "a half-filled flag must not empty a feed"

    def down():
        raise OSError("database down")
    monkeypatch.setattr(cu, "connect", down)
    assert cu.core_only(["TCS", "TINY"]) == ["TCS", "TINY"]


CUT = [
    "extra_endpoints_fetcher", "working_capital_fetcher", "mf_stock_holdings_fetcher",
    "financial_ratios_fetcher", "marketsmojo_technical_fetcher", "marketsmojo_financials_fetcher",
    "marketsmojo_shareholding_fetcher", "marketsmojo_fintrend_fetcher", "finstack_cashflow_fetcher",
    "mf_holdings_fetcher", "trendlyne_fundamentals_fetcher", "tickertape_scorecard_fetcher",
    "mc_stockvitals_history_fetcher", "analyst_estimates_snapshot",
    "mc_quarterly_estimates_fetcher", "earnings_surprise_fetcher",
    "trendlyne_price_analysis_fetcher", "trendlyne_adv_tech_fetcher",
    "trendlyne_overview_fetcher",
]


@pytest.mark.parametrize("module", sorted(CUT))
def test_each_per_stock_fetcher_narrows_its_list_and_never_an_explicit_symbol(module):
    """Source check: these modules fetch on import-time sessions, so the wiring is read, not run."""
    import ast
    src = open(os.path.join(os.path.dirname(__file__), "..", module + ".py"), encoding="utf-8-sig").read()
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)
              and any(isinstance(c, ast.Call) and getattr(c.func, "id", "") == "core_only" for c in ast.walk(n)))
    guarded = [n for n in ast.walk(fn) if isinstance(n, (ast.If, ast.IfExp))
               and any(isinstance(c, ast.Call) and getattr(c.func, "id", "") == "core_only" for c in ast.walk(n))]
    assert guarded, f"{module}.{fn.name}: core_only must not filter a symbol the caller asked for"
