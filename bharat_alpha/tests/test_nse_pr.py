import datetime as dt

import pytest

from bharat_alpha.ingest.sources.nse_pr import classify_purpose, parse_bc

HEADER = "SERIES,SYMBOL,SECURITY,RECORD_DT,BC_STRT_DT,BC_END_DT,EX_DT,ND_STRT_DT,ND_END_DT,PURPOSE\n"


def bc(rows: list[tuple[str, dt.date, str]]) -> str:
    return HEADER + "".join(f'EQ,{s},X LTD,{d:%d-%b-%Y},,,{d:%d-%b-%Y},,,"{p}"\n' for s, d, p in rows)


@pytest.mark.parametrize("purpose,kind,factor", [
    ("BONUS 1:1", "bonus", 0.5),
    ("BONUS 2:5", "bonus", 5 / 7),
    ("FACE VALUE SPLIT (SUB-DIVISION) - FROM RS 10/- PER SHARE TO RS 2/- PER SHARE", "split", 0.2),
    ("FACE VALUE SPLIT FROM RS.10/- TO RE.1/-", "split", 0.1),
    ("CONSOLIDATION OF SHARES FROM RS 1/- TO RS 10/-", "consolidation", 10.0),
    ("INTERIM DIVIDEND - RS 5 PER SHARE", "dividend", None),
    ("RIGHTS 1:4 @ PREMIUM RS 90/-", "rights", None),
    ("ANNUAL GENERAL MEETING", "other", None),
])
def test_purpose_gives_a_factor_only_when_the_ratio_is_unambiguous(purpose, kind, factor):
    k, f = classify_purpose(purpose)
    assert k == kind and (f == pytest.approx(factor) if factor else f is None)


def test_parse_requires_the_core_columns():
    rows = parse_bc(bc([("ABC", dt.date(2026, 9, 25), "BONUS 1:1")]))
    assert rows[0]["ex_date"] == dt.date(2026, 9, 25) and rows[0]["expected_factor"] == 0.5
    with pytest.raises(ValueError):
        parse_bc("SYMBOL,PURPOSE\nABC,BONUS 1:1\n")


def test_derived_factors_are_checked_against_the_exchange_record(conn):
    from bharat_alpha.db import read_df
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.ingest.sources.nse_pr import NsePrBundle
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars
    from bharat_alpha.quality.checks import check_adjustments
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=60, seed=13)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()
    split_sym, split_day = sim.events["split"]
    last = sim.dates[-1]
    assert check_adjustments(conn, last)[0].status == "warn"                     # nothing to compare: never a pass

    # the exchange records the planted 2:1 split -> derived factor 0.5 matches
    assert run_connector(conn, NsePrBundle(), split_day,
                         raw=bc([(split_sym, split_day, "FACE VALUE SPLIT FROM RS 10/- TO RS 5/-")]))[0] == "success"
    res = {r.check_id: r for r in check_adjustments(conn, last)}
    assert res["adjustments:vs_exchange"].status == "pass" and res["adjustments:unexplained"].status == "pass"

    # a recorded bonus the price data never adjusted for is a failure, naming it
    other = "SIM003"
    bonus_day = sim.dates[-5]
    run_connector(conn, NsePrBundle(), bonus_day, raw=bc([(other, bonus_day, "BONUS 1:1")]))
    res = {r.check_id: r for r in check_adjustments(conn, last)}
    assert res["adjustments:vs_exchange"].status == "fail" and "no derived factor" in res["adjustments:vs_exchange"].detail

    # Live NSE counterexample (AISL/MOLDTECH/MOLDTKPAC, 2026-10-09): PREV_CLOSE stayed
    # unadjusted while the raw ex-date OHLC halved. The official ratio may fill that gap only
    # when the observed price discontinuity corroborates it.
    corroborated = read_df(conn, """SELECT s.symbol FROM alpha.daily_bar b
                                     JOIN alpha.symbol_history s USING (instrument_id)
                                    WHERE b.trade_date=%s AND s.valid_to IS NULL
                                      AND s.symbol NOT IN (%s,%s)
                                    ORDER BY s.symbol LIMIT 1""",
                           (bonus_day, other, split_sym)).symbol[0]
    iid = int(read_df(conn, "SELECT instrument_id FROM alpha.symbol_history WHERE symbol=%s", (corroborated,)).iloc[0, 0])
    prior = float(read_df(conn, """SELECT close FROM alpha.daily_bar WHERE instrument_id=%s AND trade_date<%s
                                   ORDER BY trade_date DESC LIMIT 1""", (iid, bonus_day)).close[0])
    ex_price = prior * 0.5
    with conn.cursor() as cur:
        cur.execute("""UPDATE alpha.daily_bar
                          SET open=%s, high=%s, low=%s, close=%s, vwap=%s
                        WHERE instrument_id=%s AND trade_date=%s""",
                    (ex_price, ex_price * 1.01, ex_price * 0.99, ex_price, ex_price, iid, bonus_day))
    run_connector(conn, NsePrBundle(), bonus_day, raw=bc([(corroborated, bonus_day, "BONUS 1:1")]))
    derive_adjustments(conn, bonus_day)
    filled = read_df(conn, "SELECT factor, source FROM alpha.adjustment WHERE instrument_id=%s AND ex_date=%s",
                     (iid, bonus_day))
    assert filled.factor[0] == pytest.approx(0.5)
    assert filled.source[0] == "nse_pr_bc_observed_gap"
    # and a derived factor the exchange did not record is flagged
    with conn.cursor() as cur:
        cur.execute("DELETE FROM alpha.corporate_event WHERE source='nse_pr_bc' AND event_type='split'")
    assert {r.check_id: r for r in check_adjustments(conn, last)}["adjustments:unexplained"].status == "warn"
    assert len(read_df(conn, "SELECT 1 FROM alpha.adjustment")) >= 1
    # every status must be one alpha.dq_result accepts (a 'skip' here once broke run_checks)
    allowed = set(read_df(conn, """SELECT unnest(regexp_matches(pg_get_constraintdef(oid), '''(\\w+)''', 'g')) s
                                    FROM pg_constraint WHERE conname = 'dq_result_status_check'""").s)
    assert allowed >= {"pass", "warn", "fail"}
    assert {r.status for r in check_adjustments(conn, last)} <= allowed


@pytest.mark.parametrize("purpose,factor", [
    ("FV SPLT FRM RS 5 TO RE 1", 0.2),
    ("FV SPLT FRM RS 5 TO RS 2", 0.4),
    ("FV SPLT FRM RS10 TO RE1", 0.1),
    ("FVSPLT FRM RS 10 TO RE 1", 0.1),
    ("FVSPLT FRM RS 10 TO RS 2", 0.2),
    ("FVSPLT FRM RS 10 TO RS 5", 0.5),
    ("FVSPLT FRM RS 5 TO RE 1", 0.2),
])
def test_the_abbreviated_split_text_nse_actually_publishes(purpose, factor):
    # every split NSE's PR file carried from 2026-09-30 to 2026-12-01 was stored as 'other'
    kind, f = classify_purpose(purpose)
    assert kind == "split" and f == pytest.approx(factor)


def test_a_special_dividend_abbreviation_is_not_a_split():
    kind, f = classify_purpose("SPLDIV - RS 21 PER SH")
    assert kind != "split" and f is None


@pytest.mark.parametrize("declared,adjusted", [("FVSPLT FRM RS 10 TO RS 2", True),
                                               ("FVSPLT FRM RS 10 TO RS 5", False),
                                               (None, False)])
def test_a_large_split_left_on_the_old_prev_close_is_applied_only_when_declared_ratio_matches(conn, declared, adjusted):
    # Live INTERARCH 2026-11-30: PREV_CLOSE stayed on the old basis, so the -80% ex-date bar was
    # flagged implausible_move, and a flagged bar could never corroborate the exchange's own action.
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.ingest.sources.nse_pr import NsePrBundle
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars, load_panel
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=40, seed=13)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    day = sim.dates[25]
    with conn.cursor() as cur:
        cur.execute("""SELECT s.symbol, s.instrument_id FROM alpha.symbol_history s WHERE s.valid_to IS NULL
                       AND s.symbol <> %s ORDER BY 1 LIMIT 1""", (sim.events["split"][0],))
        sym, iid = cur.fetchone()
        cur.execute("""UPDATE alpha.daily_bar SET open = open * 0.2, high = high * 0.2, low = low * 0.2,
                       close = close * 0.2, vwap = vwap * 0.2,
                       prev_close = CASE WHEN trade_date = %s THEN prev_close ELSE prev_close * 0.2 END
                       WHERE instrument_id = %s AND trade_date >= %s""", (day, iid, day))
    if declared:
        assert run_connector(conn, NsePrBundle(), day, raw=bc([(sym, day, declared)]))[0] == "success"
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT is_suspect FROM alpha.daily_bar WHERE instrument_id = %s AND trade_date = %s", (iid, day))
        suspect = cur.fetchone()[0]
        cur.execute("SELECT factor::float8 FROM alpha.adjustment WHERE instrument_id = %s AND ex_date = %s", (iid, day))
        rows = cur.fetchall()
    if adjusted:
        assert not suspect and rows == [(pytest.approx(0.2),)]
        close = load_panel(conn, sim.dates[0], sim.dates[-1]).close[iid]
        assert close.ffill().pct_change().abs().max() < 0.3
    else:
        assert suspect and rows == []


def test_demerger_is_its_own_kind_with_no_ratio():
    assert classify_purpose("DEMERGER") == ("demerger", None)


@pytest.mark.parametrize("declared", [True, False])
def test_a_declared_demerger_uses_the_ex_date_open_as_its_factor(conn, declared):
    # Live VERANDA 2026-10-06 (28.40 open on 212.76) and BHAGYANGR 2026-10-08: flagged implausible_move
    # and left as -86% / -91% days. bharat_intel's declared seam for both is exactly open / previous close.
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.ingest.sources.nse_pr import NsePrBundle
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars

    sim = simulate_small()
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    day = sim.dates[25]
    with conn.cursor() as cur:
        cur.execute("""SELECT s.symbol, s.instrument_id FROM alpha.symbol_history s WHERE s.valid_to IS NULL
                       AND s.symbol <> %s ORDER BY 1 LIMIT 1""", (sim.events["split"][0],))
        sym, iid = cur.fetchone()
        cur.execute("""UPDATE alpha.daily_bar SET open = open * 0.15, high = high * 0.15, low = low * 0.15,
                       close = close * 0.15, vwap = vwap * 0.15,
                       prev_close = CASE WHEN trade_date = %s THEN prev_close ELSE prev_close * 0.15 END
                       WHERE instrument_id = %s AND trade_date >= %s""", (day, iid, day))
        cur.execute("""SELECT b.open / p.close FROM alpha.daily_bar b, alpha.daily_bar p WHERE b.instrument_id = %s
                       AND p.instrument_id = %s AND b.trade_date = %s AND p.trade_date = %s""",
                    (iid, iid, day, sim.dates[24]))
        expected = float(cur.fetchone()[0])
    if declared:
        assert run_connector(conn, NsePrBundle(), day, raw=bc([(sym, day, "DEMERGER")]))[0] == "success"
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT is_suspect FROM alpha.daily_bar WHERE instrument_id = %s AND trade_date = %s", (iid, day))
        suspect = cur.fetchone()[0]
        cur.execute("SELECT factor::float8, source FROM alpha.adjustment WHERE instrument_id = %s AND ex_date = %s",
                    (iid, day))
        rows = cur.fetchall()
    if declared:
        assert not suspect and rows == [(pytest.approx(expected), "nse_pr_bc_demerger_open")]
    else:
        assert suspect and rows == []


def simulate_small():
    from bharat_alpha.sim import simulate
    return simulate(n_stocks=6, n_days=40, seed=13)


def test_a_split_and_a_bonus_on_one_ex_date_are_applied_together(conn):
    # Live BOSCHLTD 2026-12-23: 10-to-2 split and 3:1 bonus, 54,735 to 3,270. Neither ratio alone matched the
    # move, so the bar was flagged and the panel kept a -95% day.
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    from bharat_alpha.ingest.sources.nse_pr import NsePrBundle
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars, load_panel
    from bharat_alpha.quality.checks import check_adjustments
    from bharat_alpha.sim import simulate

    sim = simulate(n_stocks=6, n_days=40, seed=13)
    for d in sim.dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])
    day = sim.dates[25]
    with conn.cursor() as cur:
        cur.execute("""SELECT s.symbol, s.instrument_id FROM alpha.symbol_history s WHERE s.valid_to IS NULL
                       AND s.symbol <> %s ORDER BY 1 LIMIT 1""", (sim.events["split"][0],))
        sym, iid = cur.fetchone()
        cur.execute("""UPDATE alpha.daily_bar SET open = open * 0.05, high = high * 0.05, low = low * 0.05,
                       close = close * 0.05, vwap = vwap * 0.05,
                       prev_close = CASE WHEN trade_date = %s THEN prev_close ELSE prev_close * 0.05 END
                       WHERE instrument_id = %s AND trade_date >= %s""", (day, iid, day))
    assert run_connector(conn, NsePrBundle(), day, raw=bc([(sym, day, "FVSPLT FRM RS 10 TO RS 2"),
                                                           (sym, day, "BONUS 3:1")]))[0] == "success"
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT factor::float8 FROM alpha.adjustment WHERE instrument_id = %s AND ex_date = %s", (iid, day))
        assert cur.fetchall() == [(pytest.approx(0.05),)]
    assert load_panel(conn, sim.dates[0], sim.dates[-1]).close[iid].ffill().pct_change().abs().max() < 0.3
    res = {r.check_id: r for r in check_adjustments(conn, sim.dates[-1])}["adjustments:vs_exchange"]
    assert sym and f"iid {iid} " not in res.detail
