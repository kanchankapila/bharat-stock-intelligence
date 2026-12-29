import json
import os
import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import et_stats_client as esc
import stock_codes


@pytest.fixture(autouse=True)
def _file_codes_only(monkeypatch):
    monkeypatch.setattr(stock_codes, "_master_rows", lambda: [])


def test_load_companyid_map_reads_symbol_and_companyid(tmp_path, monkeypatch):
    fixture = tmp_path / "stocklist.json"
    fixture.write_text(json.dumps([
        {"symbol": "infy", "companyid": "9195", "name": "Infosys"},
        {"symbol": "TCS", "companyid": "", "name": "TCS"},  # empty companyid skipped
        {"symbol": "BEL", "companyid": "11945", "name": "Bharat Electronics"},
    ]), encoding="utf-8")

    monkeypatch.setattr(esc, "_STOCKLIST_PATH", fixture)
    monkeypatch.setattr(esc, "_symbol_to_companyid", None)

    mapping = esc.load_companyid_map()

    assert mapping["INFY"] == "9195"
    assert mapping["BEL"] == "11945"
    assert "TCS" not in mapping


def test_load_companyid_map_is_cached_after_first_call(tmp_path, monkeypatch):
    fixture = tmp_path / "stocklist.json"
    fixture.write_text(json.dumps([{"symbol": "BEL", "companyid": "11945"}]), encoding="utf-8")
    monkeypatch.setattr(esc, "_STOCKLIST_PATH", fixture)
    monkeypatch.setattr(esc, "_symbol_to_companyid", None)

    first = esc.load_companyid_map()
    fixture.write_text(json.dumps([{"symbol": "OTHER", "companyid": "1"}]), encoding="utf-8")
    second = esc.load_companyid_map()

    assert first is second  # cached, second call did not re-read the (changed) file


def test_fetch_et_stats_returns_list_for_known_events():
    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {
        "resultBalanceSheet": {"list": [{"inventories": 100.0}]}
    }
    fake_session = MagicMock()
    fake_session.get.return_value = fake_response

    result = esc.fetch_et_stats("11945", "Balance", fake_session)

    assert result == [{"inventories": 100.0}]
    fake_session.get.assert_called_once()
    call_kwargs = fake_session.get.call_args
    assert call_kwargs.kwargs["params"]["companyId"] == "11945"
    assert call_kwargs.kwargs["params"]["events"] == "Balance"


def test_fetch_et_stats_returns_none_on_empty_list():
    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {"resultCashFlowStatement": {"list": []}}
    fake_session = MagicMock()
    fake_session.get.return_value = fake_response

    result = esc.fetch_et_stats("11945", "CashFlow", fake_session)

    assert result is None


def test_fetch_et_stats_returns_none_on_non_200():
    fake_response = MagicMock()
    fake_response.status_code = 500
    fake_session = MagicMock()
    fake_session.get.return_value = fake_response

    result = esc.fetch_et_stats("11945", "Ratio", fake_session)

    assert result is None


def test_fetch_et_stats_falls_back_to_clist_when_only_consolidated_rows_exist():
    """AF-20261212-02: AGL (Allcargo Global) and LEAPIND answer bType=all with an empty `list` and
    their consolidated statements under `clist`; reading only `list` reported them as no data."""
    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {
        "resultRatiosStatement": {"list": [], "clist": [{"interestCoverage": "5.40"}]}
    }
    fake_session = MagicMock()
    fake_session.get.return_value = fake_response

    assert esc.fetch_et_stats("2237285", "Ratio", fake_session) == [{"interestCoverage": "5.40"}]


def test_fetch_et_stats_prefers_list_over_clist():
    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {
        "resultRatiosStatement": {"list": [{"interestCoverage": "1.0"}], "clist": [{"interestCoverage": "9.0"}]}
    }
    fake_session = MagicMock()
    fake_session.get.return_value = fake_response

    assert esc.fetch_et_stats("1", "Ratio", fake_session) == [{"interestCoverage": "1.0"}]


def test_a_doubled_shareholding_is_refused_even_below_100_percent():
    from et_stats_client import shareholding_adds_up as ok
    h = lambda p, c: {"percentage": p, "changeQoQ": c}
    assert not ok({"promoters": h(50.0, 25.2), "fii": h(20.0, 9.8), "dii": h(4.0, 2.0)})   # each stake "rose" by half
    assert ok({"promoters": h(34.7, 0.0), "fii": h(31.2, -1.1), "dii": h(14.3, 1.4)})
    assert ok({"promoters": h(60.0, 60.0), "fii": h(8.0, 8.0), "dii": h(9.0, 9.0)})        # first quarter after listing
    assert ok({"promoters": None, "fii": {"percentage": ""}})
