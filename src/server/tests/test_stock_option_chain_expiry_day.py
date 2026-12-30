"""AF-20261229-12: after the close on expiry day the vendor still serves the contract that expired at 15:30, so implied
volatility was blank for every stock (0 of 222 on 2026-12-29, the same on 2026-09-29 and 2026-10-27)."""
import datetime as dt
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import stock_option_chain_fetcher as f  # noqa: E402

LISTED = [dt.date(2026, 12, 29), dt.date(2027, 1, 25), dt.date(2027, 2, 23)]


def _vendor(monkeypatch, default, missing=()):
    asked = []

    def fetch(session, symbol, expiry=None):
        asked.append(expiry)
        return None if expiry in missing else {"opDatas": [{"expiry_date": f"{expiry or default}T00:00:00"}]}
    monkeypatch.setattr(f, "fetch_chain", fetch)
    return asked


def _expiry(data):
    return data["opDatas"][0]["expiry_date"][:10]


def test_expiry_day_reads_the_next_listed_contract(monkeypatch):
    asked = _vendor(monkeypatch, "2026-12-29")
    assert _expiry(f.fetch_live_chain(None, "RELIANCE", "2026-12-29", LISTED)) == "2027-01-25"
    assert asked == [None, "2027-01-25"]


def test_any_other_day_keeps_the_default_contract_with_one_request(monkeypatch):
    asked = _vendor(monkeypatch, "2026-12-29")
    assert _expiry(f.fetch_live_chain(None, "RELIANCE", "2026-12-28", LISTED)) == "2026-12-29"
    assert asked == [None]


def test_a_missing_next_contract_keeps_the_expired_one(monkeypatch):
    _vendor(monkeypatch, "2026-12-29", missing=("2027-01-25",))
    assert _expiry(f.fetch_live_chain(None, "RELIANCE", "2026-12-29", LISTED)) == "2026-12-29"
    assert _expiry(f.fetch_live_chain(None, "RELIANCE", "2026-12-29", [])) == "2026-12-29"


def test_no_chain_stays_none(monkeypatch):
    monkeypatch.setattr(f, "fetch_chain", lambda *a, **k: None)
    assert f.fetch_live_chain(None, "RELIANCE", "2026-12-29", LISTED) is None


def test_main_uses_it():
    assert "fetch_live_chain(session, symbol, today" in inspect.getsource(f.main)
