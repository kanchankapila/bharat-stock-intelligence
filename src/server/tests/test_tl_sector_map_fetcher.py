"""tl_sector_map_fetcher.py: parsers, vendor-dated snapshots, COALESCE upsert, stale-first member slices.

Payload shapes were captured from the live routes on 2026-12-12 (see the fetcher's ENDPOINT FACTS). Database tests use a
throwaway Postgres schema (pg_memory_conn) with the real migration applied.
"""
import datetime as dt
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from pg_test_support import pg_memory_conn  # noqa: E402

import tl_sector_map_fetcher as tl

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261212200000_tl_sector_map.sql")
ASOF = "11-Dec-2026 03:31 PM (IST)"


def _db():
    con = pg_memory_conn()
    sql = re.sub(r"--[^\n]*", "", open(MIGRATION, encoding="utf-8").read())
    for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
        con.execute(stmt)
    con.commit()
    return con


def _grp(pk, name, day, adv, dec, suffix, **extra):
    row = {"stock_column": {"stockName": name, "pk": pk}, f"day_changeP_mcapw_{suffix}": day,
           f"week_changeP_mcapw_{suffix}": day * 2, f"month_changeP_mcapw_{suffix}": day * 3,
           f"qtr_changeP_mcapw_{suffix}": 1.0, f"halfyr_changeP_mcapw_{suffix}": 2.0, f"year_changeP_mcapw_{suffix}": 3.0,
           f"threeyear_changeP_mcapw_{suffix}": 4.0, f"fiveyear_changeP_mcapw_{suffix}": 5.0,
           f"tenyear_changeP_mcapw_{suffix}": 6.0, f"pe_ttm_mcapw_{suffix}": 20.0, f"peg_ttm_mcapw_{suffix}": 1.5,
           f"pbv_ttm_mcapw_{suffix}": 3.0, "score_mcap_w": 55.0, "companies_count": adv + dec,
           "advance": {"value": adv, "color": "positive"}, "decline": {"value": dec, "color": "negative"},
           "roe_a_mcapw": 12.0, "roa_a_mcapw": 6.0, "divident_yield_1yr_mcapw": 1.1, "sr_q_yoy": 10.0,
           "np_q_yoy": 20.0, "sr_q_qoq": 3.0, "np_q_qoq": 4.0}
    row.update(extra)
    return row


def _index_row(pk, name, code, day, asof=ASOF):
    return {"stock_column": {"pk": pk, "get_full_name": name, "NSEcode": code}, "day_changeP": day,
            "week_changeP": 1.0, "month_changeP": 2.0, "qtr_changeP": None, "halfyr_changeP": None,
            "year_changeP": None, "three_year_changeP": None, "five_year_changeP": None, "ten_year_changeP": None,
            "currentPrice": 100.0, "live_pe": 20.0, "PB": 3.0, "DIV": 1.0, "eps": 5.0, "abs_score": 50.0,
            "companies_count": 50, "advance": 30, "decline": 20,
            "yearHighLow": {"low": 80.0, "high": 120.0}, "sparkline3M": {"d": ["04-Dec-2026", asof], "v": [1, 2]}}


def body(adv=7, dec=13, asof=ASOF, param="day_changeP"):
    return {"sector": {"changeParam": param, "tableData": [_grp(22, "Telecom Eq", -2.39, adv, dec, "sec")]},
            "industry": {"changeParam": param, "tableData": [_grp(37, "Edible Oils", -8.14, adv, dec, "ind", sector_name="FMCG")]},
            "index": {"changeParam": param, "tableData": [_index_row(1887, "Nifty 50", "NIFTY", 0.79, asof),
                                                          _index_row(1887, "Nifty 50", "NIFTY", 0.79, asof)]}}


def all_bodies():
    return {slug: body(adv=i + 1, dec=20 - i, param=slug) for i, (slug, _) in enumerate(tl.PERIODS)}


def test_snapshot_date_is_the_vendor_data_date_not_the_wall_clock(monkeypatch):
    class FrozenDT(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 1, 1, 9, 0, tzinfo=tz)
    monkeypatch.setattr(tl, "datetime", FrozenDT)
    sd, asof, rows = tl.parse_overall(all_bodies())
    assert sd == dt.date(2026, 12, 11)
    assert asof.hour == 15 and asof.minute == 31


def test_refuses_to_guess_a_date_when_the_vendor_timestamp_is_missing():
    b = all_bodies()
    for r in b["day-changeP"]["index"]["tableData"]:
        r["sparkline3M"]["d"][-1] = "11-Dec-2026"
    with pytest.raises(ValueError, match="refusing to guess"):
        tl.parse_overall(b)


def test_day_call_is_required():
    b = all_bodies()
    del b["day-changeP"]
    with pytest.raises(ValueError, match="day-changeP"):
        tl.parse_overall(b)


def test_rows_by_level_with_period_breadth_and_duplicate_index_rows_collapsed():
    _, _, rows = tl.parse_overall(all_bodies())
    by = {(r["level"], r["tl_id"]): r for r in rows}
    assert len(rows) == 3, "the duplicated Nifty 50 row must collapse to one"
    sec = by[("sector", 22)]
    assert (sec["chg_1d"], sec["chg_1w"], sec["chg_1m"], sec["chg_10y"]) == (-2.39, -4.78, -7.17, 6.0)
    assert [(sec[f"adv_{p}"], sec[f"dec_{p}"]) for _, p in tl.PERIODS] == [(1, 20), (2, 19), (3, 18), (4, 17), (5, 16)]
    ind = by[("industry", 37)]
    assert ind["parent_sector"] == "FMCG" and ind["pb"] == 3.0 and ind["profit_yoy"] == 20.0
    idx = by[("index", 1887)]
    assert idx["nse_code"] == "NIFTY" and idx["pe"] == 20.0 and idx["high_52w"] == 120.0 and idx["chg_3m"] is None


def test_non_finite_numbers_become_null_not_zero():
    b = all_bodies()
    b["day-changeP"]["sector"]["tableData"][0]["roe_a_mcapw"] = float("nan")
    b["day-changeP"]["sector"]["tableData"][0]["roa_a_mcapw"] = None
    _, _, rows = tl.parse_overall(b)
    sec = next(r for r in rows if r["level"] == "sector")
    assert sec["roe"] is None and sec["roa"] is None


def test_store_is_idempotent_and_a_failed_breadth_call_keeps_the_stored_value():
    con = _db()
    _, _, rows = tl.parse_overall(all_bodies())
    assert tl.store_snapshots(con, rows) == 3
    partial = all_bodies()
    del partial["qtr-changeP"]
    _, _, rows2 = tl.parse_overall(partial)
    tl.store_snapshots(con, rows2)
    assert con.execute("SELECT count(*) FROM tl_sector_snapshots").fetchone()[0] == 3
    got = con.execute("SELECT adv_3m, dec_3m, adv_1y FROM tl_sector_snapshots WHERE level='sector'").fetchone()
    assert tuple(got) == (4, 17, 5), "a missing qtr call must not NULL the breadth stored by the earlier run"


def _member(isin, code, bse="500001", sid=1):
    return {"stockName": f"Co {code}", "mcap_q": 100.0, "currentPrice": 10.0, "PE_TTM": 15.0, "PEG_TTM": None,
            "ROE_A": 10.0, "ROA_A": 5.0, "PITROSKI_F": 6.0, "SR_Q": 73188.0, "REV4Q_Q": 11.2, "NP_Q_GROWTH": 7.0, "NP_A_GROWTH": 8.0,
            "DIVIDEND_YIELD_1_YR": 1.0,
            "stock": {"ISIN": isin, "NSEcode": code, "BSEcode": bse, "stock_id": sid, "DURABILITY_METRIC_val": None,
                      "VALUATION_METRIC_val": 40.0, "MOMENTUM_METRIC_val": 50.0}}


def test_members_resolve_through_isin_and_unlisted_names_keep_symbol_null():
    b = {"tableData": [_member("INE000A01010", "AAA"), _member("INE000B01010", "999999"), _member(None, "CCC")]}
    rows, bad = tl.parse_members(b, "sector", 22, dt.date(2026, 12, 11), {"INE000A01010": "AAA"})
    assert bad == 1 and len(rows) == 2
    assert {r["isin"]: r["symbol"] for r in rows} == {"INE000A01010": "AAA", "INE000B01010": None}
    assert rows[0]["valuation"] == 40.0 and rows[0]["durability"] is None
    assert rows[0]["sales_yoy_q"] == 11.2, "sales_yoy_q is the YoY growth percent (REV4Q_Q), not the quarter's revenue (SR_Q)"


def _seed_snapshot_rows(n_sector=2, n_industry=3):
    rows = [{"level": "sector", "tl_id": i} for i in range(1, n_sector + 1)]
    return rows + [{"level": "industry", "tl_id": 100 + i} for i in range(n_industry)]


def test_stale_targets_never_fetched_first_fresh_excluded_budget_capped():
    con = _db()
    today = dt.date(2026, 12, 11)
    tl.store_members(con, [{**tl.parse_members({"tableData": [_member("INE000A01010", "AAA")]}, "sector", 1, today, {})[0][0]}])
    old = today - dt.timedelta(days=10)
    tl.store_members(con, [tl.parse_members({"tableData": [_member("INE000B01010", "BBB")]}, "industry", 100, old, {})[0][0]])
    got = tl.stale_member_targets(con, _seed_snapshot_rows(), today, budget=10)
    assert ("sector", 1) not in got, "a list fetched today is fresh"
    assert got[0] == ("sector", 2), "never-fetched lists come first, sectors before industries"
    assert set(got) == {("sector", 2), ("industry", 100), ("industry", 101), ("industry", 102)}
    assert got[-1] == ("industry", 100), "the stored-but-stale list is behind the never-fetched ones"
    assert len(tl.stale_member_targets(con, _seed_snapshot_rows(), today, budget=2)) == 2


def test_member_run_stops_after_consecutive_failures_and_keeps_earlier_lists(monkeypatch):
    con = _db()
    monkeypatch.setattr(tl, "load_isin_map", lambda: {})
    calls = []

    def fetch(_s, url):
        calls.append(url)
        if len(calls) == 1:
            return {"tableData": [_member("INE000A01010", "AAA")]}
        raise RuntimeError("HTTP 405 waf=captcha")

    rows = _seed_snapshot_rows(n_sector=1, n_industry=6)
    s = tl.run_members(None, con, dt.date(2026, 12, 11), rows, budget=25, pace=0, fetch=fetch)
    assert s["lists"] == 1 and s["failed"] == tl.MEMBER_MAX_CONSECUTIVE_FAILS
    assert len(calls) == 1 + tl.MEMBER_MAX_CONSECUTIVE_FAILS, "must stop spending the WAF allowance"
    assert con.execute("SELECT count(*) FROM tl_sector_members").fetchone()[0] == 1


def test_overall_run_survives_a_failed_breadth_call_but_not_a_failed_day_call():
    con = _db()
    ok = all_bodies()

    def fetch_missing(_s, url):
        slug = re.search(r"overall/([^/]+)/", url).group(1)
        if slug == "qtr-changeP":
            raise RuntimeError("HTTP 500")
        return ok[slug]

    sd, rows, failed = tl.run_overall(None, con, pace=0, fetch=fetch_missing)
    assert failed == 1 and len(rows) == 3

    def fetch_no_day(_s, url):
        if "day-changeP" in url:
            raise RuntimeError("HTTP 500")
        return ok[re.search(r"overall/([^/]+)/", url).group(1)]

    with pytest.raises(ValueError, match="day-changeP"):
        tl.run_overall(None, con, pace=0, fetch=fetch_no_day)


def test_empty_payload_with_null_change_param_is_a_failed_call():
    con = _db()
    bad = {"sector": {"changeParam": None}, "industry": {"changeParam": None}, "index": {"changeParam": None}}
    ok = all_bodies()

    def fetch(_s, url):
        slug = re.search(r"overall/([^/]+)/", url).group(1)
        return bad if slug == "week-changeP" else ok[slug]

    _, rows, failed = tl.run_overall(None, con, pace=0, fetch=fetch)
    assert failed == 1
    assert next(r for r in rows if r["level"] == "sector").get("adv_1w") is None
