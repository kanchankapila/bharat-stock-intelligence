"""Parallel bulk fetches with serial writes (AF-20261222-43).

Six fetchers asked one tolerant vendor for one stock at a time: mf_sector_allocation_fetcher took
24 min of the nightly chain and financial_ratios_fetcher 41 min.
"""
import os
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import financial_ratios_fetcher as frf
import mc_stock_futures_oi_fetcher as mc
import mf_holdings_fetcher as mfh
import mf_sector_allocation_fetcher as sector
import mf_stock_holdings_fetcher as mfs
import working_capital_fetcher as wcf
from fetch_utils import fetch_ahead


def test_results_keep_the_input_order_and_errors_stay_with_their_item():
    def fetch(n):
        time.sleep(0.02 if n % 2 else 0)
        if n == 3:
            raise ValueError("three")
        return n * 10

    out = list(fetch_ahead(range(6), fetch, 3))
    assert [item for item, _, _ in out] == list(range(6))
    assert [result for _, result, _ in out] == [0, 10, 20, None, 40, 50]
    assert [str(error) for _, _, error in out if error] == ["three"]


def test_requests_overlap_but_never_exceed_the_worker_count():
    lock, running, peak = threading.Lock(), 0, 0

    def fetch(_):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.02)
        with lock:
            running -= 1

    list(fetch_ahead(range(20), fetch, 4))
    assert peak == 4


def test_a_caller_that_stops_early_leaves_the_rest_unasked():
    asked = []
    for item, _, _ in fetch_ahead(range(500), lambda n: asked.append(n), 3):
        if item == 5:
            break
    assert len(asked) <= 5 + 2 * 3 + 1


class _Con:
    """Stands in for the run's one connection and records which threads touch it."""

    def __init__(self):
        self.threads = set()

    def __getattr__(self, _name):
        def call(*_a, **_k):
            self.threads.add(threading.get_ident())
            return self
        return call


STOCKS = [(f"S{i}", str(i)) for i in range(12)]


def _overlap_probe(result):
    """A fetch whose first call returns only once a second call is running beside it."""
    lock, calls, second = threading.Lock(), [], threading.Event()

    def fetch(*_a, **_k):
        with lock:
            calls.append(1)
            first = len(calls) == 1
        if first:
            assert second.wait(timeout=5), "the next request waited for this one"
        else:
            second.set()
        return result() if callable(result) else result
    return fetch


def _per_stock(monkeypatch, module, fetch_name, result, process_name="process_stock"):
    con, written, asked, probe = _Con(), [], [], _overlap_probe(result)
    monkeypatch.setattr(sys, "argv", [module.__name__, "--force"])
    monkeypatch.setattr(module, "connect", lambda: con)
    monkeypatch.setattr(module, "ensure_schema", lambda _c: None)
    monkeypatch.setattr(module, "load_stocks", lambda *_a: STOCKS)
    if hasattr(module, "logical_write_floor"):
        monkeypatch.setattr(module, "logical_write_floor", lambda *_a, **_k: "2026-12-21")
    monkeypatch.setattr(module, fetch_name, lambda *_a: asked.append(threading.get_ident()) or probe())

    def process(symbol, *_a, **_k):
        written.append((symbol, threading.get_ident()))
        return {"num_funds": 1}
    monkeypatch.setattr(module, process_name, process)
    module.main()
    assert len(asked) == len(STOCKS)
    return written


@pytest.mark.parametrize("module, fetch_name", [
    (frf, "fetch_statements"), (wcf, "fetch_statements"), (mfs, "fetch_holdings_pages")])
def test_per_stock_fetchers_ask_in_parallel_and_write_on_one_thread(monkeypatch, module, fetch_name):
    written = _per_stock(monkeypatch, module, fetch_name, ([], []))
    assert [s for s, _ in written] == [s for s, _ in STOCKS]
    assert {t for _, t in written} == {threading.get_ident()}


def test_mf_holdings_asks_in_parallel_and_writes_on_one_thread(monkeypatch):
    con, saved = _Con(), []
    monkeypatch.setattr(sys, "argv", ["mf_holdings_fetcher", "--no-skip"])
    monkeypatch.setattr(mfh, "RATE_LIMIT_SEC", 0)
    monkeypatch.setattr(mfh, "connect", lambda: con)
    monkeypatch.setattr(mfh, "load_companyid_map", lambda: dict(STOCKS))
    monkeypatch.setattr(mfh, "core_only", lambda rows: rows)
    for name in ("ensure_schema", "ensure_no_coverage_schema"):
        monkeypatch.setattr(mfh, name, lambda _c: None)
    monkeypatch.setattr(mfh, "record_no_coverage", lambda *_a: None)
    monkeypatch.setattr(mfh, "fetch_mf_holding",
                        _overlap_probe((mfh.VERDICT_OK, {"mf_holding_pct": 1.0})))
    monkeypatch.setattr(mfh, "upsert_holdings",
                        lambda rows, *_a: saved.append((len(rows), threading.get_ident())))
    mfh.main()
    assert saved == [(len(STOCKS), threading.get_ident())]


def test_mf_sector_allocation_asks_in_parallel_and_counts_vendor_errors(monkeypatch):
    saved, probe = [], _overlap_probe([{"sector": "Energy"}])

    def capture(sid):
        rows = probe()
        if sid == "3":
            raise sector.UpstreamError("timeout")
        return rows
    monkeypatch.setattr(sector, "ensure_schema", lambda: None)
    monkeypatch.setattr(sector, "load_universe", lambda limit=None: [c for _, c in STOCKS])
    monkeypatch.setattr(sector, "due_schemes", lambda schemes, _today: schemes)
    monkeypatch.setattr(sector, "capture_scheme", capture)
    monkeypatch.setattr(sector, "save_rows", lambda sid, _r: saved.append((sid, threading.get_ident())))
    monkeypatch.setattr(sector, "aggregate_and_propagate", lambda: 1)
    sector.run(sleep_s=0)
    assert [s for s, _ in saved] == [c for _, c in STOCKS if c != "3"]
    assert {t for _, t in saved} == {threading.get_ident()}


def test_futures_oi_asks_in_parallel_and_one_bad_stock_does_not_stop_the_run(monkeypatch):
    import datetime
    written, probe = [], _overlap_probe(lambda: [{"expiry": "2026-12-29"}])

    def fetch(sc_id, as_of=None):
        rows = probe()
        if sc_id == "4":
            raise OSError("reset")
        return rows
    monkeypatch.setattr(mc, "is_trading_session", lambda *_a, **_k: True)
    monkeypatch.setattr(mc, "ensure_schema", lambda: None)
    monkeypatch.setattr(mc, "load_mc_symbol_map", lambda _s=None: dict(STOCKS))
    monkeypatch.setattr(mc, "fetch_symbol", fetch)
    monkeypatch.setattr(mc, "write_rows", lambda rows, _d: written.extend(r["symbol"] for r in rows) or len(rows))
    mc.run(now=datetime.datetime(2026, 12, 21, 20, 0), sleep=0)
    assert written == sorted(s for s, c in STOCKS if c != "4")
