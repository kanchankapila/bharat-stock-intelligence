"""Live-datasource test for equisense_fetcher.py (CLAUDE.md, "Adding a New Data Source").

Skipped by default; opt in with RUN_LIVE_DATASOURCE_TESTS=1. Never runs in CI. One request per family.
"""
import math
import os
import re
import sys

import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import equisense_fetcher as eq
from live_datasource_helpers import assert_non_empty_response

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261212120000_equisense-tables.sql")
ISIN_RE = re.compile(r"^IN[A-Z0-9]{10}$")


def _session():
    s = requests.Session()
    s.headers.update(eq.HEADERS)
    return s


def _db():
    con = pg_memory_conn()
    sql = re.sub(r"--[^\n]*", "", open(MIGRATION, encoding="utf-8").read())
    for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
        con.execute(stmt)
    con.commit()
    return con


@pytest.mark.live_datasource
class TestEquisenseLiveDataSource:
    @pytest.mark.parametrize("name", ["results", "concalls", "filings"])
    def test_one_page_parses_stores_and_reads_back_ml_usable(self, name):
        src = eq.SOURCES[name]
        payload = eq.fetch_page(_session(), src["path"],
                                {"page": 0, "pageSize": eq.PAGE_SIZE, **src["variants"][0]})
        assert_non_empty_response(payload["content"], f"{name} page 0")
        assert len(payload["content"]) <= eq.PAGE_SIZE, "vendor pageSize clamp changed"

        isin_map = eq.load_isin_map()
        assert isin_map
        rows = [r for r in (src["parse"](x, isin_map) for x in payload["content"]) if r]
        assert len(rows) >= 0.9 * len(payload["content"]), "most rows should parse"
        assert all(ISIN_RE.match(r["isin"]) for r in rows), "isin column must hold real ISINs"
        resolved = [r for r in rows if r["symbol"]]
        assert resolved, "no row resolved to an nse_stocks symbol"
        assert all(r["symbol"] == r["symbol"].upper() and " " not in r["symbol"] for r in resolved)

        con = _db()
        assert eq.store(con, src["table"], rows) == len(rows)
        n = con.execute(f"SELECT count(*) FROM {src['table']}").fetchone()[0]
        assert n == len({(r["id"], r["content_hash"]) for r in rows})
        stamp = con.execute(f"SELECT max({src['stamp']}) FROM {src['table']}").fetchone()[0]
        assert stamp is not None, f"{src['stamp']} (the vendor's own event time) is empty"
        for col in ("revenue", "profit_after_tax", "impact_score", "opm"):
            if col in eq.COLS[src["table"]]:
                vals = [r[0] for r in con.execute(f"SELECT {col} FROM {src['table']}").fetchall() if r[0] is not None]
                assert all(math.isfinite(v) for v in vals)

    def test_results_announcement_is_not_after_the_exchange_broadcast_it_describes(self):
        """The vendor's epoch is kept as provenance because it was never later than NSE's first broadcast
        (2,263 ISINs, Q2 FY27). A row announced in the future would mean the field changed meaning."""
        payload = eq.fetch_page(_session(), "discover/results/glance", {"page": 0, "pageSize": 5})
        from datetime import datetime, timezone
        for raw in payload["content"]:
            assert eq._ts(raw["resultAnnouncementEpoch"]) <= datetime.now(timezone.utc)
