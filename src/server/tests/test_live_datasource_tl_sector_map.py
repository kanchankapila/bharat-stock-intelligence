"""Live-datasource test for tl_sector_map_fetcher.py (CLAUDE.md, "Adding a New Data Source").

Skipped by default; opt in with RUN_LIVE_DATASOURCE_TESTS=1. Never runs in CI. Two requests: the day-changeP overall
call and one sector member list (Trendlyne's WAF allowance is a request count, so the test stays small).
"""
import datetime as dt
import math
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import tl_sector_map_fetcher as tl
from live_datasource_helpers import assert_non_empty_response
from tl_fetch import create_session

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261212200000_tl_sector_map.sql")
ISIN_RE = re.compile(r"^IN[A-Z0-9]{10}$")


def _db():
    con = pg_memory_conn()
    sql = re.sub(r"--[^\n]*", "", open(MIGRATION, encoding="utf-8").read())
    for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
        con.execute(stmt)
    con.commit()
    return con


@pytest.mark.live_datasource
class TestTlSectorMapLiveDataSource:
    def test_overall_and_one_member_list_parse_store_and_read_back_ml_usable(self):
        session = create_session()
        body = tl.fetch_json(session, tl.OVERALL_URL.format(slug="day-changeP"))
        assert_non_empty_response(body["sector"]["tableData"], "sector table")
        sd, asof, rows = tl.parse_overall({"day-changeP": body})
        by = {lv: [r for r in rows if r["level"] == lv] for lv in ("sector", "industry", "index")}
        assert len(by["sector"]) >= 25 and len(by["industry"]) >= 100 and len(by["index"]) >= 150, \
            {k: len(v) for k, v in by.items()}
        today = dt.datetime.now(tl.IST).date()
        assert dt.timedelta(0) <= today - sd <= dt.timedelta(days=6), \
            f"vendor data date {sd} is not within a long weekend of today: the data is stale or the field changed"
        assert sd.weekday() < 5, "an NSE session date cannot be a weekend"

        con = _db()
        assert tl.store_snapshots(con, rows) == len(rows)
        got = con.execute("SELECT count(*) FROM tl_sector_snapshots WHERE chg_1d IS NOT NULL AND level <> 'index'").fetchone()[0]
        assert got >= 0.95 * (len(by["sector"]) + len(by["industry"])), "day change must be present on sector/industry rows"
        for col in ("chg_1d", "chg_1y", "pe", "score"):
            vals = [r[0] for r in con.execute(f"SELECT {col} FROM tl_sector_snapshots").fetchall() if r[0] is not None]
            assert vals and all(math.isfinite(v) for v in vals), col
        # a cap-weighted daily move above +-25% for a whole sector is a unit or column mistake, not a market
        assert all(abs(r["chg_1d"]) < 25 for r in by["sector"] if r["chg_1d"] is not None)

        sector = max(by["sector"], key=lambda r: r["companies_count"] or 0)
        members_body = tl.fetch_json(session, tl.MEMBERS_URL.format(level="sector", tl_id=sector["tl_id"]))
        isin_map = tl.load_isin_map()
        assert isin_map, "nse_stocks has no ISINs to resolve members through"
        members, bad = tl.parse_members(members_body, "sector", sector["tl_id"], sd, isin_map)
        assert_non_empty_response(members, f"members of sector {sector['name']}")
        assert all(ISIN_RE.match(m["isin"]) for m in members), "isin column must hold real ISINs"
        resolved = [m for m in members if m["symbol"]]
        assert len(resolved) >= 0.4 * len(members), "most of the largest sector should resolve to nse_stocks"
        assert all(m["symbol"] == m["symbol"].upper() and " " not in m["symbol"] for m in resolved)
        assert tl.store_members(con, members) == len(members)
        n = con.execute("SELECT count(*) FROM tl_sector_members").fetchone()[0]
        assert n == len({m["isin"] for m in members})
