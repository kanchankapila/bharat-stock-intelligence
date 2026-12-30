"""Morning Alpha (08:05 IST): liquid names with positive news since the last close, for the 09:15 open."""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents import morning_alpha_agent as agent

TODAY = "2026-12-23"
LAST_CLOSE = "2026-12-22"
OVERNIGHT = "2026-12-22 21:00+05:30"


@pytest.fixture
def db(pg_db_conn, monkeypatch):
    monkeypatch.setenv("LOGICAL_TRADING_DATE", TODAY)
    monkeypatch.setattr(agent, "_now", lambda: datetime.fromisoformat(f"{TODAY}T08:00:00+05:30"))
    monkeypatch.setattr(agent, "get_narrative", lambda prompt: "SBIN is in the top three.", raising=False)
    return pg_db_conn


def _stock(conn, symbol, *, roe=0.18, core=True, call=None, name=None):
    conn.execute("INSERT INTO nse_stocks (symbol, name, status, core_universe) VALUES (?, ?, 'ACTIVE', ?)", (symbol, name or symbol, core))
    conn.execute("INSERT INTO stock_fundamentals (symbol, return_on_equity, trailing_pe) VALUES (?, ?, 20)", (symbol, roe))
    conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES (?, ?, 100, 101, 99, 100.5, 1000)", (symbol, LAST_CLOSE))
    if call:
        conn.execute("INSERT INTO unified_recommendations (symbol, computed_at, regime, unified_score, conviction_level, classification) "
                     "VALUES (?, ?, 'BULL', 50, 'LOW', ?)", (symbol, TODAY, call))


def _news(conn, symbols, tone, title, at=OVERNIGHT):
    conn.execute("INSERT INTO news_sentiment_items (id, title, source, url, published_at, sentiment_score, symbols_json) VALUES (?, ?, 'ET', ?, ?, ?, ?)",
                 (f"{title}-{at}", title, f"http://x/{title}-{at}", at, tone, json.dumps(symbols)))


def _stored(conn):
    rows = conn.execute("SELECT run_date, picks_json, market_context FROM agent_morning_alpha_reports").fetchall()
    return [(str(r[0]), json.loads(r[1]), r[2]) for r in rows]


def test_lists_positive_news_since_the_last_close_with_the_rankers_own_call(db):
    _stock(db, "GOODCO", roe=0.18, call="Sell")
    _news(db, ["GOODCO"], 0.8, "Goodco wins order")
    db.commit()
    result = agent.run()
    assert result["symbols"] == ["GOODCO"]
    (run_date, picks, context), = _stored(db)
    assert run_date == TODAY
    assert picks == [{"symbol": "GOODCO", "close": 100.5, "close_date": LAST_CLOSE, "roe_pct": 18.0, "pe": 20.0,
                      "articles": 1, "tone": 0.8, "headline": "Goodco wins order", "ranker_call": "Sell"}]
    assert context is None  # an AI summary misread its headlines on 2026-12-24


def test_leaves_out_weak_illiquid_negative_and_old_news_names(db):
    for symbol, kw in {"KEEP": {}, "LOWROE": {"roe": 0.05}, "THIN": {"core": False}, "BADNEWS": {}, "OLDNEWS": {}, "FUTURE": {}}.items():
        _stock(db, symbol, **kw)
    _news(db, ["KEEP", "LOWROE", "THIN"], 0.9, "KEEP, LOWROE and THIN win orders")
    _news(db, ["BADNEWS"], -0.9, "BADNEWS loses order")
    _news(db, ["OLDNEWS"], 0.9, "OLDNEWS before the close", at="2026-12-22 11:00+05:30")
    _news(db, ["FUTURE"], 0.9, "FUTURE dated ahead", at="2026-12-23 12:00+05:30")
    db.commit()
    assert agent.run()["symbols"] == ["KEEP"]


def test_the_same_headline_from_many_feeds_counts_once_and_more_news_ranks_higher(db):
    for s in ("ECHO", "BROAD"):
        _stock(db, s)
    for hour in (17, 18, 19, 20):
        _news(db, ["ECHO"], 1.0, "Echo syndicated story", at=f"2026-12-22 {hour}:00+05:30")
    _news(db, ["BROAD"], 0.8, "Broad first story")
    _news(db, ["BROAD"], 0.8, "Broad second story")
    db.commit()
    assert agent.run()["symbols"] == ["BROAD", "ECHO"]
    assert [p["articles"] for p in _stored(db)[0][1]] == [2, 1]


def test_a_stock_only_mentioned_in_the_article_is_not_given_its_headline(db):
    _stock(db, "HYUNDAI", name="Hyundai Motor India Limited")
    _stock(db, "SBIN", name="State Bank of India")
    _news(db, ["HYUNDAI"], 1.0, "6 Stocks Powering India's Electric Vehicle Charging Network")
    _news(db, ["HYUNDAI"], 0.8, "Hyundai Motor India's engineering arm gets 408 acres")
    _news(db, ["SBIN"], 1.0, "RIL, LIC and IOC retain top three spots in ET 500 rankings")
    _news(db, ["SBIN"], 1.0, "SBI Securities picks Groww")
    _news(db, ["SBIN"], 1.0, "State Bank Of India: NSE Announcements")
    db.commit()
    assert agent.run()["symbols"] == ["HYUNDAI"]
    pick, = _stored(db)[0][1]
    assert (pick["headline"], pick["articles"]) == ("Hyundai Motor India's engineering arm gets 408 acres", 1)


@pytest.mark.parametrize("symbol, company, title, expected", [
    ("SBIN", "State Bank of India", "SBI cuts lending rates", True),
    ("SBIN", "State Bank of India", "State Bank of India raises capital", True),
    ("SBIN", "State Bank of India", "SBI Securities prefers buying on dips", False),
    ("SBIN", "State Bank of India", "SBI Life premium income grows", False),
    ("VEDL", "Vedanta Limited", "Vedanta Aluminium Buyback: Is It Worth Participating?", False),
    ("VEDL", "Vedanta Limited", "CFOs of Vedanta Oil & Gas and Vedanta Aluminium resign", False),
    ("VEDL", "Vedanta Limited", "Vedanta declares interim dividend", True),
    ("VAML", "Vedanta Aluminium Metal Limited", "Vedanta Aluminium Buyback: Is It Worth Participating?", True),
    ("BSE", "BSE Limited", "BSE : Tender Offer (Buyback) of Equity Shares of Kama Holdings Limited (Scrip Code- 532468)", False),
    ("BSE", "BSE Limited", "BSE : BSE Limited declares final dividend", True),
    ("BSE", "BSE Limited", "BSE shares jump after record options turnover", True),
    ("SBIN", "State Bank of India", "RIL, LIC and IOC retain top three spots", False),
    ("RELIANCE", "Reliance Industries Limited", "RIL, LIC and IOC retain top three spots", True),
    ("LICI", "Life Insurance Corporation Of India", "RIL, LIC and IOC retain top three spots", True),
    ("HYUNDAI", "Hyundai Motor India Limited", "Sun Pharma retains guidance", False),
    ("SUNPHARMA", "Sun Pharmaceutical Industries Limited", "Sun Pharma retains guidance", True),
    ("TCS", "Tata Consultancy Services Limited", "Tata Consumer profit rises", False),
    ("TVSMOTOR", "TVS Motor Company Limited", "TVS Motor Company Ltd: Company Update", True),
    ("M&M", "Mahindra & Mahindra Limited", "M&M sales rise", True),
    ("BANKINDIA", "Bank of India", "Bank of Baroda raises rates", False),
    ("INFY", "Infosys Limited", "Infosys wins deal", True),
    ("BHARTIARTL", "Bharti Airtel Limited", "Airtel adds 2 million users", True),
    ("BHARTIARTL", "Bharti Airtel Limited", "Airtel Africa profit doubles", False),
    ("HCLTECH", "HCL Technologies Limited", "HCLTech wins deal", True),
    ("KOTAKBANK", "Kotak Mahindra Bank Limited", "Kotak Bank gains", True),
    ("ETERNAL", "Eternal Limited", "Zomato parent gains", True),
    ("ITC", "ITC Limited", "ITC Hotels jumps", False),
    ("ITC", "ITC Limited", "ITC raises cigarette prices", True),
])
def test_a_headline_names_a_stock_only_when_it_says_so(symbol, company, title, expected):
    assert agent._names_stock(symbol, company, title) is expected


def test_a_rerun_replaces_the_days_row(db):
    _stock(db, "GOODCO")
    _news(db, ["GOODCO"], 0.8, "Goodco wins order")
    db.commit()
    agent.run()
    agent.run()
    assert len(_stored(db)) == 1


def test_a_run_after_the_open_does_not_replace_the_pre_open_list(db, monkeypatch):
    _stock(db, "GOODCO")
    _news(db, ["GOODCO"], 0.8, "Goodco wins order")
    db.commit()
    agent.run()
    _news(db, ["GOODCO"], 0.8, "Goodco added later")
    db.commit()
    monkeypatch.setattr(agent, "_now", lambda: datetime.fromisoformat(f"{TODAY}T13:00:00+05:30"))
    with pytest.raises(RuntimeError, match="has opened"):
        agent.run()
    assert _stored(db)[0][1][0]["articles"] == 1


def test_quiet_night_is_recorded_as_an_empty_list(db):
    _stock(db, "GOODCO")
    _news(db, ["GOODCO"], 0.0, "Goodco routine filing")
    db.commit()
    assert agent.run()["symbols"] == []
    assert _stored(db)[0][1:] == ([], None)


def test_no_news_at_all_is_a_failure_not_a_quiet_night(db):
    _stock(db, "GOODCO")
    db.commit()
    with pytest.raises(RuntimeError, match="no news"):
        agent.run()
    assert _stored(db) == []


def test_a_nan_ratio_is_stored_as_missing(db):
    _stock(db, "GOODCO")
    db.execute("UPDATE stock_fundamentals SET trailing_pe = 'NaN' WHERE symbol = 'GOODCO'")
    _news(db, ["GOODCO"], 0.8, "Goodco wins order")
    db.commit()
    agent.run()
    assert _stored(db)[0][1][0]["pe"] is None
