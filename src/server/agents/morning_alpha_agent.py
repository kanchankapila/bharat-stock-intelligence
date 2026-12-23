"""
Morning Alpha Agent
Runs at 08:00 IST on trading days. Lists the liquid, profitable stocks with the most positive news since
the last close, each beside the canonical ranker's own call. A reading list, not picks: next-day news
sentiment was tested here and has no edge (.claude/rules/measurement.md), so nothing is scored or ranked
as a trade.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from as_of import logical_trading_date
from db_compat import get_engine
from narrative_client import get_narrative

MAX_NAMES = 5
MIN_TONE = 0.2   # mean sentiment per distinct headline, -1..1
MIN_ROE = 0.10   # stock_fundamentals stores ROE as a fraction

# One vote per distinct headline, because the feeds repeat each other. Most positive news first.
_NAMES_SQL = text("""
    WITH articles AS (
        SELECT s.symbol, i.title, AVG(i.sentiment_score) AS tone
          FROM news_sentiment_items i
         CROSS JOIN LATERAL json_array_elements_text(CAST(i.symbols_json AS json)) AS s(symbol)
         WHERE i.published_at >= CAST(:since AS timestamptz) AND i.published_at < CAST(:until AS timestamptz)
           AND i.symbols_json LIKE '[%'
         GROUP BY s.symbol, i.title
    ), news AS (
        SELECT symbol, COUNT(*) AS articles, AVG(tone) AS tone, SUM(tone) AS total,
               (ARRAY_AGG(title ORDER BY tone DESC, title)
                  FILTER (WHERE title NOT LIKE '%NSE Announcements'))[1] AS headline
          FROM articles GROUP BY symbol
    )
    SELECT n.symbol, o.close, f.return_on_equity AS roe, f.trailing_pe AS pe,
           n.articles, n.tone, n.headline, r.classification
      FROM news n
      JOIN nse_stocks s ON s.symbol = n.symbol AND s.core_universe
      JOIN stock_fundamentals f ON f.symbol = n.symbol AND f.return_on_equity >= :min_roe
      JOIN stock_ohlcv o ON o.symbol = n.symbol AND o.date = :last_close
      LEFT JOIN unified_recommendations r ON r.symbol = n.symbol
           AND r.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
     WHERE n.tone > :min_tone
     ORDER BY n.total DESC, n.symbol
     LIMIT :max_names
""")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _round(value, digits):
    # NaN is not valid JSON, and the job that reads this parses it with JSON.parse.
    return None if value is None or value != value else round(float(value), digits)


def _commentary(names: list[dict]) -> str | None:
    lines = "\n".join(f"- {n['symbol']}: {n['articles']} headline(s), for example: {n['headline'] or 'exchange filing'}"
                      for n in names)
    reply = get_narrative(
        "Summarise the overnight news on these Indian stocks in at most 4 short sentences. Use only the "
        "headlines below. Do not predict prices, suggest trades or add facts that are not in them.\n" + lines)
    return None if not reply or reply.startswith("[Narrative unavailable") else reply


def run() -> dict:
    today = logical_trading_date()
    if _now() >= datetime.fromisoformat(f"{today}T09:15:00+05:30"):
        raise RuntimeError(f"the {today} session has opened: a run now would replace the pre-open list")
    engine = get_engine()
    with engine.connect() as conn:
        last_close = conn.execute(text("SELECT MAX(date) FROM stock_ohlcv WHERE date < CAST(:d AS date)"), {"d": today}).scalar()
        window = {"since": f"{last_close} 15:30+05:30", "until": f"{today} 09:15+05:30"}
        if not last_close or not conn.execute(text(
                "SELECT EXISTS (SELECT 1 FROM news_sentiment_items WHERE published_at >= CAST(:since AS timestamptz) "
                "AND published_at < CAST(:until AS timestamptz))"), window).scalar():
            raise RuntimeError(f"no news stored since the last close ({last_close}): the news feed has stopped")
        rows = conn.execute(_NAMES_SQL, {**window, "last_close": last_close, "min_roe": MIN_ROE,
                                         "min_tone": MIN_TONE, "max_names": MAX_NAMES}).mappings().all()

    names = [{
        "symbol": r["symbol"], "close": _round(r["close"], 2), "close_date": str(last_close),
        "roe_pct": _round(r["roe"] * 100, 1), "pe": _round(r["pe"], 1),
        "articles": r["articles"], "tone": _round(r["tone"], 2), "headline": r["headline"],
        "ranker_call": r["classification"],
    } for r in rows]
    # The model can take minutes to load, so no database connection is held open meanwhile.
    commentary = _commentary(names) if names else None

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM agent_morning_alpha_reports WHERE run_date = :d"), {"d": today})
        conn.execute(text("INSERT INTO agent_morning_alpha_reports (run_date, picks_json, market_context) "
                          "VALUES (:d, :picks, :context)"),
                     {"d": today, "picks": json.dumps(names), "context": commentary})
    print(f"[MORNING-ALPHA] {today}: {len(names)} name(s) with positive news since {last_close}")
    return {"success": True, "symbols": [n["symbol"] for n in names]}


if __name__ == "__main__":
    print(json.dumps(run()))
