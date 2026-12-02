"""AF-20261130-04: newly admitted stocks never got a MoneyControl code (the backfill was not
scheduled), and it wrote an autosuggest hit without checking whose code it was."""
import importlib.util
import os

import pytest

_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "sync_mc_scid_map.py")
_spec = importlib.util.spec_from_file_location("sync_mc_scid_map", _PATH)
smm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smm)


class _Con:
    """nse_stocks as rows; enough of the connection for phase_nse_stocks."""

    def __init__(self, missing, used=()):
        self.missing, self.used, self.updates, self.selects, self._rows = missing, used, [], [], []

    def execute(self, sql, params=None):
        if sql.lstrip().upper().startswith("UPDATE"):
            self.updates.append(params)
            return self
        self.selects.append(sql)
        self._rows = ([{"symbol": s, "isin": i} for s, i in self.missing] if "IS NULL" in sql
                      else [{"mcsymbol": c} for c in self.used])
        return self

    def fetchall(self):
        return self._rows

    def cursor(self):
        return self

    def commit(self):
        pass


@pytest.fixture
def feed(monkeypatch):
    """autosuggest returns OLL02; the price feed answers with whatever the test sets."""
    answer = {"NSEID": "OLIL", "isinid": "INE0OPS01011"}

    class _Resp:
        def json(self):
            return {"data": dict(answer)}

    monkeypatch.setattr(smm, "_resolve_symbol_to_scid", lambda symbol: "OLL02")
    monkeypatch.setattr(smm.requests, "get", lambda url, **kw: _Resp())
    return answer


def _run(con):
    smm.phase_nse_stocks(con)
    return con.updates


def test_writes_a_code_the_price_feed_confirms(feed):
    updates = _run(_Con([("OLIL", "INE0OPS01011")]))
    assert [p[:2] for p in updates] == [("OLL02", "OLIL")]


@pytest.mark.parametrize("wrong", [{"NSEID": "OLILX"}, {"isinid": "INE000000000"}])
def test_skips_a_code_that_belongs_to_another_company(feed, wrong):
    feed.update(wrong)
    assert _run(_Con([("OLIL", "INE0OPS01011")])) == []


def test_skips_a_code_another_active_stock_already_carries(feed):
    assert _run(_Con([("OLIL", "INE0OPS01011")], used=["OLL02"])) == []


def test_asks_only_for_active_stocks_without_a_code(feed):
    con = _Con([])
    _run(con)
    assert "status = 'ACTIVE'" in con.selects[0]


@pytest.mark.live_datasource
def test_live_price_feed_confirms_a_known_code():
    assert smm._code_matches("RI", "RELIANCE", "INE002A01018") is True
    assert smm._code_matches("RI", "TCS", "INE467B01029") is False
