"""Tests for the semantic graph and decision-evidence layer."""
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from semantic_contracts import sync_ontology_contracts
from semantic_identity import _valid_isin, sync_identity
from semantic_evidence import (
    build_decision_evidence,
    decision_key,
    get_entity_neighborhood,
    link_claim_evidence,
    persist_decision_evidence_bundles,
    record_decision_outcome,
    record_market_claim,
    record_market_evidence,
    record_market_fact,
)


def _recommendation():
    return {
        "symbol": "RELIANCE",
        "computed_at": "2026-09-25",
        "generated_at": datetime(2026, 9, 25, 10, 0, tzinfo=timezone.utc),
        "unified_score": 78.0,
        "classification": "Buy",
        "timeframe": "LONG_TERM",
        "screener_stock_score": 82.0,
        "ml_score": 70.0,
        "confluence_score": 76.0,
        "technical_score": 64.0,
        "dl_score": None,
        "cs_score": 58.0,
        "breakout_score": 73.0,
        "smart_money_score": 52.0,
        "fundamental_score": 80.0,
        "bullish_screener_count": 8,
        "bearish_screener_count": 2,
        "engine_coverage_count": 6,
    }


def test_component_evidence_keeps_support_and_contradiction_separate():
    rows = build_decision_evidence(_recommendation())
    by_key = {row["evidence_key"]: row for row in rows}
    assert by_key["component:technical"]["relation"] == "supports"
    assert by_key["screener:direction-counts"]["relation"] == "supports"
    assert all(row["confidence_kind"] != "probability" for row in rows)
    assert all("trade_reasoning" not in row["note"] for row in rows)


def test_an_engine_without_weight_is_context_not_support():
    by_key = {row["evidence_key"]: row for row in build_decision_evidence(_recommendation())}
    for engine in ("screener", "cs", "breakout", "smart_money", "fundamental"):
        assert by_key[f"component:{engine}"]["relation"] == "context", engine
    assert by_key["component:confluence"]["relation"] == "supports"


def test_decision_evidence_persists_quality_and_watermark_snapshot(pg_db_conn):
    conn = pg_db_conn
    conn.execute("DELETE FROM market_claim_evidence")
    conn.execute("DELETE FROM market_claim")
    conn.execute("DELETE FROM market_evidence")
    conn.execute("DELETE FROM market_graph_edge")
    conn.execute("DELETE FROM market_graph_node")
    conn.execute("DELETE FROM market_decision_evidence")
    conn.execute("DELETE FROM market_decision_event")
    conn.execute("DELETE FROM market_data_watermark")
    conn.execute("DELETE FROM data_quality_results")
    conn.execute(
        "INSERT INTO data_quality_results (check_id, label, category, critical, status, detail, checked_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("semantic-test", "semantic test", "semantic", 1, "WARN", "test warning", 1),
    )
    conn.execute(
        "INSERT INTO market_data_watermark (dataset, partition_key, completeness_status, output_watermark) "
        "VALUES (?, ?, ?, ?)",
        ("stock_ohlcv", "ALL", "complete", "2026-09-25"),
    )

    rec = _recommendation()
    count = persist_decision_evidence_bundles(conn, [rec])
    record_decision_outcome(
        conn,
        decision=decision_key(rec),
        label_definition="path_barrier",
        horizon_days=5,
        outcome_status="resolved",
        return_pct=1.25,
        resolved_at="2026-09-30T10:00:00Z",
        source_table="signal_outcomes",
    )
    conn.commit()

    event = conn.execute("SELECT * FROM market_decision_event").fetchone()
    evidence = conn.execute("SELECT * FROM market_decision_evidence ORDER BY evidence_key").fetchall()
    outcome = conn.execute("SELECT * FROM market_decision_outcome").fetchone()
    claim = conn.execute("SELECT * FROM market_claim").fetchone()
    generic_evidence = conn.execute("SELECT * FROM market_evidence ORDER BY evidence_key").fetchall()
    claim_links = conn.execute("SELECT * FROM market_claim_evidence ORDER BY evidence_key").fetchall()
    assert count == 1
    assert event["decision_status"] == "advisory"
    assert event["knowledge_cutoff_kind"] == "generation_upper_bound"
    assert "unified_score_is_not_probability" in event["guardrails"]
    assert event["quality_snapshot"]["status"] == "warn"
    assert event["data_watermarks"]["status"] == "unknown"
    assert {row["relation"] for row in evidence} >= {"supports", "context"}
    assert claim["predicate"] == "canonical_recommendation"
    assert claim["claim_status"] == "inferred"
    assert claim["stance"] == "bullish"
    assert len(generic_evidence) == len(evidence)
    assert {row["relation"] for row in claim_links} >= {"supports", "context"}
    assert outcome["label_definition"] == "path_barrier"
    assert outcome["return_pct"] == 1.25


def test_watermark_snapshot_is_session_and_knowledge_bounded(pg_db_conn):
    from semantic_evidence import _watermark_snapshot

    conn = pg_db_conn
    conn.execute("DELETE FROM market_data_watermark")
    conn.executemany(
        "INSERT INTO market_data_watermark "
        "(dataset, partition_key, as_of, completeness_status, recorded_at) "
        "VALUES (?, ?, CAST(? AS timestamptz), ?, CAST(? AS timestamptz))",
        [
            ("stock_ohlcv", "2026-09-24", "2026-09-24", "complete", "2026-09-24T10:00:00Z"),
            ("stock_ohlcv", "2026-09-25", "2026-09-25", "complete", "2026-09-25T09:00:00Z"),
            ("stock_ohlcv", "2026-09-26", "2026-09-26", "complete", "2026-09-25T09:00:00Z"),
            ("feature_store", "2026-09-25", "2026-09-25", "complete", "2026-09-25T11:00:00Z"),
            ("technical_signals", "ALL", "2026-09-26", "complete", "2026-09-25T09:00:00Z"),
        ],
    )
    report = _watermark_snapshot(
        conn, session="2026-09-25", known_at="2026-09-25T10:00:00Z",
    )
    assert set(report["datasets"]) == {"stock_ohlcv"}
    assert len(report["datasets"]["stock_ohlcv"]) == 1
    assert report["datasets"]["stock_ohlcv"][0]["partition_key"] == "2026-09-25"
    assert report["status"] == "unknown"
    assert report["reported_status"] == "complete"


def test_ranker_watermark_does_not_use_output_as_expected_universe(pg_db_conn):
    conn = pg_db_conn
    conn.execute("DELETE FROM market_decision_evidence")
    conn.execute("DELETE FROM market_decision_event")
    conn.execute("DELETE FROM market_data_watermark")
    persist_decision_evidence_bundles(conn, [_recommendation()])
    row = conn.execute(
        "SELECT expected_rows, accepted_rows, completeness_status FROM market_data_watermark "
        "WHERE dataset = 'unified_recommendations'"
    ).fetchone()
    assert row["expected_rows"] is None
    assert row["accepted_rows"] == 1
    assert row["completeness_status"] == "unknown"


def test_ranker_watermark_uses_independent_candidate_universe(pg_db_conn):
    conn = pg_db_conn
    conn.execute("DELETE FROM market_decision_evidence")
    conn.execute("DELETE FROM market_decision_event")
    conn.execute("DELETE FROM market_data_watermark")
    persist_decision_evidence_bundles(
        conn, [_recommendation()], expected_symbols={"RELIANCE", "INFY"},
    )
    row = conn.execute(
        "SELECT expected_rows, accepted_rows, rejected_rows, completeness_status "
        "FROM market_data_watermark WHERE dataset = 'unified_recommendations'"
    ).fetchone()
    assert tuple(row[key] for key in ("expected_rows", "accepted_rows", "rejected_rows")) == (2, 1, 1)
    assert row["completeness_status"] == "partial"


def test_ranker_watermark_records_a_completely_missing_output_batch(pg_db_conn):
    pg_db_conn.execute("DELETE FROM market_data_watermark")
    rec = _recommendation()
    with pytest.raises(ValueError, match="explicit batch context"):
        persist_decision_evidence_bundles(pg_db_conn, [], expected_symbols={"RELIANCE", "INFY"})
    assert persist_decision_evidence_bundles(
        pg_db_conn, [], expected_symbols={"RELIANCE", "INFY"},
        batch_session=rec["computed_at"], batch_generated_at=rec["generated_at"],
    ) == 0
    row = pg_db_conn.execute(
        "SELECT expected_rows, accepted_rows, rejected_rows, completeness_status "
        "FROM market_data_watermark WHERE dataset = 'unified_recommendations'"
    ).fetchone()
    assert tuple(row[key] for key in ("expected_rows", "accepted_rows", "rejected_rows")) == (2, 0, 2)
    assert row["completeness_status"] == "partial"


def test_independent_output_universe_cannot_merge_different_generations(pg_db_conn):
    first = _recommendation()
    second = {**first, "symbol": "INFY", "generated_at": "2026-09-25T11:00:00+00:00"}
    with pytest.raises(ValueError, match="single generation"):
        persist_decision_evidence_bundles(
            pg_db_conn, [second, first], expected_symbols={"RELIANCE", "INFY"},
        )


def test_incomplete_recommendation_evidence_is_not_silently_skipped(pg_db_conn):
    rec = _recommendation()
    del rec["generated_at"]
    with pytest.raises(ValueError, match="Missing recommendation evidence fields"):
        persist_decision_evidence_bundles(pg_db_conn, [rec], expected_symbols={"RELIANCE"})


def test_decision_evidence_excludes_post_generation_quality_and_models(pg_db_conn):
    pg_db_conn.execute("DELETE FROM market_decision_evidence")
    pg_db_conn.execute("DELETE FROM market_decision_event")
    pg_db_conn.execute("DELETE FROM data_quality_results")
    pg_db_conn.execute("DELETE FROM model_registry")
    rec = _recommendation()
    for name, instant in (("before", "2026-09-25T09:00:00+00:00"), ("after", "2026-09-25T11:00:00+00:00")):
        pg_db_conn.execute(
            "INSERT INTO data_quality_results (check_id, label, category, critical, status, detail, checked_at) "
            "VALUES (?, ?, 'semantic', 1, 'FAIL', 'cutoff control', ?)",
            [name, name, int(datetime.fromisoformat(instant).timestamp() * 1000)],
        )
        pg_db_conn.execute(
            "INSERT INTO model_registry (model_name, model_version, model_type, is_active, trained_at) "
            "VALUES (?, 'cutoff-control', 'test', 1, CAST(? AS timestamptz))",
            [name, instant],
        )
    persist_decision_evidence_bundles(pg_db_conn, [rec])
    event = pg_db_conn.execute("SELECT quality_snapshot, model_versions FROM market_decision_event").fetchone()
    assert (
        [check["check_id"] for check in event["quality_snapshot"]["checks"]],
        [model["model_name"] for model in event["model_versions"]],
    ) == (["before"], ["before"])
    assert event["quality_snapshot"]["scope"] == "current_results_before_cutoff_not_full_history"
    assert event["model_versions"][0]["activation_history_verified"] is False


def test_graph_fact_claim_and_evidence_round_trip(pg_db_conn):
    conn = pg_db_conn
    conn.execute("DELETE FROM market_claim_evidence")
    conn.execute("DELETE FROM market_claim")
    conn.execute("DELETE FROM market_evidence")
    conn.execute("DELETE FROM market_graph_edge")
    conn.execute("DELETE FROM market_graph_node")

    record_market_evidence(
        conn,
        evidence_key="news:reliance:1",
        source_type="news",
        source_ref="news_sentiment_items:1",
        content={"headline": "Reliance results beat expectations"},
        available_at="2026-09-25T09:00:00Z",
        extraction_method="fixture",
        quality_status="candidate",
    )
    record_market_fact(
        conn,
        assertion_key="fact:reliance:results-beat",
        from_node={
            "node_key": "INFY:RELIANCE",
            "node_type": "instrument",
            "label": "Reliance Industries",
            "canonical_symbol": "RELIANCE",
        },
        predicate="has_earnings_observation",
        object_value={"status": "beat"},
        source="news_sentiment_items",
        source_ref="news_sentiment_items:1",
        available_at="2026-09-25T09:00:00Z",
    )
    record_market_claim(
        conn,
        claim_key="claim:reliance:results-positive",
        subject_node={
            "node_key": "INFY:RELIANCE",
            "node_type": "instrument",
            "label": "Reliance Industries",
            "canonical_symbol": "RELIANCE",
        },
        predicate="earnings_direction",
        object_value={"direction": "positive"},
        method="fixture-claim",
        stance="bullish",
        claim_status="inferred",
        available_at="2026-09-25T09:00:00Z",
        source="news_sentiment_items",
    )
    link_claim_evidence(conn, "claim:reliance:results-positive", "news:reliance:1", "supports")
    conn.commit()

    neighborhood = get_entity_neighborhood(conn, "INFY:RELIANCE", "instrument")
    assert neighborhood["status"] == "ok"
    assert neighborhood["outgoing"][0]["predicate"] == "has_earnings_observation"
    claim = conn.execute("SELECT * FROM market_claim WHERE claim_key = ?", ("claim:reliance:results-positive",)).fetchone()
    assert claim["claim_status"] == "inferred"
    assert conn.execute("SELECT count(1) AS n FROM market_claim_evidence").fetchone()["n"] == 1


def test_ontology_contracts_materialize_cards_and_feature_guardrails(pg_db_conn):
    from ontology import build_ontology

    result = sync_ontology_contracts(conn=pg_db_conn)
    pg_db_conn.commit()
    assert result["status"] == "ok"
    assert result["datasets"] >= 45
    assert result["features"] >= 200
    actual = pg_db_conn.execute(
        "SELECT dataset FROM market_data_contract WHERE active = TRUE"
    ).fetchall()
    assert {row["dataset"] for row in actual} == {card.table for card in build_ontology().cards}
    row = pg_db_conn.execute(
        "SELECT usable_as_feature, is_label, leakage_risk FROM semantic_feature_definition WHERE property_name = ?",
        ("win_probability",),
    ).fetchone()
    assert row["usable_as_feature"] is False
    assert row["is_label"] is False
    assert row["leakage_risk"] == "high"
    old = pg_db_conn.execute(
        "SELECT count(1) AS n FROM market_data_contract "
        "WHERE dataset = ? AND version <> ? AND active = TRUE",
        ("stock_ohlcv", build_ontology().version),
    ).fetchone()
    assert old["n"] == 0


def test_owned_contract_transaction_rolls_back_on_failure(monkeypatch):
    import pytest
    import semantic_contracts

    class BrokenConnection:
        committed = False
        rolled_back = False
        closed = False

        def execute(self, *args):
            raise RuntimeError("fixture write failure")

        def commit(self):
            self.committed = True

        def rollback(self):
            self.rolled_back = True

        def close(self):
            self.closed = True

    conn = BrokenConnection()
    monkeypatch.setattr(semantic_contracts, "connect", lambda: conn)
    monkeypatch.setattr(semantic_contracts, "contract_schema_available", lambda c: True)
    with pytest.raises(RuntimeError, match="fixture write failure"):
        sync_ontology_contracts()
    assert conn.rolled_back and conn.closed
    assert not conn.committed



def _seed_identity_master(conn):
    conn.execute("DELETE FROM nse_stocks")
    conn.execute(
        "INSERT INTO nse_stocks (symbol, name, sector, industry, isin, listing_date, exchange, status, mcsymbol, tlid, stockid, companyid, tickertape_sid, fincode, scripcode, last_updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, now())",
        ("AAA", "Alpha Limited", "IT", "Software", "INE877I01016", "2020-01-01", "NSE", "ACTIVE", "MC", "11", "101", "201", "AAA", "301", "500001"),
    )
    conn.execute(
        "INSERT INTO nse_stocks (symbol, name, sector, industry, isin, listing_date, exchange, status, mcsymbol, last_updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, now())",
        ("BBB", "Beta Limited", "Banking", "Bank", None, "2021-01-01", "NSE", "ACTIVE", "MC",),
    )


def test_identity_sync_uses_isin_and_keeps_provisionals_separate(pg_db_conn):
    conn = pg_db_conn
    for table in (
        "market_identifier_gap", "market_identifier", "market_listing",
        "market_instrument", "market_issuer", "market_graph_edge", "market_graph_node",
    ):
        conn.execute("DELETE FROM " + table)
    _seed_identity_master(conn)
    result = sync_identity(conn=conn)
    conn.commit()

    assert result["master_rows"] == 2
    assert result["instruments_with_isin"] == 1
    assert result["provisional_instruments"] == 1
    alpha = conn.execute("SELECT * FROM market_instrument WHERE isin = ?", ("INE877I01016",)).fetchone()
    beta = conn.execute("SELECT * FROM market_instrument WHERE name = ?", ("Beta Limited",)).fetchone()
    assert alpha["identity_basis"] == "isin"
    assert beta["identity_basis"] == "provisional_symbol"
    assert alpha["issuer_id"] != beta["issuer_id"]
    gap = conn.execute("SELECT * FROM market_identifier_gap WHERE provider = ?", ("moneycontrol",)).fetchone()
    assert gap is not None
    assert len(gap["candidate_instrument_ids"]) == 2
    edges = conn.execute("SELECT predicate FROM market_graph_edge WHERE source = 'nse_stocks'").fetchall()
    assert {row["predicate"] for row in edges} == {"ISSUES", "LISTED_AS"}


# AF-20261119-25: market_identifier only ever added mappings, so ids nse_stocks stopped carrying (LTM/BI/UEL had
# inherited Loyal Textile's / Britannia's / Unicommerce's ids, AF-20261119-11; 52 shared MC codes, AF-20261118-06)
# stayed 'verified' and current forever. Two symbols on one ISIN (LTIM -> LTM rename) must keep both rows' ids.
def test_identity_sync_retires_ids_the_master_no_longer_carries(pg_db_conn):
    conn = pg_db_conn
    for table in ("market_identifier_gap", "market_identifier", "market_listing",
                  "market_instrument", "market_issuer", "market_graph_edge", "market_graph_node"):
        conn.execute("DELETE FROM " + table)
    conn.execute("DELETE FROM nse_stocks")
    ins = ("INSERT INTO nse_stocks (symbol, name, isin, exchange, status, tlid, last_updated) "
           "VALUES (?, ?, ?, 'NSE', ?, ?, now())")
    conn.execute(ins, ("LTM", "LTIMindtree Limited", "INE214T01019", "ACTIVE", "2668"))
    conn.execute(ins, ("LTIM", "LTIMindtree Limited", "INE214T01019", "INACTIVE", "4596"))
    sync_identity(conn=conn)
    conn.execute("UPDATE nse_stocks SET tlid = '9999' WHERE symbol = 'LTM'")
    sync_identity(conn=conn)
    conn.commit()

    def state(value):
        return conn.execute(
            "SELECT mapping_status, valid_to FROM market_identifier WHERE provider = 'trendlyne' AND identifier_value = ?",
            (value,)).fetchone()
    old = state("2668")
    assert old["mapping_status"] == "rejected" and old["valid_to"] is not None
    for current in ("9999", "4596"):
        row = state(current)
        assert row["mapping_status"] == "verified" and row["valid_to"] is None, current


def test_identity_drift_reports_source_changes_without_repairing_projection(pg_db_conn):
    from semantic_identity import audit_identity_drift

    conn = pg_db_conn
    for table in ("market_identifier_gap", "market_identifier", "market_listing",
                  "market_instrument", "market_issuer", "market_graph_edge", "market_graph_node"):
        conn.execute("DELETE FROM " + table)
    _seed_identity_master(conn)
    sync_identity(conn=conn)
    assert audit_identity_drift(conn=conn)["status"] == "complete"
    conn.execute("UPDATE nse_stocks SET tlid = '9999' WHERE symbol = 'AAA'")
    report = audit_identity_drift(conn=conn)
    assert report["status"] == "partial"
    assert report["missing_count"] == report["unexpected_count"] == 1
    assert report["missing"][0]["identifier_value"] == "9999"
    assert report["unexpected"][0]["identifier_value"] == "11"
    assert report["provider_ids_live_verified"] is False
    stored = conn.execute(
        "SELECT identifier_value FROM market_identifier WHERE provider = 'trendlyne'"
    ).fetchall()
    assert {row["identifier_value"] for row in stored} == {"11"}


def test_migration_and_schema_snapshot_declare_the_same_semantic_tables(pg_schema):
    conn, schema = pg_schema
    root = Path(__file__).resolve().parents[3]
    migration = (root / "migrations" / "20260925120000_market-semantic-decision-layer.sql").read_text(encoding="utf-8")
    snapshot = (root / "db" / "schema.postgres.sql").read_text(encoding="utf-8")
    # the snapshot quotes identifiers ("market_x"); the migration does not
    pattern = r'CREATE TABLE IF NOT EXISTS "?(market_[a-z_]+)"?'
    migration_names = re.findall(pattern, migration)
    snapshot_names = re.findall(pattern, snapshot)
    # Set inclusion, not list equality: the snapshot legitimately carries other market_* tables
    # this migration never declared (market_breadth, market_holidays, ...), in whatever order
    # schema.postgres.sql happens to list them. What must never happen is a table this migration
    # creates being absent from the snapshot (AF-20260927-01) — that's the actual deploy-drift bug.
    missing = [t for t in migration_names if t not in snapshot_names]
    assert not missing, f"declared in the migration but missing from db/schema.postgres.sql: {missing}"
    cursor = conn.cursor()
    cursor.execute(migration)
    conn.commit()
    count = cursor.execute(
        "SELECT count(1) AS n FROM information_schema.tables "
        "WHERE table_schema = current_schema() AND table_name LIKE 'market\\_%'"
    )
    assert cursor.fetchone()[0] >= len(migration_names)


def test_isin_checksum_rejects_sentinel_or_malformed_value():
    assert _valid_isin("INE877I01016") == "INE877I01016"
    assert _valid_isin("ZZZ555Z55555") is None
    assert _valid_isin("INE000A01017") is None


# ── available_at is first-write-wins (AF-20260927-10) ────────────────────────────────────────
# available_at records when a fact became KNOWABLE to this platform. Every writer here used to
# list it in ON CONFLICT DO UPDATE SET, so an ordinary refresh moved it -- which silently
# destroys the only column that makes a bitemporal `as_of` read meaningful, and does so in a way
# no freshness or NULL check can see (the column stays 100% populated). It is not repairable
# after the fact: you cannot reconstruct when you first knew something once it is overwritten.
#
# Both halves of each assertion matter. Checking only that available_at held still would pass
# vacuously if the second write were a no-op, so every case also asserts that a MUTABLE column
# really did change -- proving the upsert executed and that available_at survived it specifically.
def test_available_at_is_immutable_across_refreshes(pg_db_conn):
    conn = pg_db_conn
    conn.execute("DELETE FROM market_claim_evidence")
    conn.execute("DELETE FROM market_claim")
    conn.execute("DELETE FROM market_evidence")
    conn.execute("DELETE FROM market_graph_edge")
    conn.execute("DELETE FROM market_graph_node")

    first, second = "2026-09-25T09:00:00Z", "2026-09-26T15:30:00Z"

    def write(available_at: str, marker: str) -> None:
        """One full round of every writer that carries available_at, at the same keys."""
        record_market_evidence(
            conn,
            evidence_key="news:reliance:immutability",
            source_type="news",
            source_ref=f"news_sentiment_items:{marker}",
            content={"headline": marker},
            available_at=available_at,
            extraction_method="fixture",
            quality_status=marker,
        )
        record_market_fact(
            conn,
            assertion_key="fact:reliance:immutability",
            from_node={
                "node_key": "INE002A01018:RELIANCE",
                "node_type": "instrument",
                "label": marker,
                "canonical_symbol": "RELIANCE",
            },
            predicate="has_earnings_observation",
            object_value={"status": marker},
            source="news_sentiment_items",
            source_ref=f"news_sentiment_items:{marker}",
            available_at=available_at,
        )
        record_market_claim(
            conn,
            claim_key="claim:reliance:immutability",
            subject_node={
                "node_key": "INE002A01018:RELIANCE",
                "node_type": "instrument",
                "label": marker,
                "canonical_symbol": "RELIANCE",
            },
            predicate="earnings_direction",
            object_value={"direction": marker},
            method=marker,
            stance="bullish",
            claim_status=marker,
            available_at=available_at,
            source="news_sentiment_items",
        )

    write(first, "original")
    write(second, "refreshed")
    conn.commit()

    cases = (
        ("market_evidence", "evidence_key", "news:reliance:immutability", "quality_status"),
        ("market_graph_node", "node_key", "INE002A01018:RELIANCE", "label"),
        ("market_graph_edge", "assertion_key", "fact:reliance:immutability", "source_ref"),
        ("market_claim", "claim_key", "claim:reliance:immutability", "method"),
    )
    for table, key_col, key_val, mutable_col in cases:
        row = conn.execute(
            f"SELECT available_at, {mutable_col} FROM {table} WHERE {key_col} = ?", (key_val,)
        ).fetchone()
        assert row is not None, f"{table} row missing -- the fixture never wrote it"
        # The refresh landed (non-vacuity): without this, a no-op second write would pass.
        # Substring, not equality -- some of these columns are prefixed (source_ref is
        # "news_sentiment_items:<marker>"), and what matters is that the marker moved.
        assert "refreshed" in str(row[mutable_col]), (
            f"{table}.{mutable_col} is {row[mutable_col]!r}, still the original write -- this case "
            f"proves nothing about available_at because the upsert did not run"
        )
        # ...and available_at did NOT move with it.
        assert row["available_at"].day == 25, (
            f"{table}.available_at moved to day {row['available_at'].day} on refresh -- it must be "
            f"first-write-wins, or every bitemporal as_of read over this table is unsound"
        )


def test_no_writer_puts_available_at_back_into_a_do_update_set(pg_db_conn):
    """Source-derived guard: the behavioural test above can only cover writers it calls.

    This one covers every writer in both modules, including ones added later -- the identity
    upserts (market_issuer/instrument/listing/identifier) are only reachable through a full
    sync_identity() run, so a source scan is the cheaper and more complete guard for them.
    Derived from the source, never a hand-listed allowlist.
    """
    root = Path(__file__).resolve().parents[1]
    scanned = 0
    for name in ("semantic_evidence.py", "semantic_identity.py"):
        text = (root / name).read_text(encoding="utf-8")
        # Non-vacuity: these modules must actually contain upserts, or the scan proves nothing.
        blocks = re.findall(r"DO UPDATE SET(.*?)(?:\"\"\"|RETURNING)", text, re.DOTALL)
        assert blocks, f"{name}: found no DO UPDATE SET blocks -- the scan is vacuous"
        scanned += len(blocks)
        for block in blocks:
            assert "available_at" not in block, (
                f"{name}: a writer lists available_at in ON CONFLICT DO UPDATE SET. That makes the "
                f"provenance column a last-seen timestamp and breaks bitemporal reads "
                f"(AF-20260927-10). Leave it out of the update list -- first write wins."
            )
    assert scanned >= 8, f"expected to scan the known upserts, only found {scanned}"

