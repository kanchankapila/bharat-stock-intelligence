"""AF-20261223-42: a live vendor value must not be stored on a session that is already over.

Fetchers date their rows by logical_write_floor (newest stock_ohlcv day), which stays on session T until
T+1's bars load at about 16:20. The Trendlyne catch-up job runs through market hours, so 27,190 of 108,750
trendlyne_adv_tech_daily rows since 2026-10-01 put T+1's live price on T's row, where the models train on it
as if it had been known at T's close."""
import inspect
import os
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FRI, MON = "2026-12-18", "2026-12-21"


class _Holidays:
    """Only the market_holidays read is needed; the rest of the calendar is weekday arithmetic."""
    def __init__(self, *days): self.days = days
    def execute(self, sql, params=()):
        assert "market_holidays" in sql
        return self
    def fetchall(self): return [(d,) for d in self.days]


@pytest.mark.parametrize("now, floor, started", [
    (datetime(2026, 12, 18, 18, 0), FRI, False),   # evening of the same session
    (datetime(2026, 12, 20, 12, 0), FRI, False),   # Sunday: nothing has traded since
    (datetime(2026, 12, 21, 8, 0), FRI, False),    # Monday before the pre-open
    (datetime(2026, 12, 21, 8, 50), FRI, True),    # a slice started now would run into the pre-open
    (datetime(2026, 12, 21, 11, 0), FRI, True),    # Monday, live prices, floor still Friday
    (datetime(2026, 12, 21, 16, 0), FRI, True),    # closed, but Monday's bars are not loaded yet
    (datetime(2026, 12, 21, 16, 30), MON, False),  # Monday's bars are in
    (datetime(2026, 12, 22, 2, 0), FRI, True),     # Monday's load failed: still not Friday's data
])
def test_later_session_started(now, floor, started):
    from as_of import later_session_started
    assert later_session_started(floor, conn=_Holidays(), now=now) is started


def test_a_holiday_is_not_a_later_session():
    from as_of import later_session_started
    assert later_session_started(FRI, conn=_Holidays(MON), now=datetime(2026, 12, 21, 11, 0)) is False


@pytest.mark.parametrize("module", [
    "trendlyne_adv_tech_fetcher", "trendlyne_price_analysis_fetcher", "trendlyne_overview_fetcher",
    "trendlyne_fundamentals_fetcher", "stock_option_chain_fetcher",
])
def test_fetcher_makes_no_request_once_a_later_session_has_started(module, monkeypatch):
    """Behaviour, not wiring: main() returns before it loads a stock list or opens a vendor session."""
    m = __import__(module)
    reached = []

    class _Con:
        def __getattr__(self, name): return lambda *a, **k: None

    monkeypatch.setattr(m, "later_session_started", lambda *a, **k: True, raising=False)
    monkeypatch.setattr(m, "logical_write_floor", lambda *a, **k: FRI)
    for name in ("connect", "get_conn"):
        if hasattr(m, name): monkeypatch.setattr(m, name, lambda *a, **k: _Con())
    if hasattr(m, "ensure_schema"): monkeypatch.setattr(m, "ensure_schema", lambda *a, **k: None)

    def _stop(*a, **k):
        reached.append(True)
        raise RuntimeError("fetch path reached")
    for name in ("_load_stocks", "load_stocks", "load_symbols", "_load_symbols", "get_symbols", "get_fno_symbols"):
        if hasattr(m, name): monkeypatch.setattr(m, name, _stop)
    monkeypatch.setattr(sys, "argv", [module])
    entry = m.main
    if inspect.iscoroutinefunction(entry):
        import asyncio
        asyncio.run(entry())
    else:
        entry()
    assert not reached


def test_pcr_save_writes_nothing_once_a_later_session_has_started(monkeypatch):
    import pcr_fetcher as m

    class _Engine:
        def begin(self): raise AssertionError("wrote live option data onto a finished session")

    monkeypatch.setattr(m, "later_session_started", lambda *a, **k: True, raising=False)
    monkeypatch.setattr(m, "logical_write_floor", lambda *a, **k: FRI)
    cls = next(c for c in vars(m).values() if inspect.isclass(c) and c.__module__ == m.__name__ and hasattr(c, "save"))
    f = cls.__new__(cls)
    f.engine = _Engine()
    assert f.save([{"symbol": "X"}]) == 0
