"""AF-20261222-20/-21/-22: what three fetchers store, and when they admit failure."""
import ast
import datetime
import pathlib
import sys

import pytest

SERVER = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVER))
import delivery_volume_fetcher as dvf
import global_macro_fetcher as gmf
import nt_vix_fetcher as nvf

SPOT = {"last_trade_price": "13.5", "chart_data": "13.4,13.5", "chart_time": "15:28,15:30"}


@pytest.fixture
def writes(monkeypatch):
    calls = []
    monkeypatch.setattr(nvf, "execute", lambda sql, params=None: calls.append(params))
    monkeypatch.setattr(nvf, "executemany", lambda sql, rows: calls.extend(rows))
    return calls


def test_a_run_after_midnight_stores_vix_on_the_session_it_belongs_to(writes, monkeypatch):
    # 2026-12-22 00:40, still finishing Monday's chain.
    monkeypatch.setenv("LOGICAL_TRADING_DATE", "2026-12-21")
    monkeypatch.setattr(nvf, "is_trading_session", lambda d: True)
    nvf.save_spot(SPOT, "INDIAVIX")
    assert writes[0] == ("INDIAVIX", "2026-12-21", 13.5)
    assert {w[2] for w in writes[1:]} == {"2026-12-21"}


def test_vix_is_not_stored_on_a_closed_day(writes, monkeypatch):
    monkeypatch.setenv("LOGICAL_TRADING_DATE", "2026-12-20")  # Sunday
    nvf.save_spot(SPOT, "INDIAVIX")
    assert writes == []


def test_vix_run_fails_when_the_vendor_returns_nothing(monkeypatch):
    monkeypatch.setattr(nvf, "fetch_spot", lambda _p: None)
    assert nvf.main() == 1


class _Resp:
    text = "\n".join([
        "20,1,IRFC,BL,900000,900000,100.00",
        "20,2,IRFC,EQ,1000,250,25.00",
        "20,3,IRFC,N2,10,10,100.00",
        "20,4,TRADEDBE,BE,500,500,100.00",
        "20,5,ONLYBOND,N1,10,10,100.00",
    ])


def test_delivery_keeps_the_equity_row_when_a_symbol_has_several_series(monkeypatch):
    monkeypatch.setattr(dvf, "retry_get", lambda *a, **k: _Resp())
    rows = {r["symbol"]: r for r in dvf.fetch_mto(datetime.date(2026, 12, 21), None)}
    assert set(rows) == {"IRFC", "TRADEDBE"}
    assert (rows["IRFC"]["series"], rows["IRFC"]["delivery_pct"]) == ("EQ", 25.0)


def test_delivery_run_fails_when_a_date_could_not_be_downloaded(pg_db_conn, monkeypatch):
    monkeypatch.setattr(dvf, "connect", lambda: pg_db_conn)
    monkeypatch.setattr(dvf, "fetch_mto", lambda *a: None)
    monkeypatch.setattr(dvf, "backfill_technical_signals", lambda *a: 0)
    monkeypatch.setattr(sys, "argv", ["delivery_volume_fetcher.py", "--date", "2026-12-21", "--force"])
    assert dvf.main() == 1


def test_macro_fetch_reports_that_no_series_was_written(pg_db_conn, monkeypatch):
    def down(*_a, **_k):
        raise RuntimeError("vendor down")
    monkeypatch.setattr(gmf, "connect", lambda: pg_db_conn)
    monkeypatch.setattr(gmf.yf, "download", down)
    assert gmf.fetch_macro(5) == 0


# Files whose timestamp lands in a TIMESTAMPTZ column. A clock reading with no offset is taken as
# UTC, so on the IST production machine it is stored 5.5 hours in the future.
AWARE_WRITERS = ["fii_dii_fetcher.py", "fii_dii_history_fetcher.py", "finbert_scorer.py",
                 "global_macro_fetcher.py", "india_macro_fetcher.py", "mc_eco_calendar_fetcher.py"]


@pytest.mark.parametrize("name", AWARE_WRITERS)
def test_no_naive_timestamp_is_written(name):
    tree = ast.parse((SERVER / name).read_text(encoding="utf-8"))
    naive = [n.lineno for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "isoformat"
             and ast.unparse(n.func.value).endswith("datetime.now()")]
    assert naive == []
