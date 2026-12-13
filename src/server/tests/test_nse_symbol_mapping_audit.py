import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nse_symbol_mapping_audit as audit


def test_parse_symbol_changes_requires_complete_official_shape(monkeypatch):
    monkeypatch.setattr(audit, "MIN_SYMBOL_CHANGES", 1)
    rows = audit.parse_symbol_changes(
        "NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE\n"
        "Example Ltd,OLDCO,NEWCO,01-NOV-2026\n"
    )
    assert rows[0]["old_symbol"] == "OLDCO"
    assert rows[0]["new_symbol"] == "NEWCO"
    assert rows[0]["effective_date"].isoformat() == "2026-11-01"
    with pytest.raises(ValueError, match="columns missing"):
        audit.parse_symbol_changes("name,old,new,date\n")


def test_resolves_rename_chains_only_to_current_nse_symbols():
    changes = [
        {"old_symbol": "OLDEST", "new_symbol": "OLDCO", "effective_date": audit.dt.date(2025, 1, 1)},
        {"old_symbol": "OLDCO", "new_symbol": "NEWCO", "effective_date": audit.dt.date(2026, 1, 1)},
    ]
    assert audit.resolve_current_symbol("OLDEST", changes, {"NEWCO"}) == "NEWCO"
    assert audit.resolve_current_symbol("OLDCO", changes, {"NEWCO"}) == "NEWCO"
    assert audit.resolve_current_symbol("UNRELATED", changes, {"NEWCO"}) is None


def test_audit_flags_old_static_ticker_and_provider_id_mismatch():
    equity = [{"symbol": "NEWCO", "name": "New Company Limited", "isin": "INE000A01001"}]
    changes = [{"old_symbol": "OLDCO", "new_symbol": "NEWCO", "effective_date": audit.dt.date(2026, 1, 1)}]
    master = [{"symbol": "NEWCO", "name": "New Company Limited", "isin": "INE000A01001",
               "status": "ACTIVE", "admission_reason": "official_nse_equity_master_and_60_sessions",
               "mcsymbol": "MCNEW", "tlid": "123", "stockid": None, "companyid": None,
               "tickertape_sid": None, "fincode": None, "scripcode": None}]
    static = {"stocklist.ts": [{"symbol": "OLDCO", "mcsymbol": "MCOLD"},
                               {"symbol": "NEWCO", "mcsymbol": "MCSTALE"}]}

    report = audit.build_audit(equity, changes, master, static)

    assert {row["kind"] for row in report["findings"]} == {"stale_ticker", "provider_id_mismatch"}
    assert report["status"] == "partial"
    assert report["provider_ids_live_verified"] is False


def _admission_fixture():
    equity = [{"symbol": "NEWLIST", "name": "New Listing Limited", "isin": "INE000A01002"},
              {"symbol": "LONGGAP", "name": "Long History Limited", "isin": "INE000A01003"}]
    return equity, [], []


def test_new_listing_below_admission_threshold_is_pending_not_a_finding():
    equity, changes, master = _admission_fixture()
    report = audit.build_audit(equity, changes, master, {}, admission_sessions={"NEWLIST": 12, "LONGGAP": 780})

    flagged = {row["symbol"] for row in report["findings"] if row["kind"] == "nse_master_not_active"}
    assert flagged == {"LONGGAP"}  # 780 sessions and still no row: a real admission gap
    assert report["pending_admission"] == ["NEWLIST"]


def test_without_session_counts_every_missing_row_is_still_a_finding():
    equity, changes, master = _admission_fixture()
    report = audit.build_audit(equity, changes, master, {})

    assert {row["symbol"] for row in report["findings"]} == {"NEWLIST", "LONGGAP"}


def test_a_symbol_nse_still_lists_is_never_stale_even_if_an_old_alias_chain_names_it():
    # DTIL (Dhunseri Tea) and DVL (Dhunseri Ventures) both trade today; symbolchange.csv still carries DTIL -> DVL.
    equity = [{"symbol": "DTIL", "name": "Dhunseri Tea & Industries Limited", "isin": "INE341R01014"},
              {"symbol": "DVL", "name": "Dhunseri Ventures Limited", "isin": "INE477B01010"}]
    changes = [{"old_symbol": "DTIL", "new_symbol": "DVL", "effective_date": audit.dt.date(2021, 1, 1)}]
    master = [{"symbol": s, "name": n, "isin": i, "status": "ACTIVE", "admission_reason": "x", "mcsymbol": None,
               "tlid": None, "stockid": None, "companyid": None, "tickertape_sid": None, "fincode": None,
               "scripcode": None} for s, n, i in [(r["symbol"], r["name"], r["isin"]) for r in equity]]
    report = audit.build_audit(equity, changes, master, {"stocklist.ts": [{"symbol": "DTIL"}, {"symbol": "DVL"}]})

    assert [f for f in report["findings"] if f["kind"] == "stale_ticker"] == []


def test_listed_symbol_with_a_non_active_row_but_too_few_sessions_is_pending_not_a_finding():
    equity = [{"symbol": "THINCO", "name": "Thin Limited", "isin": "INE000A01004"}]
    master = [{"symbol": "THINCO", "name": "Thin Limited", "isin": "INE000A01004", "status": "DELISTED",
               "admission_reason": None, "mcsymbol": None, "tlid": None, "stockid": None, "companyid": None,
               "tickertape_sid": None, "fincode": None, "scripcode": None}]
    report = audit.build_audit(equity, [], master, {}, admission_sessions={"THINCO": 5})

    assert report["findings"] == []
    assert report["pending_admission"] == ["THINCO"]
