import pytest
import sys, os
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'server', 'chatbot'))
sys.path.insert(0, os.path.dirname(__file__))  # this dir is a package (__init__.py), so the
                                               # sibling conftest is not importable without this

from _pg_support import pg_available, patch_tool_connect
from tools import sql_tool
from tools.sql_tool import (
    get_stock_fundamentals,
    filter_stocks_by_fundamentals,
    get_buy_signals,
    get_screener_membership,
    get_quant_scores,
)

pytestmark = pytest.mark.skipif(not pg_available(), reason="live Postgres not reachable")


@pytest.fixture
def test_db(pg_conn, monkeypatch):
    conn = pg_conn
    # One statement per execute(): SQLAlchemy (unlike sqlite3.executescript) rejects a
    # multi-statement string.
    _ddl = """
        CREATE TABLE nse_stocks (
            symbol TEXT PRIMARY KEY, name TEXT, sector TEXT, industry TEXT
        );
        CREATE TABLE stock_fundamentals (
            symbol TEXT PRIMARY KEY,
            trailing_pe REAL, price_to_book REAL, return_on_equity REAL,
            revenue_growth REAL, earnings_growth REAL, debt_to_equity REAL,
            market_cap REAL, piotroski_f_score INTEGER, dividend_yield REAL
        );
        CREATE TABLE v_dividend_yield(symbol TEXT PRIMARY KEY, regular_pct REAL, special_pct REAL);
        CREATE TABLE stock_scores (
            symbol TEXT, timeframe TEXT, score REAL, confidence REAL,
            classification TEXT, top_domain TEXT,
            PRIMARY KEY (symbol, timeframe)
        );
        CREATE TABLE unified_recommendations (
            symbol TEXT, computed_at TEXT, unified_score REAL, classification TEXT
        );
        CREATE TABLE stock_factor_breakdown (
            symbol TEXT, timeframe TEXT,
            technical REAL, fundamental REAL, momentum REAL, valuation REAL,
            PRIMARY KEY (symbol, timeframe)
        );
        CREATE TABLE unified_signals (
            id SERIAL PRIMARY KEY,
            symbol TEXT, signal_date TEXT, signal_source TEXT, signal_type TEXT,
            entry_price REAL, target_price REAL, stop_loss REAL,
            confidence_score REAL, reasoning TEXT,
            signal_generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE screener_master (
            scan_id TEXT PRIMARY KEY, name TEXT, source TEXT,
            inferred_sentiment TEXT, inferred_category TEXT
        );
        CREATE TABLE trendlyne_screener_stocks (
            screener_id TEXT, symbol TEXT, PRIMARY KEY (screener_id, symbol)
        );
        CREATE TABLE moneycontrol_screener_stocks (
            scan_id TEXT, mcsymbol TEXT, symbol TEXT, stock_name TEXT,
            PRIMARY KEY (scan_id, mcsymbol)
        );
        CREATE TABLE quant_scores (
            symbol TEXT PRIMARY KEY,
            return_1w REAL, return_1m REAL, return_3m REAL, return_6m REAL,
            above_sma200 INTEGER, momentum_score REAL
        );
    """
    for _stmt in filter(str.strip, _ddl.split(";")):
        conn.execute(_stmt)
    conn.executemany("INSERT INTO nse_stocks VALUES (?,?,?,?)", [
        ("INFY", "Infosys Ltd", "IT", "Software"),
        ("HDFCBANK", "HDFC Bank", "Banking", "Private Bank"),
    ])
    conn.execute("INSERT INTO v_dividend_yield VALUES ('INFY', 3.1, 0.8)")
    conn.executemany("INSERT INTO stock_fundamentals VALUES (?,?,?,?,?,?,?,?,?,?)", [
        ("INFY", 22.5, 4.2, 0.35, 0.12, 0.15, 10.0, 750000000000, 8, 2.5),
        ("HDFCBANK", 18.0, 3.1, 0.165, 0.08, 0.10, 50.0, 1200000000000, 7, 1.2),
    ])
    conn.executemany("INSERT INTO stock_scores VALUES (?,?,?,?,?,?)", [
        ("INFY", "long_term", 82.0, 0.85, "Strong Buy", "Fundamental"),
        ("HDFCBANK", "long_term", 74.0, 0.78, "Buy", "Technical"),
    ])
    conn.executemany("INSERT INTO unified_recommendations VALUES (?,?,?,?)", [
        ("INFY", "2026-12-21", 76.0, "Buy"),
        ("HDFCBANK", "2026-12-21", 72.0, "Hold"),
    ])
    conn.executemany("INSERT INTO stock_factor_breakdown VALUES (?,?,?,?,?,?)", [
        ("INFY", "long_term", 75.0, 88.0, 70.0, 80.0),
        ("HDFCBANK", "long_term", 80.0, 72.0, 65.0, 68.0),
    ])
    recent_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    conn.execute(
        "INSERT INTO unified_signals (symbol, signal_date, signal_source, signal_type, "
        "entry_price, target_price, stop_loss, confidence_score, reasoning) VALUES (?,?,?,?,?,?,?,?,?)",
        # 88.0, not 0.88: confidence_score is the 0-100 scale (migration 1787070000000).
        ("INFY", recent_date, "AI", "BUY", 1450.0, 1600.0, 1380.0, 88.0, "Strong momentum"),
    )
    conn.execute("INSERT INTO screener_master VALUES (?,?,?,?,?)",
                 ("TL_001", "Low PE High ROE", "trendlyne", "bullish", "fundamental"))
    conn.execute("INSERT INTO trendlyne_screener_stocks VALUES (?,?)", ("TL_001", "INFY"))
    conn.executemany("INSERT INTO quant_scores VALUES (?,?,?,?,?,?,?)", [
        ("INFY", 2.1, 8.5, 18.0, 22.0, 1, 78.5),
        ("HDFCBANK", 1.5, 5.0, 12.0, 18.0, 1, 65.0),
    ])
    conn.commit()
    # db_path is vestigial -- every tool's _connect() ignores it. The monkeypatch below is what
    # actually points the tools at this throwaway schema; the tests keep passing db_path=test_db
    # so the diff stays a fixture swap rather than a rewrite of every call site.
    return patch_tool_connect(monkeypatch, sql_tool, conn)


def test_get_stock_fundamentals_returns_full_profile(test_db):
    result = get_stock_fundamentals("INFY", db_path=test_db)
    assert result["symbol"] == "INFY"
    assert result["name"] == "Infosys Ltd"
    assert result["trailing_pe"] == 22.5
    assert result["return_on_equity"] == pytest.approx(0.35)
    assert result["unified_score"] == 76.0
    assert result["classification"] == "Buy"
    assert result["screener_news_score"] == 82.0
    assert result["technical_score"] == 75.0


def test_debt_to_equity_is_served_as_a_ratio_not_the_stored_percent(test_db):
    assert get_stock_fundamentals("INFY", db_path=test_db)["debt_to_equity"] == pytest.approx(0.1)
    rows = filter_stocks_by_fundamentals(pe_lt=20.0, db_path=test_db)
    assert [r["debt_to_equity"] for r in rows if r["symbol"] == "HDFCBANK"] == [pytest.approx(0.5)]


def test_dividend_yield_comes_from_declared_dividends_not_yahoo(test_db):
    """AF-20261230-41: the regular and the special part are separate, and Yahoo's stored figure is not used."""
    result = get_stock_fundamentals("INFY", db_path=test_db)
    assert (result["dividend_yield"], result["special_dividend_yield"]) == (pytest.approx(3.1), pytest.approx(0.8))


def test_get_stock_fundamentals_unknown_symbol_returns_none(test_db):
    result = get_stock_fundamentals("UNKNOWN", db_path=test_db)
    assert result is None


def test_filter_stocks_by_fundamentals_pe_filter(test_db):
    results = filter_stocks_by_fundamentals(pe_lt=20.0, db_path=test_db)
    symbols = [r["symbol"] for r in results]
    assert "HDFCBANK" in symbols
    assert "INFY" not in symbols


def test_filter_stocks_by_fundamentals_roe_filter(test_db):
    results = filter_stocks_by_fundamentals(roe_gt=20.0, db_path=test_db)
    symbols = [r["symbol"] for r in results]
    assert "INFY" in symbols
    assert "HDFCBANK" not in symbols


def test_filter_stocks_combined_criteria(test_db):
    results = filter_stocks_by_fundamentals(pe_lt=25.0, roe_gt=10.0, min_score=70.0, db_path=test_db)
    assert len(results) >= 1
    for r in results:
        assert r["trailing_pe"] < 25.0
        assert r["return_on_equity"] > 0.10
        assert r["unified_score"] >= 70.0


def test_get_buy_signals_all(test_db):
    results = get_buy_signals(db_path=test_db)
    assert len(results) == 1
    assert results[0]["symbol"] == "INFY"
    assert results[0]["signal_type"] == "BUY"


def test_get_buy_signals_by_symbol(test_db):
    results = get_buy_signals(symbol="INFY", db_path=test_db)
    assert len(results) == 1
    results_other = get_buy_signals(symbol="HDFCBANK", db_path=test_db)
    assert len(results_other) == 0


def test_get_screener_membership(test_db):
    results = get_screener_membership("INFY", db_path=test_db)
    assert len(results) >= 1
    names = [r["screener_name"] for r in results]
    assert "Low PE High ROE" in names


def test_get_quant_scores_sorted_by_momentum(test_db):
    results = get_quant_scores(sort_by="momentum_score", limit=5, db_path=test_db)
    assert results[0]["symbol"] == "INFY"
    assert results[0]["momentum_score"] == 78.5
