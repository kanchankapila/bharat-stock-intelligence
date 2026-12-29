"""AF-20261228-24: a new listing had no ET, Tickertape or MarketsMojo code, and every fetcher read those codes
from a hand-filled file, so a code saved to nse_stocks reached none of them."""
import json
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(_HERE, ".."), os.path.join(_HERE, "..", "..", "..", "scripts")]

import et_stats_client  # noqa: E402
import extra_endpoints_fetcher  # noqa: E402
import fill_vendor_codes as fvc  # noqa: E402
import marketsmojo_technical_fetcher  # noqa: E402
import mover_screener_fetcher  # noqa: E402
import stock_codes  # noqa: E402
import tickertape_client  # noqa: E402
import trading80_call_alerts_fetcher  # noqa: E402
from pg_test_support import pg_memory_conn  # noqa: E402


def _db(*rows):
    con = pg_memory_conn()
    con.execute("CREATE TABLE nse_stocks (symbol TEXT, name TEXT, isin TEXT, status TEXT, mcsymbol TEXT, tlid TEXT, "
                "tlname TEXT, stockid TEXT, companyid TEXT, tickertape_sid TEXT, fincode TEXT, scripcode TEXT)")
    for r in rows:
        r = {"status": "ACTIVE", **r}
        con.execute(f"INSERT INTO nse_stocks ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
    con.commit()
    return con


def _codes(con, symbol):
    return tuple(con.execute("SELECT companyid, tickertape_sid, stockid FROM nse_stocks WHERE symbol = ?", (symbol,)).fetchone())


NEW = {"symbol": "NEWCO", "isin": "INE000000001"}
FOUND = {"companyid": "900000011", "tickertape_sid": "NEW", "stockid": "900000022"}


def _finders(**override):
    f = {field: (lambda rows, save, c=code: [save(r, c) for r in rows]) for field, code in FOUND.items()}
    return {**f, **override}


@pytest.mark.parametrize("load", [
    lambda: et_stats_client.load_companyid_map()["NEWCO"] == "900000011",
    lambda: tickertape_client.load_tickertape_sid_map()["NEWCO"] == "NEW",
    lambda: marketsmojo_technical_fetcher.load_sid_map()["NEWCO"] == "900000022",
    lambda: trading80_call_alerts_fetcher.load_sid_to_symbol_map()["900000022"] == "NEWCO",
    lambda: mover_screener_fetcher._et_company_map()["900000011"] == "NEWCO",
    lambda: mover_screener_fetcher._mojo_sid_map()["900000022"] == "NEWCO",
], ids=["et", "tickertape", "mojo", "trading80", "mover-et", "mover-mojo"])
def test_every_reader_sees_a_code_only_nse_stocks_has(monkeypatch, load):
    monkeypatch.setattr(stock_codes, "_master_rows", lambda: [{**NEW, **FOUND}], raising=False)
    for module, cache in ((et_stats_client, "_symbol_to_companyid"), (tickertape_client, "_symbol_to_sid"),
                          (marketsmojo_technical_fetcher, "_symbol_to_sid"), (trading80_call_alerts_fetcher, "_sid_to_symbol")):
        monkeypatch.setattr(module, cache, None)
    assert load()


def test_extra_endpoints_uses_the_shared_rows():
    assert extra_endpoints_fetcher.load_stock_rows is stock_codes.load_stock_rows


def test_rows_keep_the_files_codes_fill_empty_ones_and_skip_inactive_stocks(tmp_path, monkeypatch):
    con = _db({"symbol": "OLD", "isin": "INE1", "companyid": "999", "stockid": "5"},
              {**NEW, "companyid": "900000011"}, {"symbol": "GONE", "isin": "INE2", "companyid": "7", "status": "INACTIVE"})
    monkeypatch.setattr(stock_codes, "connect", lambda: con)
    path = tmp_path / "stocklist.json"
    path.write_text(json.dumps([{"symbol": "OLD", "companyid": "1", "stockid": ""}]), encoding="utf-8")
    rows = {r["symbol"]: r for r in stock_codes.load_stock_rows(path)}
    assert set(rows) == {"OLD", "NEWCO"}
    assert (rows["OLD"]["companyid"], rows["OLD"]["stockid"]) == ("1", "5")
    assert rows["NEWCO"]["companyid"] == "900000011" and "stockid" not in rows["NEWCO"]


def test_a_code_that_belongs_to_another_stock_is_not_filled(tmp_path, monkeypatch):
    """AF-20261229-05: nse_stocks still held BRITANNIA's ET code on BI, so BI came back with it."""
    monkeypatch.setattr(stock_codes, "_master_rows", lambda: [
        {"symbol": "BI", "companyid": "13934", "stockid": "7"}, {"symbol": "BRITANNIA", "companyid": "13934"},
        {"symbol": "NEW1", "companyid": "50", "stockid": "8"}, {"symbol": "NEW2", "companyid": "50"}])
    path = tmp_path / "stocklist.json"
    path.write_text(json.dumps([{"symbol": "BI", "companyid": ""}, {"symbol": "BRITANNIA", "companyid": 13934}]), encoding="utf-8")
    rows = {r["symbol"]: r for r in stock_codes.load_stock_rows(path)}
    assert not rows["BI"]["companyid"] and rows["BI"]["stockid"] == "7"
    assert rows["BRITANNIA"]["companyid"] == 13934
    assert "companyid" not in rows["NEW1"] and "companyid" not in rows["NEW2"] and rows["NEW1"]["stockid"] == "8"


def test_an_unreadable_database_leaves_the_files_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(stock_codes, "_master_rows", lambda: 1 / 0)
    path = tmp_path / "stocklist.json"
    path.write_text('[{"symbol": "OLD", "companyid": "1"}]', encoding="utf-8")
    assert stock_codes.load_stock_rows(path) == [{"symbol": "OLD", "companyid": "1"}]
    assert "unreadable" in capsys.readouterr().err


def test_fill_saves_only_what_is_missing():
    con = _db(NEW, {"symbol": "HAS", "isin": "INE3", "companyid": "1", "tickertape_sid": "H", "stockid": "2"},
              {"symbol": "GONE", "isin": "INE4", "status": "INACTIVE"})
    assert fvc.fill(con, _finders()) == ({"companyid": 1, "tickertape_sid": 1, "stockid": 1}, {})
    assert _codes(con, "NEWCO") == ("900000011", "NEW", "900000022")
    assert _codes(con, "HAS") == ("1", "H", "2")
    assert _codes(con, "GONE") == (None, None, None)


def test_fill_refuses_a_code_another_active_stock_has():
    con = _db(NEW, {"symbol": "OWNER", "isin": "INE3", "companyid": "900000011", "tickertape_sid": "O", "stockid": "2"})
    fvc.fill(con, _finders())
    assert _codes(con, "NEWCO") == (None, "NEW", "900000022")


def test_dry_run_saves_nothing():
    con = _db(NEW)
    saved, _ = fvc.fill(con, _finders(), dry_run=True)
    assert saved["companyid"] == 1 and _codes(con, "NEWCO") == (None, None, None)


def test_one_vendor_refusing_fails_the_step_but_not_the_others(monkeypatch):
    con = _db(NEW)
    monkeypatch.setattr(fvc.et, "fetch_et_data", lambda *a, **k: {"status": "forbidden"})
    monkeypatch.setattr(fvc, "FINDERS", _finders(companyid=fvc.find_et))
    monkeypatch.setattr(fvc, "connect", lambda: type("C", (), {
        "execute": lambda s, *a: con.execute(*a), "commit": lambda s: con.commit(), "close": lambda s: None})())
    assert fvc.main([]) == 1
    assert _codes(con, "NEWCO") == (None, "NEW", "900000022")


def test_not_found_is_not_a_failure_but_every_lookup_failing_is(monkeypatch):
    monkeypatch.setattr(fvc.et.time, "sleep", lambda s: None)
    monkeypatch.setattr(fvc.et, "fetch_et_data", lambda *a, **k: {"status": "not_found"})
    fvc.find_et([NEW], pytest.fail)
    monkeypatch.setattr(fvc.et, "fetch_et_data", lambda *a, **k: {"status": "error"})
    with pytest.raises(fvc.VendorFailed):
        fvc.find_et([NEW], pytest.fail)


def test_tickertape_matches_on_isin_and_an_empty_list_fails(monkeypatch):
    got = []
    monkeypatch.setattr(fvc.tickertape, "fetch_tickertape_list", lambda: [{"isin": "INE9", "sid": "X"}, {"isin": NEW["isin"], "sid": "NEW"}])
    fvc.find_tickertape([NEW, {"symbol": "NEWCO2", "isin": "INE8"}], lambda r, c: got.append((r["symbol"], c)))
    assert got == [("NEWCO", "NEW")]
    monkeypatch.setattr(fvc.tickertape, "fetch_tickertape_list", lambda: [])
    with pytest.raises(fvc.VendorFailed):
        fvc.find_tickertape([NEW], pytest.fail)


@pytest.mark.live_datasource
def test_live_vendors_return_the_known_codes_for_reliance():
    with open(stock_codes.STOCKLIST_PATH, encoding="utf-8-sig") as f:
        row = next(r for r in json.load(f) if r["symbol"] == "RELIANCE")
    got = {}
    for field, find in fvc.FINDERS.items():
        find([row], lambda r, code, field=field: got.__setitem__(field, code))
    assert got == {f: str(row[f]) for f in fvc.FIELDS}
