"""The chatbot forgets the oldest conversations instead of keeping all of them (AF-20261222-45)."""
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage

import agent


def _ask(graph, session, text):
    return graph.invoke(
        {"messages": [HumanMessage(content=text)], "intent": "", "stock_symbol": None, "sector": None,
         "retrieved_context": "", "sources": []},
        {"configurable": {"thread_id": session}},
    )


def test_only_the_most_recent_conversations_stay_in_memory(monkeypatch):
    monkeypatch.setattr(agent, "MAX_CONVERSATIONS", 3, raising=False)
    with patch.object(agent, "classify_intent", lambda s: {"intent": "general"}), \
         patch.object(agent, "execute_tools", lambda s, db_path=None: {"retrieved_context": ""}), \
         patch.object(agent, "synthesize_answer", lambda s: {"messages": [AIMessage(content="ok")]}):
        graph = agent.build_graph(":memory:")
        for n in range(3):
            _ask(graph, f"s{n}", "first")
        _ask(graph, "s0", "second")
        for n in range(3, 5):
            _ask(graph, f"s{n}", "first")
        kept = graph.checkpointer
        assert set(kept.storage) == {"s0", "s3", "s4"}
        assert {key[0] for key in kept.blobs} == {"s0", "s3", "s4"}
        assert len(_ask(graph, "s0", "third")["messages"]) == 6
