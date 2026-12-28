"""closed_at_high_shadow: forward test of 'closed at the high on a >=5% gain -> buy next open, sell the open after'
(AF-20261217-12). Rules frozen by docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import closed_at_high_shadow as cah  # noqa: E402

P = cah.PROTOCOL


def _bhav(n_sessions=262, n_syms=4, turnover=3000.0):
    """Flat 100-rupee stocks with ADT Rs 30 cr; tests then edit single sessions."""
    dates = pd.bdate_range("2025-11-03", periods=n_sessions)
    rows = []
    for s in range(n_syms):
        for d in dates:
            rows.append(dict(symbol=f"S{s}", date=d, prev_close=100.0, open=100.0, high=101.0, low=99.0,
                             close=100.0, turnover_lacs=turnover))
    return pd.DataFrame(rows), dates


def _set(df, sym, d, **kw):
    m = (df.symbol == sym) & (df.date == d)
    for k, v in kw.items():
        df.loc[m, k] = v


def test_event_needs_close_at_the_high_and_a_band_sized_gain():
    df, dates = _bhav()
    d = dates[255]
    _set(df, "S0", d, close=105.0, high=105.0)            # event: +5% closed at the high
    _set(df, "S1", d, close=105.0, high=105.5)            # not at the high
    _set(df, "S2", d, close=104.9, high=104.9)            # +4.9%: below the 4.95% floor
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    ev = f[f.event]
    assert list(zip(ev.symbol, ev.date)) == [("S0", d)]


def test_event_needs_250_prior_sessions_and_rejects_seam_sized_moves():
    df, dates = _bhav()
    _set(df, "S0", dates[249], close=105.0, high=105.0)   # only 249 prior rows
    _set(df, "S1", dates[255], close=140.0, high=140.0)   # +40%: a seam, not a trade
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    assert not f.event.any()


def test_tier_comes_from_the_prior_20_sessions_turnover():
    df, dates = _bhav(turnover=600.0)                      # Rs 6 cr: the 5 cr tier only
    d = dates[255]
    _set(df, "S0", d, close=105.0, high=105.0, turnover_lacs=90000.0)   # today's own turnover must not count
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    row = f[f.event].iloc[0]
    assert row.adt_lacs == pytest.approx(600.0)
    assert not row.tier25 and row.tier5


def test_trade_return_is_next_open_to_the_following_open_through_nse_prev_close():
    df, dates = _bhav()
    d, d1, d2 = dates[255], dates[256], dates[257]
    _set(df, "S0", d, close=105.0, high=105.0)
    _set(df, "S0", d1, prev_close=105.0, open=106.0, high=110.0, close=108.0)
    # D+2 on a new basis (a 1:2 split): load_bhav has put the factor into prev_close (54), so the open of 55 is a +1.85% gap
    _set(df, "S0", d2, prev_close=54.0, open=55.0, high=56.0, low=54.0, close=55.0)
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    r = f[f.event].iloc[0]
    assert r.gap1 == pytest.approx(106.0 / 105.0 - 1)
    assert r.oo == pytest.approx((108.0 / 106.0) * (55.0 / 54.0) - 1)


def test_gap_at_or_above_4_9_pct_is_not_entered_and_missing_next_session_is_unpriced():
    df, dates = _bhav()
    d, d1 = dates[255], dates[256]
    for s in ("S0", "S1"):
        _set(df, s, d, close=105.0, high=105.0)
    _set(df, "S0", d1, prev_close=105.0, open=110.2, high=111.0, close=110.0)   # +4.95% gap: likely locked
    df = df[~((df.symbol == "S1") & (df.date == d1))]                           # S1 missing on D+1
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    day = cah.grade_session(f, d, nifty_oo=0.0, p=P)
    st = {e["symbol"]: e["status"] for e in day["events"]}
    assert st == {"S0": "skipped_gap", "S1": "unpriced"}
    assert day["tiers"]["25"]["n_entered"] == 0


def test_a_missing_d2_bar_leaves_the_trade_unpriced_not_priced_off_a_later_open():
    df, dates = _bhav()
    d, d1, d2 = dates[255], dates[256], dates[257]
    _set(df, "S0", d, close=105.0, high=105.0)
    _set(df, "S0", d1, prev_close=105.0, open=105.0, close=106.0)
    df = df[~((df.symbol == "S0") & (df.date == d2))]
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    day = cah.grade_session(f, d, nifty_oo=0.0, p=P)
    assert [e["status"] for e in day["events"]] == ["unpriced_exit"]


def test_daily_figure_is_net_of_cost_minus_the_same_session_liquid_universe():
    df, dates = _bhav()
    d, d1, d2 = dates[255], dates[256], dates[257]
    _set(df, "S0", d, close=105.0, high=105.0)
    _set(df, "S0", d1, prev_close=105.0, open=105.0, high=107.0, close=107.1)
    _set(df, "S0", d2, prev_close=107.1, open=107.1)
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    day = cah.grade_session(f, d, nifty_oo=0.001, p=P)
    oo = 107.1 / 105.0 - 1
    bench = (oo + 0.0 * 3) / 4                       # S1..S3 return 0 open to open
    t = day["tiers"]["25"]
    assert t["n_entered"] == 1
    assert t["net_excess"] == pytest.approx((oo - P["cost_round_trip_pct"] / 100 - bench) * 100)
    assert t["net_vs_nifty"] == pytest.approx((oo - P["cost_round_trip_pct"] / 100 - 0.001) * 100)


def test_sessions_with_too_few_rows_are_not_sessions():
    df, dates = _bhav()
    thin = pd.DataFrame([dict(symbol="S0", date=dates[-1] + pd.Timedelta(days=1), prev_close=100.0, open=100.0,
                              high=100.0, low=100.0, close=100.0, turnover_lacs=3000.0)])
    s = cah.sessions_of(pd.concat([df, thin]), min_rows=4)
    assert len(s) == len(dates)


def test_summary_is_low_data_before_futility_and_retires_a_non_positive_mean_at_it():
    days = [{"session": f"2027-01-{i % 28 + 1:02d}", "tiers": {"25": {"n_entered": 1, "net_excess": -0.1,
                                                                     "net_vs_nifty": -0.1, "gross_excess": 0.2},
                                                              "5": {"n_entered": 0}}} for i in range(10)]
    s = cah.summarise(days, P)
    assert s["primary"]["status"] == "LOW-DATA"
    many = days * (P["futility_event_days"] // 10 + 1)
    assert cah.summarise(many, P)["primary"]["status"].startswith("RETIRED")


def test_graded_sessions_are_append_only(monkeypatch):
    stored = [{"session": "2026-12-17", "tiers": {"25": {"n_entered": 1, "net_excess": 9.99}}}]
    ready = cah.sessions_to_grade(pd.DatetimeIndex(pd.bdate_range("2026-12-15", periods=6)), "2026-12-17",
                                  {d["session"] for d in stored})
    assert pd.Timestamp("2026-12-17") not in ready
    # sessions 12-15,16,17,18,21,22: 12-18 has its D+2 (12-22); 12-21 still waits for its D+2 open
    assert ready == [pd.Timestamp("2026-12-18")]


def test_a_session_waits_while_its_d1_or_d2_bhavcopy_is_missing_then_grades_after_the_refill_window():
    sess = pd.DatetimeIndex(pd.bdate_range("2026-12-17", periods=6))
    hole = sess[2]                                   # D of itself, D+1 of sess[1], D+2 of sess[0]
    complete = set(sess) - {hole}
    ready = cah.sessions_to_grade(sess, "2026-12-17", set(), complete=complete, max_wait=12)
    assert sess[0] not in ready and sess[1] not in ready
    assert ready == [sess[3]]                        # its D+1 and D+2 are both loaded
    late = cah.sessions_to_grade(sess, "2026-12-17", set(), complete=complete, max_wait=5)
    assert sess[0] in late and sess[1] not in late   # sess[0] is 5 sessions old, sess[1] only 4


class _Con:
    def __init__(self, frozen):
        self.frozen = frozen

    def execute(self, sql, params=()):
        class R:
            def __init__(self, v):
                self.v = v

            def fetchone(self):
                return self.v
        if "SELECT value FROM app_settings" in sql and params and params[0] == cah.PROTOCOL_KEY:
            return R((json.dumps(self.frozen),))
        return R(None)

    def commit(self):
        pass


def test_eligible_list_comes_from_the_latest_bhavcopy_session_when_stock_ohlcv_runs_a_day_ahead():
    df, dates = _bhav()
    _set(df, "S0", dates[-1], close=105.0, high=105.0)
    sessions = pd.DatetimeIndex(list(dates) + [dates[-1] + pd.offsets.BDay(1)])   # stock_ohlcv only
    f = cah.build_frame(df, P, sessions)
    live = cah.live_lists(f, sessions, P, complete=set(dates))
    assert live["latest_session"] == dates[-1].date().isoformat()
    assert [c["symbol"] for c in live["candidates"]] == ["S0"]
    assert live["in_trade_formed"] == dates[-2].date().isoformat()
    assert live["calendar_latest"] == sessions[-1].date().isoformat()


def test_a_changed_rule_is_refused_as_protocol_drift():
    con = _Con({"hash": "0000000000000000", "protocol": {}})
    with pytest.raises(cah.ProtocolDrift):
        cah.run(con, persist=False)


def test_the_summary_of_a_graded_session_is_json_with_plain_year_keys():
    """2026-12-21: the first graded session made by_year keys tuples, and json.dumps failed the nightly step."""
    import json
    day = {"session": "2026-12-17", "tiers": {t: {"n_events": 1, "n_entered": 1, "gross_excess": 1.0, "net_excess": 0.7,
                                                  "net_vs_nifty": 0.5} for t in ("5", "25")}}
    s = json.loads(json.dumps(cah.summarise([day])))
    assert s["primary"]["by_year"] == {"2026": {"mean": 0.7, "n": 1}}


def test_a_split_on_the_exit_day_with_no_recorded_factor_is_unpriced_not_a_50_pct_loss():
    df, dates = _bhav()
    d, d1, d2 = dates[255], dates[256], dates[257]
    _set(df, "S0", d, close=105.0, high=105.0)
    _set(df, "S0", d1, prev_close=105.0, open=106.0, high=110.0, close=108.0)
    _set(df, "S0", d2, prev_close=108.0, open=54.5, high=56.0, low=54.0, close=55.0)   # NSE's file keeps the raw previous close
    f = cah.build_frame(df, P, pd.DatetimeIndex(dates))
    assert np.isnan(f[f.event].iloc[0].oo)


def test_load_bhav_puts_a_recorded_split_into_the_previous_close(pg_conn):
    pg_conn.execute("CREATE TEMP TABLE nse_universe_history (symbol text, date date, series text, prev_close real, open real, high real, low real, close real, turnover_lacs real)")
    pg_conn.execute("CREATE TEMP TABLE ohlcv_adjustment_factors (symbol text, ex_date date, factor real, source text)")
    for s, pc, o in (("SPLIT", 108.0, 54.5), ("WRONG", 108.0, 107.0), ("PLAIN", 108.0, 109.0)):
        pg_conn.execute("INSERT INTO nse_universe_history VALUES (?, '2026-12-24', 'EQ', ?, ?, 120, 50, ?, 900)", (s, pc, o, o))
    for s in ("SPLIT", "WRONG"):   # WRONG: a recorded factor on a day the price did not move
        pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES (?, '2026-12-24', 0.5, 'test')", (s,))
    got = cah.load_bhav(pg_conn, "2026-12-01").set_index("symbol").prev_close
    assert got["SPLIT"] == pytest.approx(54.0) and got["WRONG"] == pytest.approx(108.0) and got["PLAIN"] == pytest.approx(108.0)
