"""Live-datasource test for cmots_quarterly_fetcher.py (CLAUDE.md, "Adding a New Data Source").

Skipped by default; opt in with RUN_LIVE_DATASOURCE_TESTS=1. Never runs in CI. Three requests: one list page, one
statement, one empty-statement check. The company is taken from the vendor's own list, never a hardcoded code.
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

import cmots_quarterly_fetcher as cq  # noqa: E402
from live_datasource_helpers import assert_looks_like_ticker, assert_non_empty_response  # noqa: E402

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261222100000_cmots-quarterly-results.sql")


def _session():
    s = requests.Session()
    s.headers.update(cq.HEADERS)
    return s


def _db():
    con = pg_memory_conn()
    sql = re.sub(r"--[^\n]*", "", open(MIGRATION, encoding="utf-8").read())
    for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
        if not stmt.upper().startswith("ALTER TABLE NSE_STOCKS"):
            con.execute(stmt)
    con.commit()
    return con


@pytest.mark.live_datasource
def test_a_listed_company_resolves_parses_stores_and_reads_back():
    session = _session()
    resp = session.get(cq.LIST_URL, params={"perPage": 20, "currentPage": 1}, timeout=40)
    assert_non_empty_response(resp.json()["data"]["dataList"], "market-scans/stocks")
    company = next(r for r in resp.json()["data"]["dataList"] if r["exchange"] == "nse" and r["isin"])

    basis = "C"
    status, parsed = cq.fetch_quarterly(session, int(company["coCode"]), basis, 8)
    if status == "empty":
        basis = "S"
        status, parsed = cq.fetch_quarterly(session, int(company["coCode"]), basis, 8)
    assert status == "ok", f"{company['symbol']} ({company['coCode']}): {status} {parsed}"
    assert len(parsed["quarters"]) >= 4, "a listed company has at least a year of quarters"
    latest = max(parsed["quarters"])
    assert latest.year >= 2026, f"newest quarter {latest} is stale"

    con = _db()
    new = cq.store(con, company["symbol"], int(company["coCode"]), company["isin"], basis, parsed)
    assert new == len(parsed["quarters"])
    rows = con.execute("SELECT symbol, revenue, total_income, reported_pat, period_end FROM cmots_quarterly_results").fetchall()
    assert len(rows) == new
    for symbol, revenue, total_income, pat, _ in rows:
        assert_looks_like_ticker(symbol)
        assert any(v is not None and math.isfinite(v) for v in (revenue, total_income, pat))


@pytest.mark.live_datasource
def test_a_company_without_a_consolidated_statement_reads_as_empty_not_an_error():
    session = _session()
    # VEEGALAND had no consolidated statement on 2026-12-22; resolved through the vendor's own search, and a skip,
    # not a failure, if that changes
    hits = session.get(cq.LIST_URL, params={"search": "VEEGALAND"}, timeout=40).json()["data"]["dataList"]
    assert_non_empty_response(hits, "market-scans/stocks?search=VEEGALAND")
    status, _ = cq.fetch_quarterly(session, int(hits[0]["coCode"]), "C", 8)
    if status == "ok":
        pytest.skip("the company now files consolidated results")
    assert status == "empty"
