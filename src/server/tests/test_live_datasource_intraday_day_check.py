"""Live-datasource test for intraday_day_check.py's vendor calls. Skipped by default (RUN_LIVE_DATASOURCE_TESTS=1); never in CI.
The two vendors must still describe the same session: a changed field order or price basis on either side fails here."""
import datetime as dt

import pytest

import intraday_day_check as C


@pytest.mark.live_datasource
def test_upstox_and_moneycontrol_agree_on_a_finished_session():
    today = dt.datetime.now(C.IST).date()
    days = [(today - dt.timedelta(days=n)).isoformat() for n in range(10, 0, -1)]
    row = {"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}
    want = {d: row for d in days}
    up = C.sessions_from(C.fetch_upstox("INE002A01018", days), "RELIANCE", want, [])
    mc = C.sessions_from(C.fetch_mc("RELIANCE", days), "RELIANCE", want, [])
    # MoneyControl sent negative volumes on 2026-12-31 and 2027-01-01 (AF-20270101-10); problem() refuses such a day.
    day = max(d for d in set(up) & set(mc) if all(x["volume"] is not None for x in mc[d]))
    a, b = up[day], mc[day]
    assert len(a) >= 20 and not C.open_close_swapped(a) and not C.open_close_swapped(b)
    exchange = {"open": b[0]["open"], "high": max(x["high"] for x in b), "low": min(x["low"] for x in b),
                "close": b[-1]["close"], "volume": sum(x["volume"] for x in b)}
    assert C.problem(a, exchange) is None
