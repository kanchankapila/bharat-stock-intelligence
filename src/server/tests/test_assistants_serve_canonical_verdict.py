"""Every assistant tool takes its Buy/Sell verdict from the latest `unified_recommendations`
run. `stock_scores` is a component: it had its own classification and a "confidence", and the
two disagreed with the official ranking on most of the served universe (2026-12-21: exact match
on 33% of 949 names, opposite direction on 29).
"""
import os
import sys

_SERVER = os.path.join(os.path.dirname(__file__), "..")
for _p in (os.path.join(_SERVER, "chatbot"), os.path.join(_SERVER, "mcp")):
    sys.path.insert(0, _p)

import pytest

from market_intelligence_mcp import analyze_stock_risk
from tools import price_tool, screener_tool, sql_tool

LATEST, OLDER = "2026-12-21", "2026-12-18"


@pytest.fixture
def verdicts(pg_db_conn):
    """AAA: component says Strong Buy, ranking says Hold. BBB: the reverse direction.
    CCC: in the component and in an OLDER run only, so it has no current verdict."""
    c = pg_db_conn
    for i, sym in enumerate(("AAA", "BBB", "CCC"), start=1):
        c.execute("INSERT INTO nse_stocks (id, symbol, name) VALUES (?,?,?)", (i, sym, sym))
        c.execute("INSERT INTO stock_fundamentals (symbol, trailing_pe) VALUES (?, 10)", (sym,))
        c.execute("INSERT INTO quant_scores (symbol, momentum_score) VALUES (?, ?)", (sym, i))
        c.execute("INSERT INTO trendlyne_screener_stocks (screener_id, stock_id, symbol) VALUES ('s1',?,?)",
                  (str(i), sym))
        c.execute("INSERT INTO unified_signals (id, symbol, signal_source, signal_type, signal_generated_at) "
                  "VALUES (?,?,'technical','Bullish', CURRENT_TIMESTAMP)", (i, sym))
    for sym, score, cls in (("AAA", 90, "Strong Buy"), ("BBB", 30, "Sell"), ("CCC", 85, "Buy")):  # polarity-exempt: seed rows
        c.execute("INSERT INTO stock_scores (symbol, timeframe, score, confidence, classification) "
                  "VALUES (?, 'long_term', ?, 0.9, ?)", (sym, score, cls))
    runs = (("AAA", OLDER, 95, "Strong Buy"), ("CCC", OLDER, 95, "Strong Buy"),
            ("AAA", LATEST, 48, "Hold"), ("BBB", LATEST, 80, "Buy"))
    for i, (sym, day, score, cls) in enumerate(runs, start=1):
        c.execute("INSERT INTO unified_recommendations (id, symbol, computed_at, regime, unified_score, "
                  "conviction_level, classification) VALUES (?,?,?,'BULL',?,'C',?)",
                  (i, sym, day, score, cls))
    c.commit()
    return c


def _by_symbol(rows):
    return {r["symbol"]: r for r in rows}


def _assert_official(rows):
    rows = _by_symbol(rows)
    assert rows["AAA"]["classification"] == "Hold"
    assert rows["BBB"]["classification"] == "Buy"
    assert rows["CCC"]["classification"] is None
    for r in rows.values():
        assert "confidence" not in r and "score" not in r


def test_stock_profile_serves_the_official_verdict(verdicts):
    _assert_official([sql_tool.get_stock_fundamentals(s) for s in ("AAA", "BBB", "CCC")])
    assert sql_tool.get_stock_fundamentals("AAA")["screener_news_score"] == 90


def test_quant_list_serves_the_official_verdict(verdicts):
    _assert_official(sql_tool.get_quant_scores())


def test_screener_members_serve_the_official_verdict_ranked_by_it(verdicts):
    rows = screener_tool.get_screener_stocks("s1")
    _assert_official(rows)
    assert [r["symbol"] for r in rows] == ["BBB", "AAA", "CCC"]


def test_fundamental_filter_screens_on_the_official_score(verdicts):
    rows = sql_tool.filter_stocks_by_fundamentals(pe_lt=25, min_score=50)
    assert [(r["symbol"], r["classification"], r["unified_score"]) for r in rows] == [("BBB", "Buy", 80)]


def test_earnings_bullish_list_drops_names_the_ranking_does_not_back(verdicts, monkeypatch):
    monkeypatch.setattr(price_tool, "web_search", lambda *a, **k: [])
    rows = price_tool.get_earnings_calendar()["bullish_stocks"]
    assert [r["symbol"] for r in rows] == ["BBB"]


def test_mcp_risk_tool_does_not_serve_a_second_verdict(verdicts):
    out = analyze_stock_risk("AAA")
    assert out["official_recommendation"]["classification"] == "Hold"
    assert not {"classification", "confidence"} & set(out["stock_scores"])
    assert analyze_stock_risk("CCC")["official_recommendation"] is None


def test_fundamental_filter_takes_percent_thresholds_over_stored_fractions(verdicts):
    """The agent asks for `roe_gt: 12` (percent); stock_fundamentals stores 0.12. Comparing the
    two as they were matched 1 of 2,339 names."""
    for sym, roe, growth in (("AAA", 0.08, 0.30), ("BBB", 0.18, 0.20)):
        verdicts.execute("UPDATE stock_fundamentals SET return_on_equity=?, revenue_growth=? WHERE symbol=?",
                         (roe, growth, sym))
    verdicts.commit()
    rows = sql_tool.filter_stocks_by_fundamentals(roe_gt=12, revenue_growth_gt=10, min_score=0)
    assert [r["symbol"] for r in rows] == ["BBB"]
