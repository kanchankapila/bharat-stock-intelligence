import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add src/server to import path for db_compat
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db_compat import connect as db_connect

# DB_PATH is handled centrally by db_compat via USE_POSTGRES env var.
# This local default is legacy and ignored by _connect().
# Dead SQLite-era parameter, NOT a live file path. Every chatbot tool's `_connect(db_path)`
# ignores its argument and returns db_compat.connect() (Postgres) -- see tests/chatbot/conftest.py,
# which documents the same no-op. Retained only because ~30 agent.py call sites and the chatbot
# test suite still thread the argument; the old "database.sqlite" default made a decommissioned
# file look load-bearing and nearly caused it to be treated as live (AF-20260910-14).
DB_PATH = os.getenv("DB_PATH", "<unused:postgres-only>")


def _connect(db_path: str = None):
    return db_connect()


def get_stock_fundamentals(symbol: str, db_path: str = DB_PATH) -> dict | None:
    """Full profile for a single stock: fundamentals + official ranking + factor breakdown."""
    conn = _connect(db_path)
    row = conn.execute("""
        SELECT ns.symbol, ns.name, ns.sector, ns.industry,
               sf.trailing_pe, sf.price_to_book, sf.return_on_equity,
               sf.revenue_growth, sf.earnings_growth, sf.debt_to_equity / 100.0 AS debt_to_equity,
               ROUND(sf.market_cap / 10000000.0, 0) AS market_cap_cr,
               sf.piotroski_f_score, dy.regular_pct AS dividend_yield, dy.special_pct AS special_dividend_yield,
               ur.unified_score, ur.classification,
               ss.score AS screener_news_score, ss.top_domain,
               fb.technical AS technical_score, fb.fundamental AS fundamental_score,
               fb.momentum AS momentum_score, fb.valuation AS valuation_score
        FROM nse_stocks ns
        LEFT JOIN stock_fundamentals sf ON ns.symbol = sf.symbol
        LEFT JOIN v_dividend_yield dy ON dy.symbol = ns.symbol
        LEFT JOIN stock_scores ss ON ns.symbol = ss.symbol AND ss.timeframe = 'long_term'
        LEFT JOIN stock_factor_breakdown fb ON ns.symbol = fb.symbol AND fb.timeframe = 'long_term'
        LEFT JOIN unified_recommendations ur ON ur.symbol = ns.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        WHERE ns.symbol = ?
    """, (symbol.upper(),)).fetchone()
    conn.close()
    return dict(row) if row else None


def filter_stocks_by_fundamentals(
    pe_lt: float | None = None,
    pb_lt: float | None = None,
    roe_gt: float | None = None,
    revenue_growth_gt: float | None = None,
    min_score: float = 50.0,
    limit: int = 15,
    db_path: str = DB_PATH,
) -> list[dict]:
    """Filter stocks by fundamental criteria and the official ranking score (served names only)."""
    conditions = ["ur.unified_score >= ?"]
    params: list = [min_score]

    if pe_lt is not None:
        conditions.append("sf.trailing_pe < ? AND sf.trailing_pe > 0")
        params.append(pe_lt)
    if pb_lt is not None:
        conditions.append("sf.price_to_book < ? AND sf.price_to_book > 0")
        params.append(pb_lt)
    if roe_gt is not None:
        # Thresholds arrive in percent; stock_fundamentals stores ROE and growth as fractions.
        conditions.append("sf.return_on_equity > ?")
        params.append(roe_gt / 100)
    if revenue_growth_gt is not None:
        conditions.append("sf.revenue_growth > ?")
        params.append(revenue_growth_gt / 100)

    query = f"""
        SELECT ns.symbol, ns.name, ns.sector,
               sf.trailing_pe, sf.price_to_book, sf.return_on_equity,
               sf.revenue_growth,
               ROUND(sf.market_cap / 10000000.0, 0) AS market_cap_cr,
               sf.piotroski_f_score,
               sf.debt_to_equity / 100.0 AS debt_to_equity, dy.regular_pct AS dividend_yield,
               ur.unified_score, ur.classification,
               ss.score AS screener_news_score
        FROM stock_fundamentals sf
        JOIN unified_recommendations ur ON ur.symbol = sf.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        LEFT JOIN stock_scores ss ON sf.symbol = ss.symbol AND ss.timeframe = 'long_term'
        JOIN nse_stocks ns ON sf.symbol = ns.symbol
        LEFT JOIN v_dividend_yield dy ON dy.symbol = ns.symbol
        WHERE {' AND '.join(conditions)}
        ORDER BY ur.unified_score DESC
        LIMIT ?
    """
    params.append(limit)

    conn = _connect(db_path)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_buy_signals(
    symbol: str | None = None,
    min_confidence: float = 65.0,
    limit: int = 20,
    db_path: str = DB_PATH,
) -> list[dict]:
    """
    Active bullish signals. Queries unified_signals (live, updated daily).

    `min_confidence` is on the 0-100 scale db.ts documents for the column. It was 0.65
    against a column that held BOTH 0-1 and 0-100 values, so it filtered the 0-1 writers
    and was a no-op for the 0-100 ones (49 >= 0.65 always). Migration 1787070000000
    normalised the four out-of-spec writers to 0-100 and backfilled 8,448 rows, so the
    comparison is now a plain one -- no read-time rescaling, which would misread a
    legitimate low score as a fraction needing multiplication.

    Two measured facts still drive the shape of this query (live-measured 2026-08-15
    over a trailing 7 days, 15,752 rows):

    1. signal_type is NOT a single vocabulary. The largest writer
       (technical_analysis_engine.py, signal_source='technical') emits
       'Bullish'/'Bearish'; the smaller ones emit 'BUY'/'SELL'. Matching only 'BUY'
       selected 834 of 15,752 rows and silently dropped every signal from the
       dominant source.
    2. signal_source='technical' never writes confidence_score at all -- 14,732 of
       15,752 rows are NULL. `confidence_score >= ?` is never true for NULL, so those
       rows were excluded a second, independent time. They are included now with
       confidence surfaced as NULL (honestly "unknown" to the caller) and sorted last,
       because returning ~5% of the signal table as "active signals" is the worse lie.
    """
    conn = _connect(db_path)
    cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

    # unified_signals (live, updated daily)
    try:
        conditions = [
            "signal_type IN ('BUY', 'Bullish')",
            "signal_date >= ?",
            "(confidence_score IS NULL OR confidence_score >= ?)",
        ]
        params: list = [cutoff, min_confidence]
        if symbol:
            conditions.append("symbol = ?")
            params.append(symbol.upper())
        params.append(limit)
        rows = conn.execute(
            f"SELECT symbol, signal_date, signal_source, signal_type, "
            f"entry_price AS entry, target_price AS target, stop_loss AS stopLoss, "
            f"confidence_score AS confidence, reasoning "
            f"FROM unified_signals "
            f"WHERE {' AND '.join(conditions)} "
            # COALESCE rather than NULLS LAST: NULLs sort highest on a Postgres DESC,
            # which would rank every unknown-confidence row above every scored one.
            f"ORDER BY COALESCE(confidence_score, -1) DESC, signal_date DESC LIMIT ?",
            params,
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        conn.close()
        return []


def get_screener_membership(symbol: str, db_path: str = DB_PATH) -> list[dict]:
    """Which screeners does this stock appear in?"""
    sym = symbol.upper()
    conn = _connect(db_path)

    rows = conn.execute("""
        SELECT sm.name AS screener_name, sm.source, sm.inferred_sentiment, sm.inferred_category
        FROM trendlyne_screener_stocks tss
        JOIN screener_master sm ON tss.screener_id = sm.scan_id
        WHERE tss.symbol = ?
        UNION
        SELECT sm.name AS screener_name, sm.source, sm.inferred_sentiment, sm.inferred_category
        FROM moneycontrol_screener_stocks mss
        JOIN screener_master sm ON mss.scan_id = sm.scan_id
        WHERE mss.symbol = ?
    """, (sym, sym)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_quant_scores(
    symbol: str | None = None,
    sort_by: str = "momentum_score",
    above_sma200_only: bool = False,
    limit: int = 20,
    db_path: str = DB_PATH,
) -> list[dict]:
    """Quant momentum/return scores, optionally for a single symbol."""
    allowed_sort = {"momentum_score", "return_1m", "return_3m", "return_6m", "return_12m", "return_1w"}
    if sort_by not in allowed_sort:
        sort_by = "momentum_score"

    conditions = []
    params: list = []

    if symbol:
        conditions.append("qs.symbol = ?")
        params.append(symbol.upper())
    if above_sma200_only:
        conditions.append("qs.above_sma200 = 1")

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT qs.symbol, ns.name, ns.sector,
               qs.return_1w, qs.return_1m, qs.return_3m, qs.return_6m,
               qs.above_sma200, qs.momentum_score,
               ur.unified_score, ur.classification
        FROM quant_scores qs
        JOIN nse_stocks ns ON qs.symbol = ns.symbol
        LEFT JOIN unified_recommendations ur ON ur.symbol = qs.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        {where}
        ORDER BY qs.{sort_by} DESC
        LIMIT ?
    """
    params.append(limit)

    conn = _connect(db_path)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]
