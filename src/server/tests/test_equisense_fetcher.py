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

_MIG = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations")
MIGRATIONS = [os.path.join(_MIG, "20261212120000_equisense-tables.sql"),
              os.path.join(_MIG, "20261213010000_equisense-market-feeds.sql")]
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
    for path in MIGRATIONS:
        sql = re.sub(r"--[^\n]*", "", open(path, encoding="utf-8").read())
        for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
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


# ---- market-wide list feeds (owner widened the approval 2026-12-13); shapes copied from live payloads ----
DEAL = {
    "source": "BULK", "dealDate": "2026-12-11", "tradeDate": "2026-12-11", "disclosureDate": None,
    "isin": "INE871Z01013", "symbol": "OLDNAME", "securityName": "Dr Lalchandani Labs", "dealType": "SELL",
    "netQuantity": -311623, "netValueRupees": -59018877.01, "grossValueRupees": 9787567050.19, "price": 208.24,
    "numCounterparties": 1, "topCounterparty": "GRAVITON RESEARCH CAPITAL LLP", "numLegs": 2,
    "personCategory": None, "mode": None, "marketCap": 59962.29, "pe": None,
    "listPrice": {"cmp": 217.23, "changePct": 12.67}, "counterparties": [{"name": "GRAVITON", "netQuantity": -311623}],
}
BULL = {
    "id": "SHP_mukul_agrawal_INE0DRT01018_2027_3", "bullId": "mukul_agrawal", "bullName": "Mukul Agrawal",
    "isin": "INE0DRT01018", "symbol": "FABINO", "companyName": "Fabino", "kind": "SHP_NEW", "direction": "BUY",
    "source": "SHP", "eventDateEpoch": 1796927400000, "quarterLabel": "11 Dec 2026", "percent": 1.84,
    "prevPercent": None, "shares": 2224791, "sharesNow": 2224791, "percentOfEquity": None, "price": None,
    "valueRupees": None, "valueCr": 112.0, "lastPrice": 503.55, "marketCapCr": 6094.12, "pe": None, "ecsScore": None,
}
GAINERS = {
    "asOf": 1796985000000, "limit": 50, "window": "TODAY", "rows": [
        {"isin": "INE871Z01013", "symbol": "DLCL", "companyName": "Dr Lalchandani Labs", "sector": "Healthcare",
         "marketCap": 11415.81, "pe": 22.59, "reason": None, "cmp": 798.1, "volMultiple": 16.2, "deliveryPct": 6.74,
         "deliveryMultiple": 0.18, "pctFromWeekHigh52": -0.08, "turnover": 1753.99, "pChange": 14.74},
        {"isin": "INE0DRT01018", "symbol": "FABINO", "companyName": "Fabino", "sector": "Healthcare", "cmp": 22.0,
         "pChange": 9.0, "turnover": 5.0},
    ],
}
PATTERN_STOCK = {
    "id": "run1:INE871Z01013", "runId": "run1", "isin": "INE871Z01013", "symbol": "DLCL", "company": "Dr Lalchandani",
    "priceBasis": "UNADJUSTED_PRICE", "asOfSession": 1796927400000, "latestBarSession": 1796927400000,
    "patterns": [
        {"id": "INE871Z01013:RANGE_BREAKOUT:1794421800000:1796927400000:shapes-v4:DAILY", "family": "RANGE_BREAKOUT",
         "direction": "BULLISH", "stage": "FRESH", "detectedAt": 1796927400000, "baseStartAt": 1794421800000,
         "baseEndAt": 1796841000000, "pivot": 196.39, "invalidation": 169.0, "baseHigh": 196.39, "baseLow": 169.0,
         "triggerClose": 217.23, "volumeMultiple": 8.15, "depthPercent": 13.94, "evidence": {"durationSessions": 20},
         "timeframe": "DAILY"},
        {"id": "INE871Z01013:CUP:1:2:shapes-v4:DAILY", "family": "CUP", "direction": "BULLISH", "stage": "DEVELOPING",
         "detectedAt": 1796927400000, "timeframe": "DAILY"},
    ],
}
EVENT = {
    "eventId": "INE0QHY01011_Q2_FY2027_RESULT", "stockName": "Gconnect Logitech", "stockSymbol": "GCONNECT",
    "eventType": "RESULT", "eventStatus": "SCHEDULED", "eventDateTime": 1796841000000,
    "eventAnnouncementTime": 1796648642000, "purpose": "To approve Un-Audited Financials",
    "detailsUrl": "https://www.bseindia.com/x.pdf", "createdAt": 1796648654351, "updatedAt": 1796648654351,
}


def _raw_pager(pages, key="content"):
    """Serves the raw vendor envelope the real fetch_page returns for each feed, counting calls."""
    calls = []

    def fetch(_s, path, params, **_k):
        calls.append((path, dict(params)))
        i = params.get("page", 0)
        return pages(i, params) if callable(pages) else pages[min(i, len(pages) - 1)]
    fetch.calls = calls
    return fetch


class TestMarketFeedParsers:
    def test_deal_id_is_derived_from_the_economic_key_and_symbol_from_isin(self):
        r = eq.parse_deal(DEAL, ISIN_MAP)
        assert r["id"] == "BULK:2026-12-11:INE871Z01013:SELL::" and r["symbol"] == "DLCL"
        assert r["net_quantity"] == -311623 and r["trade_date"].isoformat() == "2026-12-11"
        assert r["top_counterparty"] == "GRAVITON RESEARCH CAPITAL LLP" and r["vendor_symbol"] == "OLDNAME"

    def test_deals_that_differ_only_by_person_category_or_mode_keep_separate_ids(self):
        base = eq.parse_deal({**DEAL, "source": "BLOCK"}, ISIN_MAP)["id"]
        assert eq.parse_deal({**DEAL, "source": "BLOCK", "personCategory": "Promoter"}, ISIN_MAP)["id"] != base
        assert eq.parse_deal({**DEAL, "source": "BLOCK", "mode": "Market"}, ISIN_MAP)["id"] != base

    def test_deal_without_a_date_or_isin_is_skipped(self):
        assert eq.parse_deal({**DEAL, "tradeDate": None, "dealDate": None}, ISIN_MAP) is None
        assert eq.parse_deal({**DEAL, "isin": None}, ISIN_MAP) is None

    def test_deal_price_context_is_not_stored_or_hashed(self):
        assert eq.parse_deal({**DEAL, "marketCap": 1.0}, ISIN_MAP)["content_hash"] == eq.parse_deal(DEAL, ISIN_MAP)["content_hash"]
        assert "listPrice" not in eq.parse_deal(DEAL, ISIN_MAP)["raw"]

    def test_big_bull_price_derived_fields_do_not_make_a_new_version(self):
        a = eq.parse_big_bull(BULL, ISIN_MAP)
        b = eq.parse_big_bull({**BULL, "lastPrice": 999.0, "valueCr": 1.0, "marketCapCr": 1.0}, ISIN_MAP)
        assert a["content_hash"] == b["content_hash"] and a["symbol"] == "FABINO" and a["kind"] == "SHP_NEW"
        assert a["event_at"].isoformat().startswith("2026-12-1")
        assert eq.parse_big_bull({**BULL, "percent": 2.5}, ISIN_MAP)["content_hash"] != a["content_hash"]

    def test_top_gainer_id_carries_the_vendor_as_of_date_and_rank_is_position(self):
        rows = eq.unpack_top_gainers(GAINERS)[0]
        a, b = (eq.parse_top_gainer(r, ISIN_MAP) for r in rows)
        assert a["id"] == "2026-12-11:INE871Z01013" and a["rank"] == 1 and b["rank"] == 2
        assert a["as_of_date"].isoformat() == "2026-12-11" and a["p_change"] == 14.74
        assert "marketCap" not in a["raw"]

    def test_patterns_flatten_to_one_row_per_pattern_with_the_stock_identity(self):
        rows, has_next = eq.unpack_patterns({"content": [PATTERN_STOCK], "hasNext": True})
        assert has_next is True and len(rows) == 2
        r = eq.parse_pattern(rows[0], ISIN_MAP)
        assert r["id"].endswith(":DAILY") and r["symbol"] == "DLCL" and r["family"] == "RANGE_BREAKOUT"
        assert r["stage"] == "FRESH" and r["pivot"] == 196.39 and r["price_basis"] == "UNADJUSTED_PRICE"
        assert r["as_of_session"] is not None

    def test_pattern_stage_change_is_a_new_version_but_a_new_session_alone_is_not(self):
        rows, _ = eq.unpack_patterns({"content": [PATTERN_STOCK], "hasNext": False})
        base = eq.parse_pattern(rows[0], ISIN_MAP)["content_hash"]
        later = eq.parse_pattern({**rows[0], "asOfSession": 1797927400000}, ISIN_MAP)["content_hash"]
        moved = eq.parse_pattern({**rows[0], "stage": "TRIGGERED"}, ISIN_MAP)["content_hash"]
        assert later == base and moved != base

    def test_event_isin_comes_from_the_event_id_prefix(self):
        r = eq.parse_event(EVENT, {"INE0QHY01011": "GCONNECT"})
        assert r["isin"] == "INE0QHY01011" and r["symbol"] == "GCONNECT" and r["event_type"] == "RESULT"
        assert r["event_at"] is not None and r["purpose"].startswith("To approve")
        assert eq.parse_event({**EVENT, "eventId": "weird"}, {})["isin"] is None
        assert eq.parse_event({**EVENT, "updatedAt": 5}, {})["content_hash"] == eq.parse_event(EVENT, {})["content_hash"]


class TestMarketFeedCrawl:
    def test_deals_early_stop_like_the_other_listings(self):
        con = _db()
        p0 = {"content": [DEAL, {**DEAL, "dealType": "BUY"}], "hasNext": True}
        p1 = {"content": [{**DEAL, "isin": "INE0DRT01018"}], "hasNext": False}
        s1 = eq.crawl(None, con, "deals", ISIN_MAP, pace=0, fetch=_raw_pager([p0, p1]))
        assert s1["new"] == 3 and s1["pages"] == 2
        s2 = eq.crawl(None, con, "deals", ISIN_MAP, pace=0, fetch=_raw_pager([p0, p1]))
        assert s2["new"] == 0 and s2["pages"] == 1

    def test_deals_ask_for_the_all_sources_window(self):
        f = _raw_pager([{"content": [], "hasNext": False}])
        eq.crawl(None, _db(), "deals", ISIN_MAP, pace=0, fetch=f)
        params = f.calls[0][1]
        assert params["source"] == "ALL" and params["days"] == 14 and params["pageSize"] == 50

    def test_big_bulls_is_one_unpaged_request_and_idempotent(self):
        con = _db()
        f = _raw_pager([[BULL]])
        s = eq.crawl(None, con, "big_bulls", ISIN_MAP, pace=0, fetch=f)
        assert s["new"] == 1 and len(f.calls) == 1 and "page" not in f.calls[0][1]
        assert eq.crawl(None, con, "big_bulls", ISIN_MAP, pace=0, fetch=_raw_pager([[BULL]]))["new"] == 0

    def test_top_gainers_store_a_snapshot_and_a_rerun_adds_nothing(self):
        con = _db()
        s = eq.crawl(None, con, "top_gainers", ISIN_MAP, pace=0, fetch=_raw_pager([GAINERS]))
        assert s["new"] == 2 and s["unresolved"] == 0
        assert eq.crawl(None, con, "top_gainers", ISIN_MAP, pace=0, fetch=_raw_pager([GAINERS]))["new"] == 0
        assert con.execute("SELECT count(*) FROM equisense_top_gainers WHERE rank = 1").fetchone()[0] == 1

    def test_patterns_do_not_early_stop_because_a_later_page_can_move_stage(self):
        con = _db()
        s2 = {**PATTERN_STOCK, "id": "run1:INE0DRT01018", "isin": "INE0DRT01018",
              "patterns": [{**PATTERN_STOCK["patterns"][0], "id": "INE0DRT01018:RB:DAILY"}]}
        pages = [{"content": [PATTERN_STOCK], "hasNext": True}, {"content": [s2], "hasNext": False}]
        eq.crawl(None, con, "patterns", ISIN_MAP, pace=0, fetch=_raw_pager(pages))
        moved = {**s2, "patterns": [{**s2["patterns"][0], "stage": "TRIGGERED"}]}
        pages2 = [pages[0], {"content": [moved], "hasNext": False}]
        f = _raw_pager(pages2)
        s = eq.crawl(None, con, "patterns", ISIN_MAP, pace=0, fetch=f)
        assert len(f.calls) == 2 and s["new"] == 1, "an unchanged first page must not hide a changed second page"

    def test_events_are_a_post_with_a_dated_window_and_one_based_pages(self):
        con = _db()
        f = _raw_pager(lambda i, p: {"items": [EVENT], "totalPages": 1, "page": 1})
        s = eq.crawl(None, con, "events", {"INE0QHY01011": "GCONNECT"}, pace=0, fetch=f)
        assert s["new"] == 1 and f.calls[0][1]["page"] == 1 and f.calls[0][1]["type"] == "RESULT"
        assert f.calls[0][1]["endTime"] > f.calls[0][1]["startTime"] > 1_600_000_000_000
        assert eq.SOURCES["events"]["method"] == "POST"

    def test_every_new_feed_is_a_registered_source_with_a_stored_table(self):
        for name in ("deals", "big_bulls", "top_gainers", "patterns", "events"):
            assert eq.SOURCES[name]["table"] in eq.COLS
