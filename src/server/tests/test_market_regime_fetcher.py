import datetime
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import market_regime_fetcher as mrf


class _FakeCffiResp:
    def __init__(self, payload=None, raise_status=False):
        self._payload = payload
        self._raise_status = raise_status

    def raise_for_status(self):
        if self._raise_status:
            raise Exception("boom")

    def json(self):
        return self._payload


class _FakeCffiReq:
    def __init__(self, resp):
        self._resp = resp

    def get(self, *a, **kw):
        return self._resp


class TestFetchUsdinr:
    """Regression test for the fix: the retired currency/get-currency-data endpoint
    returned nothing; us-markets/getCurrencies (the endpoint mc_global_macro_fetcher.py
    already used successfully) replaced it. This locks in the response-shape parsing,
    which accepts several field-name variants NSE/MC use across payload versions."""

    def test_finds_pair_via_pair_field(self, monkeypatch):
        monkeypatch.setattr(mrf, "cffi_requests", _FakeCffiReq(_FakeCffiResp(
            payload={"data": [{"pair": "USD/INR", "price": 83.42, "changePercent": 0.15}]})))
        assert mrf.fetch_usdinr() == (83.42, 0.15)

    def test_finds_pair_via_name_field_and_alt_keys(self, monkeypatch):
        monkeypatch.setattr(mrf, "cffi_requests", _FakeCffiReq(_FakeCffiResp(
            payload={"data": [{"name": "USD-INR", "ltp": 83.5, "pChg": -0.1}]})))
        assert mrf.fetch_usdinr() == (83.5, -0.1)

    def test_no_matching_pair_returns_none_none(self, monkeypatch):
        monkeypatch.setattr(mrf, "cffi_requests", _FakeCffiReq(_FakeCffiResp(
            payload={"data": [{"pair": "EUR/USD", "price": 1.1}]})))
        assert mrf.fetch_usdinr() == (None, None)

    def test_fetch_exception_returns_none_none(self, monkeypatch):
        monkeypatch.setattr(mrf, "cffi_requests", _FakeCffiReq(_FakeCffiResp(raise_status=True)))
        assert mrf.fetch_usdinr() == (None, None)


# "Today" is pinned: the basis is annualised by days to expiry, so a suite that crosses midnight
# would otherwise change the expected number (2026-09-17).
_PINNED_TODAY = datetime.date(2026, 9, 17)


class _PinnedDate(datetime.date):
    """`market_regime_fetcher` calls `datetime.date.today()`; pin it via its `datetime` module."""

    @classmethod
    def today(cls):
        return _PINNED_TODAY


_dt = datetime  # alias: inside the class body `datetime = ...` would shadow the module name


class _PinnedDatetimeModule:
    date = _PinnedDate
    datetime = _dt.datetime
    timedelta = _dt.timedelta


def _pin_today(monkeypatch):
    monkeypatch.setattr(mrf, "datetime", _PinnedDatetimeModule)


class _FakeSession:
    def __init__(self, payload=None, status=200):
        self.payload, self.status_code, self.urls = payload, status, []

    def get(self, url, **kw):
        self.urls.append(url)
        return self

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


def _future(expiry, last, spot=25282.55):
    """One row of NSE's nse50_fut payload, trimmed from the live reply of 2026-12-24."""
    return {"underlying": "NIFTY", "identifier": f"FUTIDXNIFTY{expiry}XX0.00", "instrumentType": "FUTIDX",
            "expiryDate": expiry, "lastPrice": last, "underlyingValue": spot}


class TestFetchNiftyBasis:
    """AF-20261224-61: the basis must compare a futures price with the index at the same moment. It
    used NiftyTrader's index price as the "future" and a days-old stored close as the spot."""

    def test_uses_the_near_future_and_the_index_from_the_same_row(self, monkeypatch):
        _pin_today(monkeypatch)
        ses = _FakeSession({"data": [_future("27-Oct-2026", 25479.0), _future("27-Sep-2026", 25343.3)]})
        basis, contango = mrf.fetch_nifty_basis(ses)
        assert basis == 8.7704  # (25343.3 - 25282.55) / 25282.55 * 100 * 365 / 10
        assert contango == 1
        assert "index=nse50_fut" in ses.urls[0]

    def test_future_below_the_index_is_backwardation(self, monkeypatch):
        _pin_today(monkeypatch)
        basis, contango = mrf.fetch_nifty_basis(_FakeSession({"data": [_future("27-Sep-2026", 25200.0)]}))
        assert basis < 0 and contango == 0

    def test_expiry_day_uses_the_next_contract(self, monkeypatch):
        _pin_today(monkeypatch)
        ses = _FakeSession({"data": [_future("17-Sep-2026", 25283.0), _future("27-Sep-2026", 25343.3)]})
        assert mrf.fetch_nifty_basis(ses) == (8.7704, 1)

    def test_no_futures_price_means_no_basis(self, monkeypatch):
        """Nothing stands in for a missing future: the readers drop the term instead."""
        _pin_today(monkeypatch)

        def _no_other_source(*a, **kw):
            raise AssertionError("asked another source for a futures price")
        monkeypatch.setattr(requests, "get", _no_other_source)
        assert mrf.fetch_nifty_basis(_FakeSession(status=500)) == (None, None)
        assert mrf.fetch_nifty_basis(_FakeSession({"data": []})) == (None, None)
        assert mrf.fetch_nifty_basis(_FakeSession({"data": [_future("27-Sep-2026", 0)]})) == (None, None)
        assert mrf.fetch_nifty_basis(_FakeSession({"data": [_future("27-Sep-2026", 25343.3, spot=0)]})) == (None, None)
