import importlib.util
import os
import sys
from types import SimpleNamespace
from datetime import date, timedelta

import pytest


@pytest.fixture(scope="module")
def scan():
    path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "ohlcv_mc_basis_scan.py")
    spec = importlib.util.spec_from_file_location("ohlcv_mc_basis_scan", os.path.abspath(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rows(ratios, start=date(2024, 1, 1), mc=100.0):
    return [(start + timedelta(days=i), mc * r, mc) for i, r in enumerate(ratios)]


def test_dividend_drift_is_not_a_break(scan):
    # yfinance's dividend adjustment moves the ratio to MC in small steps; none is a basis error.
    ratios = [1.0] * 50 + [0.99] * 50 + [0.98] * 50 + [0.97] * 50
    assert scan.find_basis_breaks(_rows(ratios)) == []


def test_single_bar_at_wrong_basis_is_a_spike(scan):
    ratios = [1.0] * 30 + [0.668] + [1.0] * 30
    breaks = scan.find_basis_breaks(_rows(ratios))
    assert [(b["kind"], b["start"], b["n_bars"]) for b in breaks] == [("spike", date(2024, 1, 31), 1)]
    assert breaks[0]["ratio"] == pytest.approx(0.668, rel=1e-3)


def test_two_bar_spike(scan):
    ratios = [1.0] * 10 + [10.0, 10.0] + [1.0] * 10
    breaks = scan.find_basis_breaks(_rows(ratios))
    assert [(b["kind"], b["n_bars"]) for b in breaks] == [("spike", 2)]


def test_stretch_on_other_basis_is_reported_once_with_both_ends(scan):
    ratios = [1.0] * 20 + [1.63] * 90 + [1.0] * 20
    breaks = scan.find_basis_breaks(_rows(ratios))
    assert len(breaks) == 1
    b = breaks[0]
    assert (b["kind"], b["start"], b["end"], b["n_bars"]) == ("stretch", date(2024, 1, 21), date(2024, 4, 19), 90)
    assert b["ratio"] == pytest.approx(1.63, rel=1e-3)


def test_unreversed_step_is_a_seam(scan):
    ratios = [0.1] * 40 + [1.0] * 40
    breaks = scan.find_basis_breaks(_rows(ratios))
    assert [(b["kind"], b["start"]) for b in breaks] == [("seam", date(2024, 2, 10))]
    assert breaks[0]["ratio"] == pytest.approx(10.0, rel=1e-3)


def test_unusable_prices_are_skipped(scan):
    rows = _rows([1.0] * 10)
    rows[5] = (rows[5][0], None, 100.0)
    rows[6] = (rows[6][0], 100.0, 0.0)
    assert scan.find_basis_breaks(rows) == []


def test_one_tick_noise_on_a_penny_stock_is_not_a_break(scan):
    # A Rs 0.05 tick is ~3.4% of a Rs 1.45 price (AQYLON); a one-tick disagreement is not a basis error.
    start = date(2024, 1, 1)
    rows = [(start + timedelta(days=i), 1.45 - (0.05 if i % 7 == 3 else 0.0), 1.45) for i in range(40)]
    assert scan.find_basis_breaks(rows) == []
    rows[20] = (rows[20][0], 0.145, 1.45)
    assert [b["kind"] for b in scan.find_basis_breaks(rows)] == ["spike"]


@pytest.mark.parametrize("stored,mc", [(float("inf"), 100), (100, float("inf")), (float("inf"), float("inf"))])
def test_nonfinite_prices_do_not_mint_basis_breaks(scan, stored, mc):
    rows = _rows([1.0] * 10)
    rows[5] = (rows[5][0], stored, mc)
    assert scan.find_basis_breaks(rows) == []


def test_symbol_capture_reports_invalid_prices_and_usable_overlap(scan, monkeypatch):
    rows = [("X", f"2024-01-0{i}", 100, 101, 99, 100, 1000) for i in (1, 2)]
    monkeypatch.setitem(sys.modules, "mc_ohlcv_backfill", SimpleNamespace(fetch_one=lambda *args: ("X", "ok", rows)))
    monkeypatch.setattr(scan, "_stored_closes", lambda sym: {"2024-01-01": 100, "2024-01-02": float("inf")})
    assert scan.scan_symbol("X", None, 0.03, 3) == ("X", "invalid_prices", [], 1)
    monkeypatch.setattr(scan, "_stored_closes", lambda sym: {})
    assert scan.scan_symbol("X", None, 0.03, 3) == ("X", "no_overlap", [], 0)


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("workers", [2, 7])
def test_cli_bounds_submission_and_reports_partial_capture(scan, monkeypatch, tmp_path, capsys, failed, workers):
    outstanding = peak = 0

    class Future:
        def __init__(self, fn, args):
            self.fn, self.args = fn, args

        def result(self):
            nonlocal outstanding
            outstanding -= 1
            return self.fn(*self.args)

    class Executor:
        def __init__(self, max_workers):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def submit(self, fn, *args):
            nonlocal outstanding, peak
            outstanding += 1
            peak = max(peak, outstanding)
            return Future(fn, args)

    monkeypatch.setattr(scan, "ThreadPoolExecutor", Executor)
    monkeypatch.setattr(scan, "as_completed", iter, raising=False)
    monkeypatch.setattr(scan, "wait", lambda pending, **kw: ({next(iter(pending))}, set()), raising=False)
    monkeypatch.setattr(scan, "scan_symbol", lambda sym, *args: (sym, "failed" if failed and sym == "A" else "ok", [], 10))
    monkeypatch.setitem(sys.modules, "mc_ohlcv_backfill", SimpleNamespace(HEADERS={}))
    monkeypatch.setattr(sys, "argv", ["basis-scan", "--symbols", "A,B,C,D,E,F,G", "--workers", str(workers),
                                    "--out", str(tmp_path / "scan.csv")])
    result = scan.main()
    assert peak <= workers
    assert outstanding == 0
    assert result == int(failed)
    assert "7 symbols" in capsys.readouterr().out
