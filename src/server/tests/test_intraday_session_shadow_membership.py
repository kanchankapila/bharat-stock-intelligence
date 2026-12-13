"""AF-20261211-10: the session shadow arm must see the last COMPLETED session's members.

The four membership syncs run 18:00-18:40 IST and stamp `observed_session` with the sync's own IST
date, so while the ranker runs during session D the newest stamp is D-1's evening. Filtering on
`observed_session = D` matched nothing on any trading day (0 rows since the arm was built). The arm
now reads the newest stamp STRICTLY BEFORE D per source table: still point-in-time (a stamp on D or
later is never visible while ranking D), and it starts the ~20-session clock.
"""
import intraday_ranker as ir
from pg_test_support import pg_memory_conn

D_OLD, D_LAST, TODAY = "2026-12-10", "2026-12-11", "2026-12-14"


def _db():
    conn = pg_memory_conn()
    conn.execute(
        "CREATE TABLE screener_catalog (screener_id TEXT, source TEXT, investment_horizon TEXT, "
        "signal_bias TEXT, confidence REAL, category TEXT, subcategory TEXT, screener_name TEXT)")
    conn.execute("CREATE TABLE trendlyne_screeners (screener_id TEXT, screener_name TEXT)")
    conn.execute("CREATE TABLE trendlyne_screener_stocks (symbol TEXT, screener_id TEXT, observed_session DATE)")
    conn.execute("CREATE TABLE moneycontrol_screener_stocks (symbol TEXT, scan_id TEXT, observed_session DATE)")
    conn.execute("CREATE TABLE etnow_screener_stocks (symbol TEXT, screener_id TEXT, observed_session DATE)")
    for src in ("trendlyne", "moneycontrol", "etnow"):
        conn.execute(
            "INSERT INTO screener_catalog VALUES (?, ?, 'intraday', 'bullish', 0.8, 'intraday', 'x', 'S')",
            (f"{src}-1", src))
    return conn


def _seed(conn):
    rows = [
        ("trendlyne_screener_stocks", "trendlyne-1", [("OLD", D_OLD), ("LAST", D_LAST), ("FUTURE", TODAY)]),
        ("moneycontrol_screener_stocks", "moneycontrol-1", [("MCOLD", D_OLD), ("MCLAST", D_LAST)]),
        ("etnow_screener_stocks", "etnow-1", [("ETLAST", D_LAST)]),
    ]
    for table, sid, members in rows:
        for sym, sess in members:
            conn.execute(f"INSERT INTO {table} VALUES (?, ?, ?)", (sym, sid, sess))
    conn.commit()


def test_shadow_reads_newest_completed_session_per_source_and_never_today_or_later():
    conn = _db()
    _seed(conn)
    got = set(ir.IntradayRanker(conn)._intraday_membership(session=TODAY))
    assert got == {"LAST", "MCLAST", "ETLAST"}


def test_live_membership_without_session_is_unchanged():
    conn = _db()
    _seed(conn)
    got = set(ir.IntradayRanker(conn)._intraday_membership())
    assert got == {"OLD", "LAST", "FUTURE", "MCOLD", "MCLAST", "ETLAST"}
