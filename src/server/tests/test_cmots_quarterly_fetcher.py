"""cmots_quarterly_fetcher.py: parsing traps measured on the live payloads (2026-12-22), the store, and the work queue."""
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pg_test_support import pg_memory_conn  # noqa: E402

import cmots_quarterly_fetcher as cq  # noqa: E402

MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations", "20261222100000_cmots-quarterly-results.sql")


def _row(rid, name, **q):
    return {"COLUMNNAME": name, "RID": rid, **q}


def industrial(net=100.0, pat=20.0, rid0=2, **extra):
    """The 44-row layout (TCS, HDFCBANK). The consolidated and standalone payloads number the SAME lines differently."""
    return {"success": True, "message": "ok", "data": [
        _row(rid0, "Gross Sales", Y202609=net, Y202606=net - 10, Y202603=0.0),
        _row(rid0 + 2, "Net Sales ", Y202609=net, Y202606=net - 10, Y202603=0.0),
        _row(rid0 + 3, "Excise Duty", Y202609=0.0, Y202606=0.0, Y202603=0.0),
        _row(0, "", Y202609=0.0, Y202606=0.0, Y202603=0.0),
        _row(rid0 + 5, "Total Income", Y202609=net + 5, Y202606=net - 5, Y202603=0.0),
        _row(rid0 + 14, "Reported Profit After Tax", Y202609=pat, Y202606=pat - 1, Y202603=0.0),
        _row(rid0 + 20, "Book Value (Unit Curr.)", Y202609=0.0, Y202606=0.0, Y202603=0.0),
        _row(rid0 + 21, "EPS (Unit Curr.)", Y202609=3.25, Y202606=3.0, Y202603=0.0),
        *extra.get("rows", []),
    ]}


FINANCE = {"success": True, "message": "ok", "data": [
    _row(2, "Operating Income", Y202609=24436.78, Y202606=23000.0),
    _row(5, "Total Income", Y202609=24579.55, Y202606=23100.0),
    _row(0, "Operating Expenditure", Y202609=0.0, Y202606=0.0),
    _row(21, "Reported Profit After Tax", Y202609=6366.57, Y202606=6000.0),
    _row(24, "Net Profit after Minority Interest & P/L Asso.Co.", Y202609=6266.2, Y202606=5900.0),
    _row(67, "Diluted EPS", Y202609=10.05, Y202606=9.0),
]}


def test_period_end_is_the_month_end_and_rejects_non_period_keys():
    assert cq.period_end("Y202609") == date(2026, 9, 30)
    assert cq.period_end("Y202602") == date(2026, 2, 28)
    assert cq.period_end("Y202613") is None and cq.period_end("RID") is None and cq.period_end("Y2026") is None


def test_lines_are_keyed_by_name_not_rid_and_headers_are_skipped():
    a = cq.parse_quarterly(industrial(rid0=2))
    b = cq.parse_quarterly(industrial(rid0=4))
    assert a == b, "the C and S payloads number the same lines differently"
    q = a["quarters"][date(2026, 9, 30)]
    assert q["Net Sales"] == 100.0, "trailing space in the vendor name is stripped"
    assert "" not in q and a["template"] == "industrial"


def test_zero_in_every_quarter_is_dropped_and_an_unfiled_quarter_is_skipped():
    parsed = cq.parse_quarterly(industrial())
    assert date(2026, 3, 31) not in parsed["quarters"], "all-zero quarter = not filed"
    q = parsed["quarters"][date(2026, 9, 30)]
    assert "Book Value (Unit Curr.)" not in q and "Excise Duty" not in q, "all-zero lines carry nothing"


def test_finance_template_detected_from_labels_and_typed_columns_map():
    parsed = cq.parse_quarterly(FINANCE)
    assert parsed["template"] == "finance"
    t = cq.typed_columns(parsed["quarters"][date(2026, 9, 30)], "finance")
    assert t["revenue"] == 24436.78 and t["reported_pat"] == 6366.57 and t["pat_owners"] == 6266.2
    assert t["diluted_eps"] == 10.05 and t["eps"] is None


def test_empty_statement_is_none_but_errors_raise():
    assert cq.parse_quarterly({"success": True, "data": [], "message": "Successful"}) is None
    for bad in ({"success": False, "data": []}, {"data": None}, [], "x", {"success": True, "data": [_row(2, "A", Foo=1)]}):
        with pytest.raises(ValueError):
            cq.parse_quarterly(bad)


def test_duplicate_line_names_after_normalising_raise():
    payload = industrial(rows=[_row(99, "Net  Sales", Y202609=1.0, Y202606=1.0, Y202603=0.0)])
    with pytest.raises(ValueError, match="duplicate"):
        cq.parse_quarterly(payload)


def test_content_hash_changes_only_when_a_figure_changes():
    q = cq.parse_quarterly(industrial())["quarters"][date(2026, 9, 30)]
    restated = dict(q, **{"Reported Profit After Tax": q["Reported Profit After Tax"] + 0.01})
    assert cq.content_hash(q, "industrial") == cq.content_hash(dict(q), "industrial")
    assert cq.content_hash(q, "industrial") != cq.content_hash(restated, "industrial")


def test_cocode_updates_match_on_isin_and_never_guess():
    vendor = [
        {"isin": "INE1", "coCode": 10}, {"isin": "INE2", "coCode": 20}, {"isin": "INE2", "coCode": 21},
        {"isin": "INE3", "coCode": 30}, {"isin": "INE4", "coCode": 30}, {"isin": "INE5", "coCode": 50},
        {"isin": None, "coCode": 60},
    ]
    ours = [("A", "INE1", None), ("B", "INE2", None), ("C", "INE3", None), ("D", "INE4", None),
            ("E", "INE5", 50), ("F", "INE9", None)]
    updates, stats = cq.build_cocode_updates(vendor, ours)
    assert updates == [(10, "A")], "E already carries its code; B ambiguous; C and D share a code"
    assert stats == {"matched": 2, "no_vendor_isin": 1, "ambiguous_isin": 1, "shared_code": 2}


@pytest.fixture
def con():
    c = pg_memory_conn()
    c.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY, isin TEXT, status TEXT, cocode INTEGER, core_universe BOOLEAN)")
    sql = re.sub(r"--[^\n]*", "", open(MIGRATION, encoding="utf-8").read())
    for stmt in [x.strip() for x in sql.split(";") if x.strip()]:
        if not stmt.upper().startswith("ALTER TABLE NSE_STOCKS"):
            c.execute(stmt)
    c.commit()
    return c


def _count(c, table="cmots_quarterly_results"):
    return c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_store_inserts_new_versions_once_and_a_restatement_as_a_new_row(con):
    parsed = cq.parse_quarterly(industrial())
    assert cq.store(con, "TCS", 5400, "INE467B01029", "C", parsed) == 2
    assert cq.store(con, "TCS", 5400, "INE467B01029", "C", parsed) == 0
    restated = cq.parse_quarterly(industrial(pat=21.0))
    assert cq.store(con, "TCS", 5400, "INE467B01029", "C", restated) == 2
    assert _count(con) == 4, "both quarters' profit changed, so two new versions sit beside the two originals"
    row = con.execute("SELECT revenue, reported_pat, eps, template, lines->>'Net Sales' FROM cmots_quarterly_results "
                      "WHERE symbol='TCS' AND basis='C' AND period_end='2026-09-30' AND reported_pat=20.0").fetchone()
    assert tuple(row) == (100.0, 20.0, 3.25, "industrial", "100.0")


def test_fetch_symbol_falls_back_to_standalone_only_when_consolidated_is_empty(con):
    def fake(session, cocode, basis, quarters):
        return ("empty", None) if basis == "C" else ("ok", cq.parse_quarterly(industrial()))
    r = cq.fetch_symbol(None, con, "VEEGALAND", "INE1JTV01015", 96379, 44, 0, fetch=fake)
    assert (r["status"], r["basis"]) == ("ok", "S")
    assert con.execute("SELECT basis, quarters FROM cmots_fetch_state WHERE symbol='VEEGALAND'").fetchone() == ("S", 2)


def test_a_refusal_or_error_is_never_cached_as_empty(con):
    for status in ("refused", "error"):
        r = cq.fetch_symbol(None, con, "X", None, 1, 44, 0, fetch=lambda *a, s=status: (s, "boom"))
        assert r["status"] == status
        row = con.execute("SELECT quarters, last_ok_at, last_error FROM cmots_fetch_state WHERE symbol='X'").fetchone()
        assert row[0] is None and row[1] is None and "boom" in row[2], "no last_ok_at, or the name is skipped for a week"


def test_both_bases_empty_is_cached_so_the_company_is_not_asked_every_run(con):
    r = cq.fetch_symbol(None, con, "NOSTMT", None, 2, 44, 0, fetch=lambda *a: ("empty", None))
    assert r["status"] == "empty"
    assert con.execute("SELECT quarters FROM cmots_fetch_state WHERE symbol='NOSTMT'").fetchone()[0] == 0


def test_work_queue_is_stalest_first_skips_fresh_and_retries_empty_monthly(con, monkeypatch):
    now = datetime.now(timezone.utc)
    for sym, code in (("NEW", 1), ("OLD", 2), ("FRESH", 3), ("EMPTYRECENT", 4), ("EMPTYOLD", 5), ("NOCODE", None)):
        con.execute("INSERT INTO nse_stocks VALUES (?, ?, 'ACTIVE', ?, TRUE)", (sym, f"IN{sym}", code))
    for sym, days, q in (("OLD", 10, 8), ("FRESH", 1, 8), ("EMPTYRECENT", 10, 0), ("EMPTYOLD", 40, 0)):
        con.execute("INSERT INTO cmots_fetch_state (symbol, cocode, quarters, last_ok_at) VALUES (?, 1, ?, ?)",
                    (sym, q, now - timedelta(days=days)))
    con.commit()
    work = cq.pick_work(con, None, True, 6, None)
    assert [(w[0], w[3]) for w in work] == [("NEW", 44), ("EMPTYOLD", 8), ("OLD", 8)]
    assert all(w[0] != "NOCODE" for w in work), "no cocode = cannot be requested"
