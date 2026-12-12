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

_MIG = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations")
MIGRATIONS = [os.path.join(_MIG, "20261212120000_equisense-tables.sql"),
              os.path.join(_MIG, "20261213010000_equisense-market-feeds.sql")]
ISIN_RE = re.compile(r"^IN[A-Z0-9]{10}$")


def _session():
    s = requests.Session()
    s.headers.update(eq.HEADERS)
    return s


def _db():
    con = pg_memory_conn()
    for path in MIGRATIONS:
        sql = re.sub(r"--[^\n]*", "", open(path, encoding="utf-8").read())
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


@pytest.mark.live_datasource
class TestEquisenseMarketFeedsLive:
    """The five market-wide feeds (2026-12-13). Each is read through the fetcher's OWN request shape (method,
    envelope, unpack, variants), so a vendor change of route shape fails here, not silently in production."""

    @pytest.mark.parametrize("name", ["deals", "big_bulls", "top_gainers", "patterns", "events"])
    def test_one_request_parses_stores_and_reads_back(self, name):
        src = eq.SOURCES[name]
        variants = src["variants"]() if callable(src["variants"]) else src["variants"]
        paged = src.get("paged", True)
        params = ({"page": src.get("page_base", 0), "pageSize": eq.PAGE_SIZE, **variants[0]} if paged
                  else dict(variants[0]))
        kw = {k: src[k] for k in ("envelope", "method") if k in src}
        payload = eq.fetch_page(_session(), src["path"], params, **kw)
        raws, _more = src.get("unpack", eq._unpack_content)(payload)
        assert_non_empty_response(raws, f"{name} first request")

        isin_map = eq.load_isin_map()
        rows = [r for r in (src["parse"](x, isin_map) for x in raws) if r]
        assert len(rows) >= 0.9 * len(raws), "most rows should parse"
        if name != "events":
            assert all(ISIN_RE.match(r["isin"]) for r in rows), "isin column must hold real ISINs"
        else:
            assert any(r["isin"] and ISIN_RE.match(r["isin"]) for r in rows), "event ids carry an ISIN prefix"
        assert any(r["symbol"] for r in rows), "no row resolved to an nse_stocks symbol"
        assert len({r["id"] for r in rows}) == len(rows), "ids must be unique within a page"

        con = _db()
        assert eq.store(con, src["table"], rows) == len(rows)
        stamp = con.execute(f"SELECT max({src['stamp']}) FROM {src['table']}").fetchone()[0]
        assert stamp is not None, f"{src['stamp']} (the vendor's own event time) is empty"
        for col in ("net_quantity", "net_value_rupees", "p_change", "cmp", "pivot", "trigger_close", "percent", "shares"):
            if col in eq.COLS[src["table"]]:
                vals = [r[0] for r in con.execute(f"SELECT {col} FROM {src['table']}").fetchall() if r[0] is not None]
                assert all(math.isfinite(v) for v in vals)

    def test_top_gainer_board_holds_positive_moves_ranked_by_position(self):
        """Shape guard only. That pChange equals our own close-to-close move was checked 2026-12-13 (47 of 47)."""
        payload = eq.fetch_page(_session(), "stock/top-gainers", {"limit": 5}, envelope="rows")
        rows, _ = eq.unpack_top_gainers(payload)
        assert rows and all(r["pChange"] > 0 for r in rows), "a gainer board must hold positive moves"
        assert all(r["_rank"] == i + 1 for i, r in enumerate(rows))
