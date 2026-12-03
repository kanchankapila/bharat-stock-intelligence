"""Split/bonus factors for the legacy-imported history (AF-20261104-04).

Legacy `nse_universe_history` keeps PREV_CLOSE on the old share basis on an ex-date, so
`derive_adjustments` infers nothing for 2021-01..2026-09-28: live 2026-12-03, 801 one-day closes
below 0.65x of the previous close carried 18 adjustment rows (BAJFINANCE 2025-06-16, a 1:2 split
plus a 4:1 bonus, read -90%). The legacy platform's TEJ-repaired `stock_ohlcv` supplies the factor:
raw close gap / adjusted close gap across the ex-date.
"""
import pytest

from bharat_alpha.ingest.sources.legacy_bridge import legacy_factor


def test_adjusted_series_factor_beats_a_mis_sized_table_factor():
    # AJANTPHARM 2022-06-22: a 2:3 bonus the legacy table recorded as 0.70
    f, src = legacy_factor(raw_gap=0.65993, adj_gap=0.98990, table_factor=0.70, table_source="bhavcopy_prev_close")
    assert f == pytest.approx(2 / 3, abs=1e-4) and src == "legacy_ohlcv_implied"


def test_nothing_when_the_price_gap_contradicts_the_recorded_action():
    # CGCL 2024-03-05 shape: a recorded 0.5 but the price fell 70%, and the adjusted series agrees
    # it was a 40% move, so neither source explains the day
    assert legacy_factor(raw_gap=0.30, adj_gap=0.60, table_factor=0.5, table_source="bhavcopy_prev_close") is None


def test_declared_ratio_only_without_the_adjusted_series_and_only_when_the_gap_agrees():
    assert legacy_factor(0.49, None, 0.5, "mc_corporate_action") == (0.5, "legacy_declared_ratio")
    assert legacy_factor(0.49, None, 0.5, "bhavcopy_prev_close") is None   # price-derived: proves nothing
    assert legacy_factor(0.95, None, 0.5, "mc_corporate_action") is None


def _bars(conn, iid):
    from bharat_alpha.db import read_df
    return read_df(conn, "SELECT trade_date, close FROM alpha.daily_bar WHERE instrument_id=%s ORDER BY trade_date", (iid,))


def test_legacy_ex_date_gets_a_factor_and_the_panel_loses_its_minus_90(conn, legacy_db):
    from bharat_alpha.db import read_df
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.legacy_bridge import import_legacy_adjustments
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars, load_panel
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=40, seed=13)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    special = {sim.events[k][0] for k in ("split", "bad_print", "rename", "delist", "listing")}
    syms = sorted(read_df(conn, "SELECT symbol FROM alpha.symbol_history WHERE valid_to IS NULL").symbol)
    target, quiet = [s for s in syms if s not in special][:2]
    iid = {s: int(read_df(conn, "SELECT instrument_id FROM alpha.symbol_history WHERE symbol=%s", (s,)).iloc[0, 0])
           for s in (target, quiet)}
    ex = sim.dates[20]
    # legacy shape: prices on the new basis from the ex-date, PREV_CLOSE still on the old one that day
    with conn.cursor() as cur:
        cur.execute("""UPDATE alpha.daily_bar SET open=open*0.1, high=high*0.1, low=low*0.1, close=close*0.1,
                              vwap=vwap*0.1, prev_close=CASE WHEN trade_date > %s THEN prev_close*0.1 ELSE prev_close END
                        WHERE instrument_id=%s AND trade_date >= %s""", (ex, iid[target], ex))
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()
    assert read_df(conn, "SELECT 1 FROM alpha.adjustment WHERE instrument_id=%s AND ex_date=%s", (iid[target], ex)).empty

    raw = _bars(conn, iid[target])
    with legacy_db.cursor() as cur:
        cur.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT)")
        cur.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, close DOUBLE PRECISION)")
        cur.execute("INSERT INTO ohlcv_adjustment_factors VALUES (%s,%s,0.105,'bhavcopy_prev_close'), (%s,%s,0.5,'bhavcopy_prev_close')",
                    (target, ex, quiet, ex))
        for r in raw.itertuples():         # the legacy adjusted series: back-adjusted by 0.1 before the ex-date
            cur.execute("INSERT INTO stock_ohlcv VALUES (%s,%s,%s)", (target, r.trade_date, r.close * (0.1 if r.trade_date < ex else 1)))
        for r in _bars(conn, iid[quiet]).itertuples():
            cur.execute("INSERT INTO stock_ohlcv VALUES (%s,%s,%s)", (quiet, r.trade_date, r.close))
    legacy_db.commit()

    # native exchange bars are derive_adjustments' and nse_pr_bc's job, never this importer's
    assert import_legacy_adjustments(conn, legacy_db)["written"] == 0
    with conn.cursor() as cur:
        cur.execute("UPDATE alpha.daily_bar SET source='legacy_bhavcopy' WHERE instrument_id = ANY(%s)", (list(iid.values()),))
    stats = import_legacy_adjustments(conn, legacy_db)
    conn.commit()
    got = read_df(conn, "SELECT instrument_id, factor, source FROM alpha.adjustment WHERE ex_date=%s AND instrument_id = ANY(%s)",
                  (ex, list(iid.values())))                                 # the sim's own split may share the date
    assert list(got.instrument_id) == [iid[target]]                        # the quiet stock's 0.5 is not corroborated
    assert got.factor[0] == pytest.approx(0.1, rel=1e-4) and got.source[0] == "legacy_ohlcv_implied"
    assert stats["written"] == 1 and import_legacy_adjustments(conn, legacy_db)["written"] == 0

    close = load_panel(conn, sim.dates[0], sim.dates[-1]).close[iid[target]].dropna()
    assert close.pct_change().dropna().abs().max() < 0.25                  # no -90% anywhere in the history
