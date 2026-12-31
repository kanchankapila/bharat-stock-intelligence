import pytest
from unittest.mock import patch, MagicMock
import importlib
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src', 'server', 'chatbot'))

from langchain_core.messages import HumanMessage, AIMessage
from _pg_support import patch_tool_connect


@pytest.fixture
def agent_db(pg_conn, monkeypatch):
    """Throwaway Postgres schema, with EVERY tool module the graph touches repointed at it.

    Was a temp SQLite file passed in as db_path. Each tool's _connect() ignores that argument
    and calls db_compat.connect(), so the fixture DB was written and never read -- locally the
    tools reached real Postgres and the assertions quietly ran against production data; in CI
    they reached a table-less SQLite file and the suite was red on every run
    ("no such table: nse_stocks"). Patching one module is not enough here: build_graph() wires
    sql_tool, price_tool, news_tool, screener_tool and market_tool, and any unpatched one falls
    straight back to db_compat.connect().
    """
    conn = pg_conn
    conn.executescript("""
        CREATE TABLE nse_stocks(symbol TEXT PRIMARY KEY, name TEXT, sector TEXT, industry TEXT);
        CREATE TABLE stock_fundamentals(symbol TEXT PRIMARY KEY, trailing_pe REAL, price_to_book REAL,
            return_on_equity REAL, revenue_growth REAL, earnings_growth REAL, debt_to_equity REAL,
            market_cap REAL, piotroski_f_score INTEGER, dividend_yield REAL);
        CREATE TABLE v_dividend_yield(symbol TEXT PRIMARY KEY, regular_pct REAL, special_pct REAL);
        CREATE TABLE stock_scores(symbol TEXT, timeframe TEXT, score REAL, confidence REAL,
            classification TEXT, top_domain TEXT, PRIMARY KEY(symbol, timeframe));
        CREATE TABLE unified_recommendations(symbol TEXT, computed_at TEXT, unified_score REAL,
            classification TEXT);
        CREATE TABLE stock_factor_breakdown(symbol TEXT, timeframe TEXT, technical REAL,
            fundamental REAL, momentum REAL, valuation REAL, PRIMARY KEY(symbol, timeframe));
        CREATE TABLE screener_master(scan_id TEXT PRIMARY KEY, name TEXT, source TEXT,
            inferred_sentiment TEXT, inferred_category TEXT);
        CREATE TABLE trendlyne_screener_stocks(screener_id TEXT, symbol TEXT,
            PRIMARY KEY(screener_id, symbol));
        CREATE TABLE moneycontrol_screener_stocks(scan_id TEXT, mcsymbol TEXT, symbol TEXT,
            stock_name TEXT, PRIMARY KEY(scan_id, mcsymbol));
        CREATE TABLE quant_scores(symbol TEXT PRIMARY KEY, return_1w REAL, return_1m REAL,
            return_3m REAL, return_6m REAL, above_sma200 INTEGER, momentum_score REAL);
        CREATE TABLE news_articles(id TEXT PRIMARY KEY, title TEXT, summary TEXT, source TEXT,
            sentiment TEXT, category TEXT, url TEXT, symbols TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    """)
    conn.execute("INSERT INTO nse_stocks VALUES ('INFY','Infosys Ltd','IT','Software')")
    conn.execute("INSERT INTO nse_stocks VALUES ('HDFCBANK','HDFC Bank','Banking','Private Bank')")
    conn.execute("INSERT INTO stock_fundamentals VALUES ('INFY',22.5,4.2,35.0,12.0,15.0,0.1,750000000000,8,2.5)")
    conn.execute("INSERT INTO stock_fundamentals VALUES ('HDFCBANK',18.0,3.1,16.5,8.0,10.0,0.5,1200000000000,7,1.2)")
    conn.execute("INSERT INTO stock_scores VALUES ('INFY','long_term',82.0,0.85,'Strong Buy','Fundamental')")
    conn.execute("INSERT INTO stock_scores VALUES ('HDFCBANK','long_term',74.0,0.78,'Buy','Technical')")
    conn.execute("INSERT INTO stock_factor_breakdown VALUES ('INFY','long_term',75.0,88.0,70.0,80.0)")
    conn.execute("INSERT INTO stock_factor_breakdown VALUES ('HDFCBANK','long_term',80.0,72.0,65.0,68.0)")
    conn.execute("INSERT INTO quant_scores VALUES ('INFY',2.1,8.5,18.0,22.0,1,78.5)")
    conn.execute("INSERT INTO quant_scores VALUES ('HDFCBANK',1.5,5.0,12.0,18.0,1,65.0)")
    conn.commit()

    db_path = None
    for mod in ("sql_tool", "price_tool", "news_tool", "screener_tool", "market_tool"):
        db_path = patch_tool_connect(monkeypatch, importlib.import_module(f"tools.{mod}"), conn)
    db_path = patch_tool_connect(monkeypatch, importlib.import_module("semantic_evidence"), conn)
    return db_path


def _make_mock_llm(responses):
    """Create a mock LLM that returns given responses in sequence."""
    mock = MagicMock()
    side_effects = [MagicMock(content=r) for r in responses]
    mock.invoke.side_effect = side_effects
    return mock


def _reload_agent():
    """Reload agent module to get a fresh copy, returns the reloaded module."""
    import importlib, agent as ag
    importlib.reload(ag)
    return ag


def test_agent_stock_detail_intent(agent_db):
    """Agent correctly classifies stock_detail and calls SQL + price + news tools."""
    mock_llm = _make_mock_llm([
        '{"intent": "stock_detail", "stock_symbol": "INFY"}',   # classify_intent
        "Infosys is a leading IT company with PE 22.5 and ROE 35%.",  # synthesize_answer
    ])

    with patch("agent.get_llm", return_value=mock_llm):
        with patch("agent.get_live_price", return_value={"symbol": "INFY", "price": 1450.0, "change_pct": 1.5}):
            with patch("agent.web_search_stock", return_value=[]):
                with patch("agent.get_news_sentiment", return_value={"total": 0, "overall_sentiment": "Neutral", "headlines": []}):
                    from agent import build_graph
                    graph = build_graph(db_path=agent_db)
                    config = {"configurable": {"thread_id": "test-1"}}
                    result = graph.invoke(
                        {"messages": [HumanMessage(content="Tell me about Infosys")],
                         "intent": "", "stock_symbol": None, "retrieved_context": "", "sources": []},
                        config=config,
                    )

    assert result["intent"] == "stock_detail"
    assert result["stock_symbol"] == "INFY"
    assert "ontology:market-semantic-layer" in result["sources"]
    messages = result["messages"]
    assert len(messages) >= 2
    assert isinstance(messages[-1], AIMessage)
    assert "Infosys" in messages[-1].content


def test_agent_fundamental_filter_intent(agent_db):
    """Agent correctly classifies fundamental_filter and calls filter_stocks_by_fundamentals."""
    mock_llm = _make_mock_llm([
        '{"intent": "fundamental_filter", "stock_symbol": null}',  # classify_intent
        '{"pe_lt": 25, "pb_lt": 4, "roe_gt": 10, "min_score": 55}',  # extract filter params
        "Here are fundamentally strong undervalued stocks: HDFCBANK (PE: 18.0, ROE: 16.5%).",  # synthesize
    ])

    # Reload the agent module first so patches apply cleanly to the fresh module
    import importlib, agent as ag
    importlib.reload(ag)

    with patch("agent.get_llm", return_value=mock_llm):
        with patch("agent.web_search", return_value=[]):
            graph = ag.build_graph(db_path=agent_db)
            config = {"configurable": {"thread_id": "test-2"}}
            result = graph.invoke(
                {"messages": [HumanMessage(content="Which stocks are fundamentally strong but cheap?")],
                 "intent": "", "stock_symbol": None, "retrieved_context": "", "sources": []},
                config=config,
            )

    assert result["intent"] == "fundamental_filter"
    assert isinstance(result["messages"][-1], AIMessage)


def test_agent_general_intent_uses_web_search(agent_db):
    """Agent uses web_search for general queries."""
    mock_llm = _make_mock_llm([
        '{"intent": "general", "stock_symbol": null}',  # classify_intent
        "The FII/DII flow today shows net buying by FIIs.",  # synthesize
    ])

    web_results = [{"title": "FII flows", "snippet": "FIIs bought Rs 2000 Cr today", "url": "http://ex.com"}]

    # Reload first, then patch
    import importlib, agent as ag
    importlib.reload(ag)

    with patch("agent.get_llm", return_value=mock_llm):
        with patch("agent.web_search", return_value=web_results) as mock_ws:
            graph = ag.build_graph(db_path=agent_db)
            config = {"configurable": {"thread_id": "test-3"}}
            result = graph.invoke(
                {"messages": [HumanMessage(content="What is the FII DII flow today?")],
                 "intent": "", "stock_symbol": None, "retrieved_context": "", "sources": []},
                config=config,
            )

    assert result["intent"] == "general"
    assert isinstance(result["messages"][-1], AIMessage)
    # web_search should have been called
    assert mock_ws.called


def test_agent_state_persists_across_turns(agent_db):
    """Multi-turn: second message in same session can reference first."""
    mock_llm = _make_mock_llm([
        '{"intent": "stock_detail", "stock_symbol": "INFY"}',   # classify turn 1
        "Infosys has PE 22.5 and score 82.",                     # synthesize turn 1
        '{"intent": "general", "stock_symbol": null}',          # classify turn 2
        "As mentioned, Infosys score is 82 which is Strong Buy.",  # synthesize turn 2
    ])

    # Reload first, then patch
    import importlib, agent as ag
    importlib.reload(ag)

    with patch("agent.get_llm", return_value=mock_llm):
        with patch("agent.get_live_price", return_value={"symbol": "INFY", "price": 1450.0, "change_pct": 1.0}):
            with patch("agent.web_search_stock", return_value=[]):
                with patch("agent.web_search", return_value=[]):
                    with patch("agent.get_news_sentiment", return_value={"total": 0, "overall_sentiment": "Neutral", "headlines": []}):
                        graph = ag.build_graph(db_path=agent_db)
                        config = {"configurable": {"thread_id": "test-4"}}

                        # Turn 1
                        state1 = graph.invoke(
                            {"messages": [HumanMessage(content="Tell me about INFY")],
                             "intent": "", "stock_symbol": None, "retrieved_context": "", "sources": []},
                            config=config,
                        )
                        # Turn 2 — send a follow-up using same session
                        state2 = graph.invoke(
                            {"messages": [HumanMessage(content="What is its score?")],
                             "intent": "", "stock_symbol": None, "retrieved_context": "", "sources": []},
                            config=config,
                        )

    # Both turns should have AI responses
    assert isinstance(state1["messages"][-1], AIMessage)
    assert isinstance(state2["messages"][-1], AIMessage)


# The local model holds 8,192 tokens. A stock question built 36,435 characters (11,886 tokens) and
# returned HTTP 500 (AF-20261221-18). About 3 characters a token, leaving room for the answer.
PROMPT_LIMIT_CHARS = 19_500


def _stock_prompt(monkeypatch, news_count=8):
    """Run the stock-detail path over payloads sized like AGI's on 2026-12-21; return the prompt."""
    import agent

    checks = [{"check_id": f"passing-check-{i}", "status": "pass", "detail": "Latest row 0.1d old",
               "checked_at": 1797764166006} for i in range(31)]
    checks.append({"check_id": "failing-check", "status": "fail", "detail": "3d stale", "checked_at": 1797764166006})
    evidence = {
        "status": "ok",
        "decision": {"quality_snapshot": {"status": "fail", "checks": checks, "scope": "current"},
                     "model_versions": [{"name": "m" * 200}] * 4, "data_watermarks": {"session": "w" * 1400},
                     "decision_key": "k" * 57},
        "evidence": [{"evidence_key": f"component:{i}", "relation": "supports", "metric": "technical_score",
                      "value_json": '{"value": 50, "scale": "0-100"}', "note": "component score " * 6,
                      "source_table": "unified_recommendations", "source_ref": "AGI:2026-12-21" * 6}
                     for i in range(9)],
        "outcomes": [{"horizon_days": h, "note": "n" * 220} for h in (1, 5, 15)],
    }
    screeners = [{"screener_name": f"Screener number {i} " + "x" * 90, "source": "trendlyne",
                  "inferred_sentiment": "bullish", "inferred_category": "fundamental"} for i in range(35)]
    signals = {
        "symbol": "AGI",
        "unified_signals": [{"signal_date": "2026-12-21", "signal_source": "technical", "signal_type": "Bullish",
                             "entry_price": 700.0, "target_price": 750.0, "stop_loss": 680.0,
                             "confidence_score": None, "reasoning": "s" * 1000} for _ in range(10)],
        "technical_signals": [{"date": f"2026-12-{21 - i}", "rsi": 40 + i, "signals": ["p" * 60] * 5}
                              for i in range(5)],
        "confluence": {"confluence_score": 11.0, "screener_names": ["n" * 60] * 8, "trade_reasoning": "t" * 300},
    }
    payloads = {
        "get_stock_fundamentals": {"symbol": "AGI", "name": "AGI Greenpac", "note": "f" * 420},
        "get_live_price": {"price": 700.0},
        "get_stock_signals": signals,
        "get_screener_membership": screeners,
        "get_news_sentiment": {"total": news_count, "items": [{"title": "t" * 160} for _ in range(news_count)]},
        "get_quant_scores": [{"momentum_score": 1.0, "note": "q" * 260}],
        "get_unified_recommendation": {"classification": "Hold", "unified_score": 39.34, "note": "u" * 560},
        "get_decision_evidence": evidence,
        "web_search_stock": [],
    }
    for name, value in payloads.items():
        monkeypatch.setattr(agent, name, lambda *a, _v=value, **k: _v)
    monkeypatch.setattr(agent, "ontology_context", lambda _q, max_chars: {"pack": "o" * max_chars})
    monkeypatch.setattr(agent, "get_llm", lambda: None)
    seen = []
    monkeypatch.setattr(agent, "invoke_with_retry",
                        lambda _llm, prompt: seen.append(prompt) or MagicMock(content="answer"))

    state = {"messages": [MagicMock(content="Give me the stock profile of AGI")],
             "intent": "stock_detail", "stock_symbol": "AGI"}
    state.update(agent.execute_tools(state, db_path=None))
    agent.synthesize_answer(state)
    return seen[0]


def test_stock_prompt_fits_the_local_model(monkeypatch):
    prompt = _stock_prompt(monkeypatch)
    assert len(prompt) <= PROMPT_LIMIT_CHARS
    assert '"classification":"Hold"' in prompt
    assert '"total":35' in prompt and "Screener number 34 " not in prompt
    assert "failing-check" in prompt and "passing-check-0" not in prompt
    assert "component:8" in prompt, "the evidence rows must survive the trim, not be cut off the end"


def test_prompt_says_what_the_tables_it_read_hold(monkeypatch):
    prompt = _stock_prompt(monkeypatch)
    meaning = prompt.split("### What the tables below hold")[1].split("### Fundamentals")[0]
    for table in ("stock_fundamentals:", "unified_recommendations:", "quant_scores:"):
        assert table in meaning
    assert "Fractions, not percent" in meaning or "Overwritten" in meaning


def test_guardrails_survive_the_smaller_pack_that_makes_room_for_the_table_notes():
    import agent
    from ontology import ai
    report = ai.context_report(ai._default_ontology(), "stock profile of TCS",
                               max_chars=agent.ONTOLOGY_CHARS - 1400)
    assert report["guardrails_present"]


def test_long_signal_reasons_do_not_push_later_sections_off_the_end(monkeypatch):
    prompt = _stock_prompt(monkeypatch)
    for header in ("### Screener Memberships", "### News Sentiment", "### Quant Scores", "### Decision Evidence"):
        assert header in prompt
    assert '"date":"2026-12-21","rsi":40' in prompt
    assert "cut here to fit the model" not in prompt


def test_oversized_data_is_cut_visibly_and_keeps_the_verdict(monkeypatch):
    prompt = _stock_prompt(monkeypatch, news_count=500)
    assert len(prompt) <= PROMPT_LIMIT_CHARS
    assert '"classification":"Hold"' in prompt
    assert "cut here to fit the model" in prompt
