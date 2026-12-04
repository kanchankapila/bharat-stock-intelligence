"""AF-20261203-16: a MarketsMojo stockid is accepted only when MarketsMojo's own stock page
carries exactly our ISIN. The search payload has Id/Symbol/ScriptCode but no ISIN."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import fetch_marketsmojo_stockid as mm  # noqa: E402
import merge_et_companyid as merge  # noqa: E402

INFY = {"Id": 399834, "Symbol": "INFY", "ScriptCode": 500209, "tag": "Stock", "countrycode": "IN",
        "url": "https://www.marketsmojo.com/stocks-analysis/infosys-399834-0"}
LOOKALIKE = {"Id": 111, "Symbol": "INFYX", "ScriptCode": 999999, "tag": "Stock", "countrycode": "IN",
             "url": "https://www.marketsmojo.com/stocks-analysis/other-111-0"}
PAGES = {INFY["url"]: {"INE009A01021"}, LOOKALIKE["url"]: {"INE999X01011"}}


def test_accepts_the_candidate_whose_page_carries_exactly_our_isin():
    assert mm.pick_verified_sid("INFY", 500209, "INE009A01021", [LOOKALIKE, INFY], PAGES.get) == "399834"


def test_rejects_when_no_page_carries_our_isin():
    assert mm.pick_verified_sid("INFY", 500209, "INE111A01011", [INFY], PAGES.get) is None


def test_a_page_listing_several_isins_is_not_proof():
    assert mm.pick_verified_sid("INFY", 500209, "INE009A01021", [INFY],
                                lambda u: {"INE009A01021", "INE999X01011"}) is None


def test_non_stock_and_foreign_results_are_ignored():
    fund = dict(INFY, tag="MF")
    us = dict(INFY, countrycode="US")
    assert mm.candidates([fund, us, INFY]) == [INFY]


def test_page_isins_raises_on_a_block():
    class S:
        def get(self, *a, **k):
            r = type("R", (), {})()
            r.status_code, r.text = 403, ""
            return r
    try:
        mm.page_isins("https://x", S())
    except mm.VendorBlocked:
        return
    raise AssertionError("a 403 was read as no ISIN")


def test_merge_skips_an_entry_whose_isin_differs_from_the_row(tmp_path, monkeypatch):
    rows = [{"symbol": "AAA", "isin": "INE000A01011", "stockid": ""},
            {"symbol": "BBB", "isin": "INE000B01011", "stockid": ""}]
    maps = [{"symbol": "AAA", "stockid": "1", "isin": "INE000A01011"},
            {"symbol": "BBB", "stockid": "2", "isin": "INE999Z01011"}]
    sl, mp = tmp_path / "stocklist.json", tmp_path / "m.json"
    sl.write_text(json.dumps(rows)); mp.write_text(json.dumps(maps))
    monkeypatch.setattr(merge, "STOCKLIST_JSON_PATH", str(sl))
    monkeypatch.setattr(merge, "STOCKLIST_TS_PATH", str(tmp_path / "s.ts"))
    monkeypatch.setattr(merge, "STOCKLIST_JS_PATH", str(tmp_path / "s.js"))
    assert merge.merge_field(str(mp), "stockid") == 1
    out = {r["symbol"]: r["stockid"] for r in json.loads(sl.read_text())}
    assert out == {"AAA": "1", "BBB": ""}
