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
    conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, turnover_lacs REAL)")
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
