import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add src/server to import path for db_compat
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db_compat import connect

import yfinance as yf
from tools.web_tool import web_search

# Dead SQLite-era parameter, NOT a live file path. Every chatbot tool's `_connect(db_path)`
# ignores its argument and returns db_compat.connect() (Postgres) -- see tests/chatbot/conftest.py,
# which documents the same no-op. Retained only because ~30 agent.py call sites and the chatbot
# test suite still thread the argument; the old "database.sqlite" default made a decommissioned
# file look load-bearing and nearly caused it to be treated as live (AF-20260910-14).
DB_PATH = os.getenv("DB_PATH", "<unused:postgres-only>")


def get_live_price(symbol: str) -> dict | None:
    """Fetch real-time quote for an NSE symbol."""
    try:
        ticker = yf.Ticker(symbol.upper() + ".NS")
        fi = ticker.fast_info
        price = fi.last_price
        prev = fi.previous_close or price
        return {
            "symbol": symbol.upper(),
            "price": price,
            "change_pct": round((price - prev) / prev * 100, 2) if prev else 0.0,
            "day_high": fi.day_high,
            "day_low": fi.day_low,
            "week52_high": fi.fifty_two_week_high,
            "week52_low": fi.fifty_two_week_low,
            "volume": fi.last_volume,
        }
    except Exception:
        return None


def get_earnings_calendar(days_ahead: int = 14, db_path: str = DB_PATH) -> dict:
    """
    Fetch upcoming results calendar via web search, then cross-reference
    with DB for bullish-trending stocks.
    """
    month_year = datetime.now().strftime("%B %Y")
    query = f"NSE BSE quarterly results announcement upcoming {month_year} earnings calendar"
    web_results = web_search(query, max_results=5)

    # technical_analysis_signals folded into unified_signals (signal_source='technical',
    # Cluster B-lite, 2026-08): trend -> signal_type, rsi -> technical_score. The widened
    # 4-col conflict key allows multiple signal_types/day, so "latest row" needs an explicit
    # MAX(signal_generated_at) rather than assuming one row per symbol.
    conn = connect()
    # AF-20261001-02: "latest technical Bullish" had no date floor, and unified_signals rows
    # never age out of status='ACTIVE' (no scheduled path-based resolver), so a retired or
    # dormant symbol's months-old bullish row could be served as current. 30-day floor —
    # the same bound as the TS reads (misc.router.ts AI panel, mcpServer tech-signals block).
    signal_floor = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    bullish = conn.execute("""
        SELECT tas.symbol, ns.name, ns.sector, tas.signal_type AS trend,
               tas.technical_score AS rsi, ur.unified_score, ur.classification
        FROM unified_signals tas
        JOIN nse_stocks ns ON tas.symbol = ns.symbol
        LEFT JOIN unified_recommendations ur ON ur.symbol = tas.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        WHERE tas.signal_source = 'technical' AND tas.signal_type = 'Bullish'
          AND tas.signal_generated_at >= ?
          AND tas.signal_generated_at = (
              SELECT MAX(u2.signal_generated_at) FROM unified_signals u2
              WHERE u2.symbol = tas.symbol AND u2.signal_source = 'technical')
          AND ur.classification IN ('Buy','Strong Buy')
        ORDER BY ur.unified_score DESC NULLS LAST, tas.symbol
        LIMIT 20
    """, (signal_floor,)).fetchall()
    conn.close()

    return {
        "web_results": web_results,
        "bullish_stocks": [dict(r) for r in bullish],
        "note": f"Web search for upcoming results in {month_year}. Bullish stocks from DB for cross-reference.",
    }
