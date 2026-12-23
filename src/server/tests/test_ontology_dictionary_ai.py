"""
The agent surfaces (describe, search, context pack) must read the per-table dictionary, not only
the ~87 cards. Before 2026-12-22 an agent asking about any of the ~190 dictionary-only tables got
"Unknown concept" and no caveat, so it could join synthetic rows (bulk_deals) or train on a table
the dictionary marks forbidden without being told.
"""
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from ontology import ai, search
from ontology.definitions import build_ontology


@pytest.fixture(scope="module")
def onto():
    return build_ontology()


def test_describe_a_dictionary_only_table_carries_purpose_and_caveat(onto):
    assert onto.card_by_table("bulk_deals") is None  # the case this test exists for
    text = ai.describe(onto, "bulk_deals", max_chars=4000)
    assert not text.startswith("Unknown concept")
    assert "block_deals is the live replacement" in text
    assert "training: forbidden" in text
    assert "seed or test data" in text


def test_card_text_falls_back_to_the_dictionary(onto):
    """`ontology card <table>` and every card_block caller go through data_card_text."""
    assert "TABLE equisense_results (data dictionary" in ai.data_card_text(onto, "equisense_results", max_chars=4000)
    assert "no data card" in ai.data_card_text(onto, "no_such_table").lower()


def test_describe_a_dictionary_column(onto):
    text = ai.describe(onto, "bulk_deals.clientName")
    assert "Counterparty name" in text and "synthetic" in text


def test_search_finds_a_dictionary_only_table_by_its_purpose(onto):
    hits = search.search(onto, "bulk deal client name", limit=10)
    assert any(h.kind == "table" and h.name == "bulk_deals" for h in hits)


def test_carded_tables_are_not_indexed_twice(onto):
    hits = search.search(onto, "block_deals", kinds=("card", "table"), limit=10)
    assert [h.kind for h in hits if h.name == "block_deals"] == ["card"]


def test_guardrails_steer_market_sql_to_the_semantic_views(onto):
    """CLAUDE.md: prefer semantic.* views and filter symbol plus a date range; agents read only the pack."""
    pack = ai.context_pack(onto, "daily close price of RELIANCE", max_chars=4000)
    assert "semantic.equity_daily" in pack and "date range" in pack


def test_purpose_and_caveat_survive_the_chatbots_real_budget(onto):
    """chatbot/agent.py asks for max_chars=3200 with the default per-hit budget (520)."""
    pack = ai.context_pack(onto, "bulk_deals", max_chars=3200)
    assert "block_deals is the live replacement" in pack
    assert "seed or test data" in pack


def test_context_pack_for_a_dictionary_only_table_carries_its_training_use(onto):
    pack = ai.context_pack(onto, "bulk_deals clientName", max_chars=4000)
    assert "bulk_deals" in pack and "training: forbidden" in pack
