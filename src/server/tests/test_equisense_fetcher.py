"""Regression tests for equisense_fetcher.py.

Fixtures are trimmed from real payloads captured live on 2026-12-12.
"""
import copy
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pg_test_support import pg_memory_conn  # noqa: E402

import equisense_fetcher as eq

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261212120000_equisense-tables.sql")
ISIN_MAP = {"INE871Z01013": "DLCL", "INE0DRT01018": "FABINO"}

RESULT = {
    "meteringStatus": None, "id": "INE871Z01013_Q2_FY2027", "isin": "INE871Z01013",
    "companyName": "Dr Lalchandani Labs Ltd", "symbol": "DLCL", "companySector": "Healthcare", "quarter": 2,
    "fy": 2027, "type": "HALF_YEAR", "resultAnnouncementEpoch": 1796999810000, "unit": "CRORE", "revenue": 0.0,
    "ebitda": 0.3117, "profitAfterTax": 0.0847, "opm": 14.33, "dilutedEPS": 0.1, "revenueYoyGrowth": 6.1,
    "patYoyGrowth": -56.6, "resultVerdict": "Good", "peadIndex": 6, "peadLabel": "Good", "driftConfidence": None,
    "marketCap": 5.53, "pe": None, "listPrice": {"cmp": 6.4}, "ecsScore": 49.95, "currentPrice": 6.4,
    "priceMovePct": None, "resultSummaryText": "Q2 FY2027 | Dr Lalchandani Labs Ltd", "pdfUrl": "https://x/y.pdf",
    "status": "COMPLETED", "locked": None,
}
FILING = {
    "id": "INE0DRT01018_1796996057000", "isin": "INE0DRT01018", "symbol": "OLDNAME", "companyName": "Fabino",
    "filedAt": 1796996057000, "createdAt": 1796996058323, "label": "Filing", "infoType": "MERGER_AND_ACQUISITION",
    "headline": "Fabino to acquire Raavi Green Fuels", "reason": "r", "summary": "s", "impactScore": 52,
    "impactDirection": "NEUTRAL", "deskJudged": True, "marketCap": 4.69, "ecsScore": 12.7, "sector": "Healthcare",
    "pdfUrl": "https://x/z.pdf", "readingPending": False, "listPrice": {"cmp": 22.34},
    "infoTypes": ["MERGER_AND_ACQUISITION", "DIRECTOR_KMP_CHANGE"], "negative": False,
}
CONCALL = {
    "id": "INE1IJQ01026_Q2_FY2027", "isin": "INE1IJQ01026", "symbol": "BAIKAKAJI", "companyName": "Bai-Kakaji",
    "companySector": "Consumer Discretionary", "concallEventEpoch": 1796902200000, "quarter": 2, "year": 2027,
    "shortSummaryText": "x", "managementTone": "NEUTRAL", "guidanceRevision": "MAINTAINED",
    "convictionLevel": "MEDIUM", "analystSentiment": "SKEPTICAL", "managementCandor": "LOW",
    "updatedAt": 1, "createdAt": 2, "marketCap": 3.0,
}


class TestParsers:
    def test_result_maps_fields_and_resolves_symbol_from_isin(self):
        r = eq.parse_result(RESULT, ISIN_MAP)
        assert r["symbol"] == "DLCL" and r["isin"] == "INE871Z01013"
        assert r["quarter"] == 2 and r["fy"] == 2027 and r["profit_after_tax"] == 0.0847
        assert r["announced_at"].isoformat() == "2026-12-11T14:36:50+00:00"
        assert r["revenue"] == 0.0  # stored as received; the module docstring says why

    def test_vendor_symbol_is_never_the_join_symbol(self):
        r = eq.parse_filing(FILING, ISIN_MAP)
        assert r["vendor_symbol"] == "OLDNAME" and r["symbol"] == "FABINO"

    def test_isin_outside_our_universe_leaves_symbol_null_and_keeps_the_row(self):
        r = eq.parse_result({**RESULT, "isin": "INE000000000"}, ISIN_MAP)
        assert r is not None and r["symbol"] is None and r["vendor_symbol"] == "DLCL"

    def test_row_without_isin_or_id_is_unparsed(self):
        assert eq.parse_result({**RESULT, "isin": None}, ISIN_MAP) is None
        assert eq.parse_concall({**CONCALL, "id": None}, ISIN_MAP) is None

    def test_nan_and_bool_numbers_become_null(self):
        r = eq.parse_result({**RESULT, "opm": float("nan"), "dilutedEPS": True}, ISIN_MAP)
        assert r["opm"] is None and r["diluted_eps"] is None

    def test_business_update_call_has_no_quarter_and_is_flagged(self):
        c = eq.parse_concall({**CONCALL, "id": "INE14DW01018_BIZ_09122026", "quarter": None, "year": None}, ISIN_MAP)
        assert c["event_kind"] == "BIZ" and c["quarter"] is None and c["fy"] is None
        assert eq.parse_concall(CONCALL, ISIN_MAP)["event_kind"] == "RESULT"

    def test_filing_info_types_become_a_pg_array_literal(self):
        assert eq.parse_filing(FILING, ISIN_MAP)["info_types"] == '{"MERGER_AND_ACQUISITION","DIRECTOR_KMP_CHANGE"}'


class TestContentHash:
    def test_daily_price_fields_do_not_change_the_hash(self):
        moved = {**RESULT, "marketCap": 9.9, "pe": 12.0, "currentPrice": 7.7, "ecsScore": 1.0, "listPrice": {"cmp": 1}}
        assert eq.content_hash(moved) == eq.content_hash(RESULT)

    def test_the_listing_a_filing_was_reached_from_is_not_content(self):
        assert eq.content_hash({**FILING, "label": "Open offer"}) == eq.content_hash({**FILING, "label": "Filing"})

    def test_a_revised_judgement_changes_the_hash(self):
        assert eq.content_hash({**RESULT, "resultVerdict": "Bad"}) != eq.content_hash(RESULT)
        assert eq.content_hash({**FILING, "impactScore": 80}) != eq.content_hash(FILING)


def _db():
    con = pg_memory_conn()
    sql = open(MIGRATION, encoding="utf-8").read()
    sql = re.sub(r"--[^\n]*", "", sql)
    for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
        con.execute(stmt)
    con.commit()
    return con


def _pager(pages):
    """fetch(session, path, params) serving `pages` (list of row lists) by params['page'], counting calls."""
    calls = []

    def fetch(_s, path, params):
        calls.append((path, dict(params)))
        i = params["page"]
        rows = pages[i] if i < len(pages) else []
        return {"content": copy.deepcopy(rows), "hasNext": i + 1 < len(pages)}
    fetch.calls = calls
    return fetch


class TestCrawlAgainstPostgres:
    def test_first_run_stores_and_second_run_stops_at_the_first_seen_page(self):
        con = _db()
        rows_a = [{**RESULT, "id": f"INE87{i}_Q2_FY2027", "isin": f"INE87{i}"} for i in range(3)]
        rows_b = [{**RESULT, "id": f"INE88{i}_Q2_FY2027", "isin": f"INE88{i}"} for i in range(3)]
        f1 = _pager([rows_a, rows_b])
        s1 = eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=f1)
        assert s1["new"] == 6 and s1["pages"] == 2 and s1["unresolved"] == 6
        f2 = _pager([rows_a, rows_b])
        s2 = eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=f2)
        assert s2["new"] == 0 and s2["pages"] == 1, "a fully stored page must end the run"
        assert con.execute("SELECT count(*) FROM equisense_results").fetchone()[0] == 6

    def test_full_mode_ignores_the_early_stop(self):
        con = _db()
        rows_a = [{**RESULT, "id": "A_Q2_FY2027", "isin": "INE871Z01013"}]
        rows_b = [{**RESULT, "id": "B_Q2_FY2027", "isin": "INE871Z01013"}]
        eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=_pager([rows_a, rows_b]))
        f = _pager([rows_a, rows_b])
        s = eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=f, full=True)
        assert s["pages"] == 2

    def test_revised_verdict_is_a_new_version_and_the_first_stays(self):
        con = _db()
        eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=_pager([[RESULT]]))
        revised = {**RESULT, "resultVerdict": "Bad", "peadLabel": "Bad"}
        s = eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=_pager([[revised]]))
        assert s["new"] == 1
        got = sorted(r[0] for r in con.execute("SELECT result_verdict FROM equisense_results").fetchall())
        assert got == ["Bad", "Good"]

    def test_price_only_change_writes_nothing(self):
        con = _db()
        eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=_pager([[RESULT]]))
        s = eq.crawl(None, con, "results", ISIN_MAP, pace=0, fetch=_pager([[{**RESULT, "marketCap": 99.0}]]))
        assert s["new"] == 0

    def test_filings_crawl_every_kind_and_a_shared_filing_is_stored_once(self):
        con = _db()
        f = _pager([[FILING]])
        s = eq.crawl(None, con, "filings", ISIN_MAP, pace=0, fetch=f)
        assert len(f.calls) == len(eq.FILING_KINDS), "page 0 of each kind, then stop (nothing new after the first kind)"
        assert s["new"] == 1
        row = con.execute("SELECT symbol, info_types, raw FROM equisense_filings").fetchone()
        assert row[0] == "FABINO" and list(row[1]) == ["MERGER_AND_ACQUISITION", "DIRECTOR_KMP_CHANGE"]
        assert "marketCap" not in str(row[2])

    def test_a_failed_fetch_is_counted_not_swallowed(self):
        con = _db()

        def boom(*_a, **_k):
            raise RuntimeError("503")
        s = eq.crawl(None, con, "concalls", ISIN_MAP, pace=0, fetch=boom)
        assert s["variants_failed"] == 1 and s["pages"] == 0

    def test_page_size_is_the_vendor_clamp(self):
        f = _pager([[]])
        eq.crawl(None, _db(), "concalls", ISIN_MAP, pace=0, fetch=f)
        assert f.calls[0][1]["pageSize"] == 50


class TestIsinMap:
    def test_isin_claimed_by_two_symbols_resolves_to_the_active_one_else_nothing(self, monkeypatch):
        rows = [
            {"isin": "INE1", "symbol": "OLD", "status": "DELISTED"}, {"isin": "INE1", "symbol": "NEW", "status": "ACTIVE"},
            {"isin": "INE2", "symbol": "A", "status": "ACTIVE"}, {"isin": "INE2", "symbol": "B", "status": "ACTIVE"},
            {"isin": "INE3", "symbol": "ONLY", "status": "ACTIVE"},
        ]
        monkeypatch.setattr(eq, "query_all", lambda *_a, **_k: rows)
        assert eq.load_isin_map() == {"INE1": "NEW", "INE3": "ONLY"}
