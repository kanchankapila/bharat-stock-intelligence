"""
Morning Alpha Agent
Runs at 08:05 IST on trading days. Lists the liquid, profitable stocks with the most positive news since
the last close, each beside the canonical ranker's own call. A reading list, not picks: next-day news
sentiment was tested here and has no edge (.claude/rules/measurement.md), so nothing is scored or ranked
as a trade.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from as_of import logical_trading_date
from db_compat import get_engine

MAX_NAMES = 5
MIN_TONE = 0.2   # mean sentiment per distinct headline, -1..1
MIN_ROE = 0.10   # stock_fundamentals stores ROE as a fraction

# What headlines call a stock when it is neither the ticker nor the start of the company name.
_SHORT_NAMES = {
    "HINDUNILVR": r"HUL", "LICI": r"LIC(?! (Housing|MF|Mutual))", "LT": r"L&T(?! (Finance|Tech|Mutual))",
    "MARUTI": r"Maruti", "RELIANCE": r"RIL", "ULTRACEMCO": r"UltraTech",
    "BHARTIARTL": r"Airtel(?! (Africa|Payments))", "HCLTECH": r"HCL ?Tech", "KOTAKBANK": r"Kotak Bank", "ETERNAL": r"Zomato",
    "SBIN": r"SBI(?! (Securities|Life|Cards?|Mutual|MF|Funds?|General|Cap))",
}
# Another listed company whose name starts with this stock's.
_NOT_THIS_STOCK = {"ITC": "ITC Hotels", "VEDL": r"Vedanta (Aluminium|Oil|Power|Iron|Steel)\b",
                   "BSE": r"^BSE\s*:"}  # an exchange notice about another company
_NOT_IN_PROSE = re.compile(r"\(.*?\)|\b(limited|ltd|private|pvt|corporation|corp|incorporated|inc|company|the)\b", re.I)

# The tags also cover stocks an article only mentions in passing, so a stock is given just the headlines that name it.
_TITLES_SQL = text("""
    SELECT DISTINCT s.symbol, k.name, i.title
      FROM news_sentiment_items i
     CROSS JOIN LATERAL json_array_elements_text(CAST(i.symbols_json AS json)) AS s(symbol)
      JOIN nse_stocks k ON k.symbol = s.symbol AND k.core_universe
     WHERE i.published_at >= CAST(:since AS timestamptz) AND i.published_at < CAST(:until AS timestamptz)
       AND i.symbols_json LIKE '[%' AND i.title NOT LIKE '%NSE Announcements'
""")

# One vote per distinct headline, because the feeds repeat each other. Most positive news first.
_NAMES_SQL = text("""
    WITH articles AS (
        SELECT s.symbol, i.title, AVG(i.sentiment_score) AS tone
          FROM news_sentiment_items i
          JOIN json_to_recordset(CAST(:named AS json)) AS s(symbol text, title text) ON s.title = i.title
         WHERE i.published_at >= CAST(:since AS timestamptz) AND i.published_at < CAST(:until AS timestamptz)
         GROUP BY s.symbol, i.title
    ), news AS (
        SELECT symbol, COUNT(*) AS articles, AVG(tone) AS tone, SUM(tone) AS total,
               (ARRAY_AGG(title ORDER BY tone DESC, title))[1] AS headline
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


def _names_stock(symbol: str, company: str | None, title: str) -> bool:
    if symbol in _NOT_THIS_STOCK:
        title = re.sub(_NOT_THIS_STOCK[symbol], "", title, flags=re.I)
    if re.search(rf"\b{re.escape(symbol)}\b", title):
        return True
    if symbol in _SHORT_NAMES and re.search(rf"\b{_SHORT_NAMES[symbol]}\b", title, re.I):
        return True
    words = re.findall(r"[\w&]+", _NOT_IN_PROSE.sub(" ", company or "").lower())
    if len(words) < 2 or len(words[1]) < 4:
        return bool(words) and re.search(r"\b" + r"\W+".join(map(re.escape, words)) + r"\b", title, re.I) is not None
    # "Sun Pharma" is Sun Pharmaceutical Industries, but "Tata Consumer" is not Tata Consultancy.
    return any(words[1].startswith(w) or w.startswith(words[1])
               for w in re.findall(rf"\b{re.escape(words[0])}\W+(\w{{4,}})", title.lower()))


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
        named = [{"symbol": r["symbol"], "title": r["title"]} for r in conn.execute(_TITLES_SQL, window).mappings()
                 if _names_stock(r["symbol"], r["name"], r["title"])]
        rows = conn.execute(_NAMES_SQL, {**window, "named": json.dumps(named), "last_close": last_close, "min_roe": MIN_ROE,
                                         "min_tone": MIN_TONE, "max_names": MAX_NAMES}).mappings().all()

    names = [{
        "symbol": r["symbol"], "close": _round(r["close"], 2), "close_date": str(last_close),
        "roe_pct": _round(r["roe"] * 100, 1), "pe": _round(r["pe"], 1),
        "articles": r["articles"], "tone": _round(r["tone"], 2), "headline": r["headline"],
        "ranker_call": r["classification"],
    } for r in rows]

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM agent_morning_alpha_reports WHERE run_date = :d"), {"d": today})
        conn.execute(text("INSERT INTO agent_morning_alpha_reports (run_date, picks_json) VALUES (:d, :picks)"),
                     {"d": today, "picks": json.dumps(names)})
    print(f"[MORNING-ALPHA] {today}: {len(names)} name(s) with positive news since {last_close}")
    return {"success": True, "symbols": [n["symbol"] for n in names]}


if __name__ == "__main__":
    print(json.dumps(run()))
