"""Monthly and quarterly feeds write only what changed (AF-20261222-43, -44), on real Postgres."""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import financial_ratios_fetcher as frf
import mf_holdings_fetcher as mfh
import mf_sector_allocation_fetcher as sector
import mf_stock_holdings_fetcher as mfs

OLD, NEW = "2026-10-01", "2026-12-21"
RATIO_COLS = ["fcf_yield_approx", "interest_coverage", "fcf_positive", "debt_coverage_risk",
              "fcf_basis", "fcf_ttm_as_of", *frf._HARVEST_COLUMNS]
MF_COLS = ["mf_net_share_chg_pct", "mf_fund_count", "mf_funds_adding", "mf_funds_trimming",
           "mf_add_trim_ratio", "mf_avg_pct_assets", "mf_big_fund_flow", "mf_holding_pct", "mf_chg_vs_prev"]


@pytest.fixture
def signals(pg_conn):
    types = {"fcf_basis": "TEXT", "fcf_ttm_as_of": "TEXT"}
    cols = ", ".join(f"{c} {types.get(c, 'DOUBLE PRECISION')}" for c in RATIO_COLS + MF_COLS)
    pg_conn.execute(f"CREATE TABLE technical_signals (symbol TEXT, date DATE, {cols})")
    for day in (OLD, NEW):
        pg_conn.execute("INSERT INTO technical_signals (symbol, date, interest_coverage, mf_fund_count, "
                        "mf_holding_pct) VALUES ('X', ?, 1, 1, 1)", (day,))
    pg_conn.commit()
    return pg_conn


def _rows(con, column):
    return {str(r[0]): (r[1], r[2]) for r in con.execute(
        f"SELECT date, {column}, xmin::text FROM technical_signals").fetchall()}


def _only_the_new_row_was_written(before, after, value):
    assert after[OLD] == before[OLD]
    assert after[NEW][0] == value


def test_financial_ratios_leave_rows_before_the_floor_untouched(signals):
    before = _rows(signals, "interest_coverage")
    frf.update_technical_signals("X", {"year_ending": "2026-09-01", "interest_coverage": 9.0}, signals, today=NEW)
    _only_the_new_row_was_written(before, _rows(signals, "interest_coverage"), 9.0)


def test_financial_ratios_still_reach_every_row_after_the_annual_floor(signals):
    frf.update_technical_signals("X", {"year_ending": "2026-03-31", "interest_coverage": 9.0,
                                       "fcf_basis": "capex", "fcf_yield_approx": 4.0}, signals, today=NEW)
    assert [v for v, _ in _rows(signals, "interest_coverage").values()] == [9.0, 9.0]
    assert {d: v for d, (v, _) in _rows(signals, "fcf_yield_approx").items()} == {OLD: None, NEW: 4.0}


def test_a_proxy_yield_at_todays_market_cap_does_not_reach_older_rows(signals):
    frf.update_technical_signals("X", {"year_ending": "2026-03-31", "interest_coverage": 9.0, "fcf_positive": 1,
                                       "fcf_basis": frf.FCF_BASIS_PROXY, "fcf_yield_approx": 4.0}, signals, today=NEW)
    assert {d: v for d, (v, _) in _rows(signals, "fcf_yield_approx").items()} == {OLD: None, NEW: 4.0}
    assert {d: v for d, (v, _) in _rows(signals, "fcf_basis").items()} == {OLD: None, NEW: frf.FCF_BASIS_PROXY}
    assert [v for v, _ in _rows(signals, "interest_coverage").values()] == [9.0, 9.0]


def test_mf_flow_keeps_the_history_an_earlier_disclosure_wrote(signals):
    before = _rows(signals, "mf_fund_count")
    mfs.stamp_technical_signals("X", {"as_of_date": "2026-11-30", "num_funds": 7}, signals)
    _only_the_new_row_was_written(before, _rows(signals, "mf_fund_count"), 7)


def test_mf_holding_keeps_the_history_an_earlier_disclosure_wrote(signals):
    signals.execute("CREATE TABLE stock_mf_holdings (symbol TEXT, date TEXT, mf_holding_pct REAL, "
                    "chg_vs_prev REAL, fetched_at TIMESTAMPTZ, PRIMARY KEY (symbol, date))")
    before = _rows(signals, "mf_holding_pct")
    mfh.upsert_holdings([{"symbol": "X", "mf_holding_pct": 7.0, "as_of_date": "2026-09-30"}], NEW, signals)
    _only_the_new_row_was_written(before, _rows(signals, "mf_holding_pct"), 7.0)


def _scheme_table(con):
    con.execute("CREATE TABLE mf_scheme_sector_allocation (schemeid TEXT, holding_date DATE, sector TEXT, "
                "et_sector_name TEXT, invest_pct REAL, invest_value_cr REAL, mom_change_pct REAL, "
                "fetched_at TIMESTAMPTZ DEFAULT now(), PRIMARY KEY (schemeid, holding_date, sector))")


def test_only_schemes_without_last_months_portfolio_are_asked_again(pg_conn, monkeypatch):
    import pandas as pd
    _scheme_table(pg_conn)
    for sid, held, fetched in [("current", "2026-11-30", "2026-12-20"), ("corrected", "2026-11-30", "2026-12-10"),
                               ("behind", "2026-10-31", "2026-12-20")]:
        pg_conn.execute("INSERT INTO mf_scheme_sector_allocation (schemeid, holding_date, sector, fetched_at) "
                        "VALUES (?, ?, 'Energy', ?)", (sid, held, fetched))
    monkeypatch.setattr(sector, "read_df", lambda sql, params: pd.DataFrame(
        [tuple(r) for r in pg_conn.execute(sql, params).fetchall()], columns=["schemeid"]))
    names = ["behind", "corrected", "current", "never"]
    assert sector.due_schemes(names, datetime.date(2026, 12, 22)) == ["behind", "corrected", "never"]
    # A new month makes every scheme due until its fund discloses.
    assert sector.due_schemes(names, datetime.date(2027, 1, 2)) == names


def test_saving_a_scheme_again_restarts_its_wait(pg_conn, monkeypatch):
    _scheme_table(pg_conn)
    monkeypatch.setattr(sector, "executemany", lambda sql, rows: pg_conn.executemany(sql, rows))
    pg_conn.execute("INSERT INTO mf_scheme_sector_allocation (schemeid, holding_date, sector, fetched_at) "
                    "VALUES ('A', '2026-11-30', 'Energy', '2026-12-01')")
    sector.save_rows("A", [{"holding_date": "2026-11-30", "sector": "Energy", "et_sector_name": "Energy",
                            "invest_pct": 1.0, "invest_value_cr": 1.0, "mom_change_pct": 0.0}])
    age = pg_conn.execute("SELECT now() - fetched_at < interval '1 hour' FROM mf_scheme_sector_allocation").fetchone()[0]
    assert age is True


@pytest.mark.parametrize("answer", ["empty", "error"])
def test_a_quiet_night_still_refreshes_the_daily_features(monkeypatch, answer):
    ran = []

    def capture(_sid):
        if answer == "error":
            raise sector.UpstreamError("timeout")
        return None
    monkeypatch.setattr(sector, "ensure_schema", lambda: None)
    monkeypatch.setattr(sector, "load_universe", lambda limit=None: [str(n) for n in range(100)])
    monkeypatch.setattr(sector, "due_schemes", lambda schemes, _today: schemes[:5])
    monkeypatch.setattr(sector, "capture_scheme", capture)
    monkeypatch.setattr(sector, "aggregate_and_propagate", lambda: ran.append(1) or 13)
    sector.run(sleep_s=0)
    assert ran == [1]


def test_a_vendor_outage_on_a_full_night_still_fails(monkeypatch):
    def capture(_sid):
        raise sector.UpstreamError("timeout")
    monkeypatch.setattr(sector, "ensure_schema", lambda: None)
    monkeypatch.setattr(sector, "load_universe", lambda limit=None: [str(n) for n in range(10)])
    monkeypatch.setattr(sector, "due_schemes", lambda schemes, _today: schemes)
    monkeypatch.setattr(sector, "capture_scheme", capture)
    with pytest.raises(SystemExit):
        sector.run(sleep_s=0)
