import os
import sys
from pathlib import Path

# Add src/server to import path for db_compat
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from db_compat import connect

# Dead SQLite-era parameter, NOT a live file path. Every chatbot tool's `_connect(db_path)`
# ignores its argument and returns db_compat.connect() (Postgres) -- see tests/chatbot/conftest.py,
# which documents the same no-op. Retained only because ~30 agent.py call sites and the chatbot
# test suite still thread the argument; the old "database.sqlite" default made a decommissioned
# file look load-bearing and nearly caused it to be treated as live (AF-20260910-14).
DB_PATH = os.getenv("DB_PATH", "<unused:postgres-only>")
CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "src/server/chatbot/chroma_store")


def get_chroma_client():
    import chromadb
    return chromadb.PersistentClient(path=CHROMA_DIR)


def get_embedding_fn():
    # Must match the function ingest.get_embedding_fn() records on the collection (ONNX MiniLM,
    # torch-free; see there) or chroma refuses to open it.
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
    return ONNXMiniLM_L6_V2()


def get_screener_stocks(scan_id: str, db_path: str = DB_PATH) -> list[dict]:
    """Fetch constituent stocks for a screener id, with the official ranking."""
    conn = connect()

    rows = conn.execute("""
        SELECT tss.symbol, ns.name, ns.sector,
               ur.unified_score, ur.classification
        FROM trendlyne_screener_stocks tss
        JOIN nse_stocks ns ON tss.symbol = ns.symbol
        LEFT JOIN unified_recommendations ur ON ur.symbol = tss.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        WHERE tss.screener_id = ?
        UNION
        SELECT mss.symbol, ns.name, ns.sector,
               ur.unified_score, ur.classification
        FROM moneycontrol_screener_stocks mss
        JOIN nse_stocks ns ON mss.symbol = ns.symbol
        LEFT JOIN unified_recommendations ur ON ur.symbol = mss.symbol
             AND ur.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
        WHERE mss.scan_id = ?
        ORDER BY unified_score DESC NULLS LAST, symbol
        LIMIT 30
    """, (scan_id, scan_id)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def search_screener(query: str, top_k: int = 3, db_path: str = DB_PATH) -> list[dict]:
    """
    Semantic search over screener names/descriptions using ChromaDB,
    then return each matched screener's constituent stocks.
    Falls back to SQL LIKE search if ChromaDB is empty.
    """
    client = get_chroma_client()
    ef = get_embedding_fn()
    col = client.get_or_create_collection("screener_descriptions", embedding_function=ef)

    if col.count() == 0:
        conn = connect()
        term = f"%{query}%"
        screeners = conn.execute(
            "SELECT scan_id, name, source, inferred_sentiment FROM screener_master WHERE name LIKE ? LIMIT ?",
            (term, top_k),
        ).fetchall()
        conn.close()
        return [
            {
                "screener_name": r["name"],
                "source": r["source"],
                "sentiment": r["inferred_sentiment"],
                "source_ref": f"screener_master:{r['source']}:{r['scan_id']}",
                "entity_type": "candidate_generator",
                "content_kind": "vendor_screener",
                "stocks": get_screener_stocks(r["scan_id"], db_path),
            }
            for r in screeners
        ]

    result = col.query(query_texts=[query], n_results=top_k)
    metadatas = result["metadatas"][0] if result["metadatas"] else []

    return [
        {
            "screener_name": meta.get("name", ""),
            "source": meta.get("source", ""),
            "scan_id": meta.get("scan_id", ""),
            "source_ref": meta.get("source_ref", f"screener_master:{meta.get('source', '')}:{meta.get('scan_id', '')}"),
            "entity_type": meta.get("entity_type", "candidate_generator"),
            "content_kind": meta.get("content_kind", "vendor_screener"),
            "stocks": get_screener_stocks(meta["scan_id"], db_path) if meta.get("scan_id") else [],
        }
        for meta in metadatas
    ]
