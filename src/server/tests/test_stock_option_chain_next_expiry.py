"""stock_option_chain_fetcher: the next-month leg must use the exchange's listed expiry (AF-20261203-04).

Since 2026-10-01 next_expiry_iv / iv_term_slope were NULL for every symbol: the code guessed "same weekday as the near
expiry in the last 7 days of next month", but a holiday moves an expiry to the previous trading day (2026-11-23 not
11-24; 2027-01-25 not 01-26), the vendor has no chain for the guessed date, and a bare `except` returned (None, None)."""
import datetime as dt
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import stock_option_chain_fetcher as f  # noqa: E402

LISTED = [dt.date(2026, 9, 29), dt.date(2026, 10, 27), dt.date(2026, 11, 23), dt.date(2026, 12, 29), dt.date(2027, 1, 25)]


def test_the_weekday_inference_misses_a_holiday_shifted_expiry():
    # the documented defect: both guesses are a day off the exchange's list
    assert f._next_month_expiry(dt.date(2026, 10, 27)) == dt.date(2026, 11, 24) != dt.date(2026, 11, 23)
    assert f._next_month_expiry(dt.date(2026, 12, 29)) == dt.date(2027, 1, 26) != dt.date(2027, 1, 25)
    # ...and it was right for the one month that kept its weekday
    assert f._next_month_expiry(dt.date(2026, 9, 29)) == dt.date(2026, 10, 27)


def test_pick_next_expiry_reads_the_exchange_list():
    assert f.pick_next_expiry(LISTED, dt.date(2026, 10, 27)) == dt.date(2026, 11, 23)
    assert f.pick_next_expiry(LISTED, dt.date(2026, 12, 29)) == dt.date(2027, 1, 25)
    assert f.pick_next_expiry(list(reversed(LISTED)), dt.date(2026, 9, 29)) == dt.date(2026, 10, 27)   # order-independent
    assert f.pick_next_expiry(LISTED, dt.date(2027, 1, 25)) is None
    assert f.pick_next_expiry([], dt.date(2026, 10, 27)) is None


def _payload():
    return {"spotPrice": 100.0, "opDatas": [{"strike_price": 100}]}


def test_next_month_iv_requests_the_listed_date_not_the_guess(monkeypatch):
    asked = []
    monkeypatch.setattr(f, "fetch_chain", lambda session, symbol, expiry=None: asked.append(expiry) or _payload())
    monkeypatch.setattr(f, "_atm_iv_from_chain", lambda oc, spot: (0.3, None))
    iv, expiry = f.next_month_iv(None, "RELIANCE", "2026-12-29", next_expiry=dt.date(2027, 1, 25))
    assert asked == ["2027-01-25"], "must ask for the listed date, not the inferred 2027-01-26"
    assert iv == 0.3 and expiry == "2027-01-25"


def test_next_month_iv_falls_back_to_the_inference_when_no_listing_is_known(monkeypatch):
    asked = []
    monkeypatch.setattr(f, "fetch_chain", lambda session, symbol, expiry=None: asked.append(expiry) or _payload())
    monkeypatch.setattr(f, "_atm_iv_from_chain", lambda oc, spot: (0.3, None))
    f.next_month_iv(None, "RELIANCE", "2026-09-29")
    assert asked == ["2026-10-27"]


def test_main_loads_the_listing_and_picks_from_it():
    src = inspect.getsource(f.main)
    assert "load_listed_expiries" in src and "pick_next_expiry" in src, "main() must feed next_month_iv the listed expiry"
