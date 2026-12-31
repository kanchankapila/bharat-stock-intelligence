"""call_attribution.py pure functions (AF-20261119): every cause, the path statistics, an end-to-end panel."""
import datetime

import numpy as np
import pandas as pd

import call_attribution as CA

COST = 0.005


def _c(**o):
    base = {"excess": -0.01, "gross_excess": -0.008, "excess_2h": -0.01, "sector_rel": 0.0, "idio": -0.01,
            "unfillable": False, "has_exdate": False, "stop_hit": False, "target_after_stop": False}
    return {**base, **o}


def test_each_cause_in_priority_order():
    assert CA.classify_cause(_c(excess=0.001), COST) == "HIT"
    assert CA.classify_cause(_c(unfillable=True, has_exdate=True), COST) == "UNFILLABLE"
    assert CA.classify_cause(_c(has_exdate=True, stop_hit=True), COST) == "EVENT"
    assert CA.classify_cause(_c(stop_hit=True, gross_excess=0.002), COST) == "STOP_TOO_TIGHT"
    assert CA.classify_cause(_c(stop_hit=True, target_after_stop=True), COST) == "STOP_TOO_TIGHT"
    assert CA.classify_cause(_c(gross_excess=0.002), COST) == "COST"
    assert CA.classify_cause(_c(excess_2h=0.01), COST) == "TOO_SLOW"
    assert CA.classify_cause(_c(idio=0.004, sector_rel=-0.02), COST) == "SECTOR_DRAG"
    assert CA.classify_cause(_c(), COST) == "WRONG_PICK"
    # A stop touch alone is not "too tight": the hold also lost, so the stop did its job.
    assert CA.classify_cause(_c(stop_hit=True), COST) == "WRONG_PICK"


def test_path_stats_orders_target_after_stop():
    bars = pd.DataFrame({"open": [100, 97, 99], "high": [101, 98, 112], "low": [99, 94, 97], "close": [100, 96, 110]})
    ps = CA.path_stats(bars, 100.0, stop=95.0, target=110.0)
    assert ps["stop_hit"] and ps["target_hit"] and ps["target_after_stop"]
    assert round(ps["mae"], 4) == -0.06 and round(ps["mfe"], 4) == 0.12
    ps = CA.path_stats(bars.iloc[:2], 100.0, stop=None, target=110.0)
    assert not ps["stop_hit"] and not ps["target_hit"]


def test_attribute_end_to_end_on_a_small_panel():
    sessions = pd.DatetimeIndex(pd.bdate_range("2026-11-02", periods=14))
    d = sessions[0]
    # 4 liquid names in one sector; GOOD beats everyone, BAD lags its sector, LOCK opened locked limit-up.
    panel = pd.DataFrame({
        "date": d, "symbol": ["GOOD", "BAD", "LOCK", "HOLDX"], "classification": ["Buy", "Buy", "Strong Buy", "Hold"],
        "unified_score": [80, 75, 90, 50], "sector": "IT", "regime": "SIDEWAYS", "adt": [2e8, 2e7, 6e8, 1e8],
        "stop_loss": [90.0, 90.0, 90.0, np.nan], "target_1": [115.0, 115.0, 115.0, np.nan],
        "fwd_5": [0.05, -0.04, -0.02, 0.01], "fwd_10": [0.06, -0.05, 0.0, 0.01],
    })
    def bars(o):
        idx = sessions[: len(o)]
        return pd.DataFrame({"open": o, "high": [x * 1.01 for x in o], "low": [x * 0.99 for x in o], "close": o}, index=idx)
    b = {"GOOD": bars([100.0] * 14), "BAD": bars([100.0] * 14)}
    lock = bars([100.0] * 14)
    lock.iloc[1] = [110.0, 110.0, 110.0, 110.0]                       # entry session: one price, above prior close
    b["LOCK"] = lock
    out = CA.attribute(panel, b, sessions, 5, COST, ex_dates={})
    cause = dict(zip(out["symbol"], out["cause"]))
    assert cause == {"GOOD": "HIT", "BAD": "WRONG_PICK", "LOCK": "UNFILLABLE"}   # the Hold is not a call
    assert set(out["adt_band"]) == {"10-50cr", "1-10cr", "50cr+"}
    s = CA.summarise(out, 5, COST)
    assert s["calls"] == 3 and s["hits"] == 1 and s["cause_counts"]["WRONG_PICK"] == 1
    assert s["overall"]["low_data"] is True


def test_exdate_inside_the_hold_is_an_event_but_the_signal_day_is_not():
    sessions = pd.DatetimeIndex(pd.bdate_range("2026-11-02", periods=14))
    panel = pd.DataFrame({"date": sessions[0], "symbol": ["EXD", "PEER1", "PEER2"], "classification": ["Buy", "Hold", "Hold"],
                          "unified_score": [80, 1, 1], "sector": "IT", "regime": "SIDEWAYS", "adt": 2e8,
                          "stop_loss": np.nan, "target_1": np.nan, "fwd_5": [-0.05, 0.02, 0.02], "fwd_10": [-0.05, 0.02, 0.02]})
    b = {"EXD": pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}, index=sessions)}
    inside = CA.attribute(panel, b, sessions, 5, COST, {"EXD": [datetime.date(2026, 11, 5)]})
    signal_day = CA.attribute(panel, b, sessions, 5, COST, {"EXD": [datetime.date(2026, 11, 2)]})
    assert inside["cause"].iat[0] == "EVENT" and signal_day["cause"].iat[0] != "EVENT"


def test_stop_study_reports_the_dip_most_winners_survived():
    att = pd.DataFrame({"cause": ["HIT"] * 10 + ["WRONG_PICK"], "date": pd.Timestamp("2026-11-02"),
                        "excess": [0.01] * 10 + [-0.02], "regime": "SIDEWAYS", "adt_band": "50cr+", "sector": "IT",
                        "mae": [-0.01 * k for k in range(1, 11)] + [-0.2], "stop_dist": -0.03, "fwd": 0.0, "base_hit": 0.5, "u": 0.0, "base_won": 0.5,
                        "excess_2h": np.nan, "idio": 0.0, "base_miss_lag": 0.8})
    st = CA.summarise(att, 5, COST)["stops"]
    # Winner dips are -1%..-10%: 80% of them dipped no deeper than ~-8.2% (the 20th percentile of MAE; the 80th,
    # -2.8%, would claim only 20% of winners went deeper). The loser's -20% is not counted.
    assert -8.5 < st["winner_mae_p80_pct"] < -8.0
    assert st["winners_whose_mae_crossed_stop"] == 0.8      # dips of -3%..-10% reached a -3% stop


def _split_panel(sessions):
    return pd.DataFrame({"date": sessions[0], "symbol": ["SPLIT", "PEER1", "PEER2"], "classification": ["Buy", "Hold", "Hold"],
                         "unified_score": [80, 1, 1], "sector": "IT", "regime": "SIDEWAYS", "adt": 2e8,
                         "stop_loss": [950.0, np.nan, np.nan], "target_1": [1100.0, np.nan, np.nan],
                         "fwd_5": [0.01, 0.01, 0.01], "fwd_10": 0.0})


def test_a_later_split_does_not_turn_the_published_stop_into_a_stop_hit():
    # Published at Rs 1000 with a 950 stop; a later 10:1 split rewrote every stored bar to Rs 100.
    sessions = pd.DatetimeIndex(pd.bdate_range("2026-11-02", periods=14))
    b = {"SPLIT": pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}, index=sessions)}
    out = CA.attribute(_split_panel(sessions), b, sessions, 5, COST, {}, {("SPLIT", sessions[0]): 1000.0})
    r = out.iloc[0]
    assert not r["stop_hit"] and not r["target_hit"]
    assert round(r["stop_dist"], 6) == -0.05
    assert r["cause"] == "COST"


def test_a_small_vendor_gap_leaves_the_published_stop_alone():
    assert CA.price_basis(97.0, 100.0) == 1.0
    assert CA.price_basis(100.0, None) == 1.0 and CA.price_basis(None, 100.0) == 1.0
    assert CA.price_basis(100.0, 1000.0) == 0.1


def test_a_rights_issue_moves_the_published_stop_too():
    """AF-20261227-24: SHIVAMAUTO's factor is 0.8367, under the 20% split threshold."""
    assert CA.price_basis(83.67, 100.0) == 83.67 / 100.0


def test_raw_closes_prefer_the_eq_series():
    from pg_test_support import pg_memory_conn
    con = pg_memory_conn()
    con.execute("CREATE TABLE nse_universe_history (date DATE, symbol TEXT, series TEXT, close DOUBLE PRECISION)")
    con.executemany("INSERT INTO nse_universe_history VALUES (?,?,?,?)",
                    [("2026-11-02", "A", "BL", 990.0), ("2026-11-02", "A", "EQ", 1000.0), ("2026-11-02", "B", "BE", 50.0)])
    con.commit()
    got = CA.load_raw_closes(con, {"A", "B"}, "2026-11-01")
    con.close()
    d = pd.Timestamp("2026-11-02")
    assert got == {("A", d): 1000.0, ("B", d): 50.0}


# ── three horizons, random-pick rate, intraday and what separates a wrong pick (AF-20261230-20) ──────────────────

def _flat_bars(sessions, price=100.0):
    return pd.DataFrame({"open": price, "high": price * 1.01, "low": price * 0.99, "close": price}, index=sessions)


def test_every_row_carries_the_random_pick_rate_of_its_own_session():
    sessions = pd.DatetimeIndex(pd.bdate_range("2026-11-02", periods=14))
    panel = pd.DataFrame({"date": sessions[0], "symbol": ["A", "B", "C", "D"], "classification": ["Buy", "Hold", "Hold", "Hold"],
                          "unified_score": 80.0, "sector": "IT", "regime": "SIDEWAYS", "adt": 2e8, "stop_loss": np.nan,
                          "target_1": np.nan, "fwd_5": [0.10, 0.021, 0.0, -0.05], "fwd_10": 0.0})
    out = CA.attribute(panel, {"A": _flat_bars(sessions)}, sessions, 5, COST, {})
    # Mean +1.775%. B's 2.1% beats it before the 0.50% cost and not after, so a random pick hits 1 in 4: only A.
    assert out["base_hit"].iat[0] == 0.25
    o = CA.summarise(out, 5, COST)["overall"]
    assert o["random_hit_rate"] == 0.25 and o["hit_rate_per_date"] == 1.0 and o["lift"] == 0.75
    assert round(o["mean_net_return_pct"], 6) == 9.5


def test_the_random_rate_is_averaged_per_date_not_pooled():
    att = pd.DataFrame({"date": pd.to_datetime(["2026-11-02"] * 9 + ["2026-11-03"]), "cause": ["HIT"] * 9 + ["WRONG_PICK"],
                        "excess": 0.0, "fwd": [0.02] * 9 + [-0.02], "u": [0.01] * 9 + [0.0], "base_hit": [0.6] * 9 + [0.2],
                        "base_won": [0.7] * 9 + [0.1]})
    o = CA._bucket_stats(att, 5, COST)
    assert o["hit_rate"] == 0.9                       # pooled, unchanged for existing readers
    assert o["hit_rate_per_date"] == 0.5 and round(o["random_hit_rate"], 9) == 0.4 and round(o["lift"], 9) == 0.1
    # Money and win rate the same way: the day with nine calls weighs no more than the day with one.
    assert round(o["mean_net_return_pct"], 9) == -0.5 and round(o["random_net_return_pct"], 9) == 0.0
    assert o["win_rate"] == 0.5 and round(o["random_win_rate"], 9) == 0.4


def test_the_random_win_rate_is_the_share_of_the_universe_that_made_money():
    p = pd.DataFrame({"date": 1, "sector": "IT", "fwd_5": [0.03, 0.006, 0.004, -0.02, np.nan]})
    CA._add_benchmarks(p, "fwd_5", "date", COST)
    assert p["base_won"].iat[0] == 0.5                # 3.0% and 0.6% clear the 0.50% cost; 0.4% does not


def test_each_buy_is_graded_over_its_own_plan():
    att = pd.DataFrame({"timeframe": ["SWING", "POSITIONAL", "LONG_TERM", "INTRADAY", None], "symbol": list("ABCDE")})
    assert {h: "".join(CA.on_plan(att, h)["symbol"]) for h in (5, 15, 21, 63)} == {5: "A", 15: "BC", 21: "ABC", 63: "ABC"}


def test_misses_whose_longer_window_is_open_are_counted_not_blamed():
    """At 63 sessions no 126-session window has closed, so TOO_SLOW cannot be told from WRONG_PICK."""
    att = pd.DataFrame({"date": pd.Timestamp("2026-11-02"), "cause": ["HIT", "WRONG_PICK", "WRONG_PICK", "TOO_SLOW"],
                        "excess": [0.1, -0.1, -0.1, -0.1], "excess_2h": [np.nan, np.nan, -0.1, 0.1], "fwd": 0.0, "base_hit": 0.5, "u": 0.0, "base_won": 0.5,
                        "idio": [0.1, -0.1, 0.1, -0.1], "base_miss_lag": 0.8, "regime": "BULL", "adt_band": "50cr+", "sector": "IT",
                        "mae": np.nan, "stop_dist": np.nan})
    s = CA.summarise(att, 21, COST)
    assert s["misses_longer_window_open"] == 1
    assert s["cause_share_settled"]["WRONG_PICK"] == 0.5 and s["cause_share_settled"]["TOO_SLOW"] == 0.5
    assert round(s["miss_lagged_sector_share"], 6) == round(2 / 3, 6)


def test_lagging_the_sector_is_shown_beside_how_often_any_miss_does():
    """Almost every stock that trails the universe also trails its sector, so the share means nothing on its own."""
    sessions = pd.DatetimeIndex(pd.bdate_range("2026-11-02", periods=14))
    panel = pd.DataFrame({"date": sessions[0], "symbol": list("ABCDEF"), "classification": ["Buy"] + ["Hold"] * 5,
                          "unified_score": 80.0, "sector": ["IT"] * 3 + ["Bank"] * 3, "regime": "SIDEWAYS", "adt": 2e8,
                          "stop_loss": np.nan, "target_1": np.nan, "fwd_5": [-0.06, -0.06, 0.0, 0.0, 0.06, 0.06], "fwd_10": 0.0})
    out = CA.attribute(panel, {"A": _flat_bars(sessions)}, sessions, 5, COST, {})
    # Misses: A, B (IT mean -4%), C (0 against -4%: beat its sector) and D (0 against Bank +4%) -> 3 of 4 lagged.
    assert out["base_miss_lag"].iat[0] == 0.75
    s = CA.summarise(out, 5, COST)
    assert s["miss_lagged_sector_share"] == 1.0 and s["random_miss_lagged_sector_share"] == 0.75


def _ist(hhmm):
    return pd.Timestamp(f"2026-11-03T{hhmm}:00+05:30").tz_convert("UTC").to_pydatetime()


def _day_bars(opens, last_close):
    times = ["09:15", "09:30", "09:45", "15:15"]
    return [(_ist(t), o, o * 1.001, o * 0.999, o if t != "15:15" else last_close) for t, o in zip(times, opens)]


def _intraday(**over):
    # The ranking came out at 09:32 IST, inside the 09:30 bar: the first price that could be paid is the 09:45 open.
    call = {"symbol": "A", "cycle_at": "2026-11-03T04:02:00", "entry_price": 100.0, "target_1": 104.0, "stop_loss": 98.0,
            "classification": "Buy", "intraday_regime": "NEUTRAL", "intraday_score": 70.0, "breakout_score": 60.0,
            "reversal_score": 55.0, "bullish_count": 3, **over}
    bars = {"A": _day_bars([90, 95, 100, 101], 103), "B": _day_bars([100, 100, 100, 100], 101),
            "C": _day_bars([100, 100, 100, 100], 99), "A2": _day_bars([100, 100, 100, 100], 103),
            "C2": _day_bars([100, 100, 100, 100], 99), "THIN": _day_bars([100, 100, 100, 100], 150)}
    universe = pd.DataFrame({"symbol": ["A", "B", "C", "A2", "C2", "THIN"], "adt": [2e8, 2e7, 2e7, 2e7, 2e7, 1e6],
                             "sector": ["IT"] * 5 + [None]})
    return CA.attribute_intraday("2026-11-03", [call], bars, universe, {"A": 90.0}, 1e7, COST)


def test_intraday_enters_the_first_bar_after_the_call_and_leaves_at_the_close():
    r = _intraday().iloc[0]
    assert r["horizon"] == 0 and str(r["call_session"]) == "2026-11-03"
    assert r["entry_open"] == 100.0 and round(r["fwd"], 6) == 0.03          # not 95 -> 103 (the bar already running)
    assert round(r["gross_excess"], 6) == 0.02                              # universe +3 +3 +1 -1 -1; THIN is under the floor
    assert r["cause"] == "HIT" and r["base_hit"] == 0.4
    assert np.isnan(r["excess_2h"]) and r["unified_score"] == 70.0


def test_intraday_stop_moves_to_the_fill_and_skips_the_entry_bar():
    # Signal at 80 with a 1% stop; the fill is 100, so the stop is 99. The entry bar's own low of 99.9 is no touch.
    r = _intraday(entry_price=80.0, stop_loss=79.2, target_1=90.0).iloc[0]
    assert round(r["stop_dist"], 6) == -0.01 and not r["stop_hit"] and not r["target_hit"]
    r = _intraday(entry_price=100.0, stop_loss=99.95, target_1=101.0).iloc[0]
    assert not r["stop_hit"] and r["target_hit"]


def test_intraday_liquidity_is_the_session_before_the_call():
    from pg_test_support import pg_memory_conn
    con = pg_memory_conn()
    con.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, close DOUBLE PRECISION, volume DOUBLE PRECISION, is_suspect INTEGER)")
    days = [d.date().isoformat() for d in pd.bdate_range("2026-10-01", periods=21)]
    con.executemany("INSERT INTO stock_ohlcv VALUES (?,?,?,?,0)",
                    [("A", d, 10.0, 1e6 if k < 20 else 1e9) for k, d in enumerate(days)])
    con.commit()
    adt = CA.load_adt_before(con, "2026-10-01", pd.DatetimeIndex(pd.to_datetime(days)))
    con.close()
    assert adt[("A", pd.Timestamp(days[20]))] == 1e7                        # the call day's own burst is not known yet


def _separable(days=30, per_day=40, gap=30.0, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for d in pd.bdate_range("2026-09-01", periods=days):
        for k in range(per_day):
            wrong = k % 2 == 0
            rows.append({"date": d, "cause": "WRONG_PICK" if wrong else "HIT", "unified_score": rng.normal(50 - gap * wrong, 10),
                         "adt": rng.lognormal(18, 1), "sector": "IT" if k % 4 == 0 else "Bank", "regime": "BULL"})
    return pd.DataFrame(rows)


def test_separators_find_a_planted_gap_and_not_a_shuffled_one():
    s = CA.separators(_separable(), 1)
    f = s["fields"]
    assert f["unified_score"]["gap_points"] < -25 and f["unified_score"]["p"] < 0.01
    assert abs(f["unified_score"]["shuffled_gap_points"]) < 4 and abs(f["adt"]["gap_points"]) < 4
    assert s["sectors"]["IT"]["wrong_share_vs_day_points"] > 30             # every IT name was a wrong pick
    assert s["tried"] == 4 and s["regimes"]["BULL"]["wrong_share"] == 0.5
    assert f["unified_score"]["low_data"] is False and CA.separators(_separable(), 5)["fields"]["adt"]["low_data"] is True


def test_a_day_on_which_every_buy_has_the_same_value_is_not_evidence_of_no_difference():
    """Since late October every Buy has two scoring engines, so those days say nothing about engine agreement."""
    att = _separable()
    days = att["date"].unique()
    att["engine_coverage_count"] = np.where(att["date"].isin(days[:10]), 3 + (att["cause"] == "HIT"), 2)
    f = CA.separators(att, 1)["fields"]["engine_coverage_count"]
    assert f["dates"] == 10 and f["gap_points"] < -40
    assert "engine_coverage_count" not in CA.separators(att.assign(engine_coverage_count=2), 1)["fields"]


def test_a_blank_sector_in_the_history_is_read_from_the_stock_list():
    """About 8% of history rows were written before the ranker filled the sector (AF-20261230-22). A stored one wins."""
    got = CA.fill_sector(pd.Series([None, "Unknown", "Bank", None]), pd.Series(["A", "B", "C", "Z"]), {"A": "IT", "B": "Energy", "C": "IT"})
    assert got.iloc[:3].tolist() == ["IT", "Energy", "Bank"] and pd.isna(got.iloc[3])


def test_traded_value_is_hidden_for_calls_the_frozen_liquid_hold_test_will_judge():
    """AF-20261225-02 gets one look at whether heavily traded Buys pay. A nightly split by traded value would be a running one."""
    att = _separable()
    att["adt_band"], att["date"] = ">=50cr", pd.bdate_range("2026-11-02", periods=30).repeat(40)
    att = att.assign(adt=att["unified_score"], excess=0.0, fwd=0.0, base_hit=0.5, excess_2h=0.0, idio=0.0, base_miss_lag=0.5,
                     mae=np.nan, stop_dist=np.nan, u=0.0, base_won=0.5, timeframe="SWING")
    old = att[att["date"] < "2026-12-01"]
    late = att.assign(date=att["date"] + pd.Timedelta(days=56))
    both = pd.concat([old, late])
    s = CA._summary(both, "2026-11-01", 5, 0.005)
    assert s["calls"] == len(both) and s["separators"]["fields"]["unified_score"]["dates"] == both["date"].nunique()
    assert s["separators"]["fields"]["adt"]["dates"] == old["date"].nunique()
    assert s["buckets"]["adt_band"][">=50cr"]["calls"] == len(old)
    assert CA._summary(both, "2026-11-01", 0, 0.005)["buckets"]["adt_band"][">=50cr"]["calls"] == len(both)
    assert both["adt"].notna().all()


def test_a_failing_horizon_does_not_take_the_others_down(monkeypatch):
    con = _SettingsCon()
    good = {"horizon": 5, "calls": 1}

    def one(ctx, h):
        if h == 63:
            raise ValueError("boom")
        return pd.DataFrame(), {**good, "horizon": h}

    monkeypatch.setattr(CA, "load_context", lambda *a: object())
    monkeypatch.setattr(CA, "attribute_horizon", one)
    monkeypatch.setattr(CA, "run_intraday", lambda *a: (pd.DataFrame(), {"horizon": 0, "calls": 2}))
    results, failed = CA.run_all(con, "2026-09-01", [5, 21, 63, 0], do_persist=True)
    assert failed == [63] and sorted(results) == [0, 5, 21]
    # The Friday digest reads the top level: it must stay the 5-session summary whatever else is stored.
    import json
    stored = json.loads(con.saved)
    assert stored["horizon"] == 5 and sorted(stored["horizons"]) == ["0", "21"]


class _SettingsCon:
    saved = None

    def execute(self, sql, params=()):
        if "app_settings" in sql:
            self.saved = params[1]
        return self

    def commit(self):
        pass

    def rollback(self):
        pass


def test_run_intraday_reads_the_resolvers_grades_and_reconciles_with_them():
    """DataFrame(rows, columns=...) picks by the SQL column name, so one missing alias turns a column into NaN."""
    from pg_test_support import pg_memory_conn
    con = pg_memory_conn()
    for ddl in ("stock_ohlcv (symbol TEXT, date DATE, close DOUBLE PRECISION, volume DOUBLE PRECISION, is_suspect INTEGER)",
                "intraday_recommendations (symbol TEXT, computed_at TEXT, classification TEXT)",
                "intraday_recommendation_outcomes (symbol TEXT, computed_at TEXT, direction TEXT, entry_price DOUBLE PRECISION, day_close DOUBLE PRECISION)",
                "intraday_recommendations_history (symbol TEXT, computed_at TEXT, cycle_at TEXT, classification TEXT, intraday_regime TEXT,"
                " intraday_score DOUBLE PRECISION, breakout_score DOUBLE PRECISION, reversal_score DOUBLE PRECISION, bullish_count INTEGER,"
                " entry_price DOUBLE PRECISION, target_1 DOUBLE PRECISION, stop_loss DOUBLE PRECISION)",
                "intraday_ohlcv (symbol TEXT, datetime TIMESTAMPTZ, interval TEXT, open DOUBLE PRECISION, high DOUBLE PRECISION, low DOUBLE PRECISION, close DOUBLE PRECISION)",
                "unified_recommendations_history (symbol TEXT, generated_at TIMESTAMPTZ, sector TEXT)",
                "nse_stocks (symbol TEXT, sector TEXT)",
                "nse_universe_history (date DATE, symbol TEXT, series TEXT, close DOUBLE PRECISION)"):
        con.execute("CREATE TABLE " + ddl)
    names = {"A": 103, "A2": 103, "B": 101, "C": 99, "C2": 99}
    days = [d.date().isoformat() for d in pd.bdate_range(end="2026-11-03", periods=25)]
    con.executemany("INSERT INTO stock_ohlcv VALUES (?,?,100,1000000,0)", [(s, d) for s in (*names, "NIFTY50") for d in days])
    con.executemany("INSERT INTO intraday_recommendations VALUES (?,'2026-11-03','Hold')", [(s,) for s in names])
    con.executemany("INSERT INTO unified_recommendations_history VALUES (?,'2026-11-02T12:00:00Z',?)", [(s, None if s == "A" else "IT") for s in names])
    con.executemany("INSERT INTO nse_stocks VALUES (?,?)", [("A", "IT"), ("B", "Bank"), ("C", "Unknown")])
    con.execute("INSERT INTO intraday_recommendations_history VALUES ('A','2026-11-03','2026-11-03T04:02:00','Buy','NEUTRAL',70,60,55,3,100,104,98)")
    con.execute("INSERT INTO intraday_recommendation_outcomes VALUES ('A','2026-11-03','LONG',100,103)")
    con.executemany("INSERT INTO intraday_ohlcv VALUES (?,?,'15m',?,?,?,?)",
                    [(s, b[0].isoformat(), *b[1:]) for s, last in names.items() for b in _day_bars([100] * 4, last)])
    con.commit()
    att, s = CA.run_intraday(con, "2026-10-20")
    con.close()
    assert len(att) == 1 and att["cause"].iat[0] == "HIT" and round(att["gross_excess"].iat[0], 6) == 0.02
    assert att["adt"].iat[0] == 1e8 and att["sector"].iat[0] == "IT"
    assert s["resolver_mismatch"] == 0 and s["calls_shown"] == 0 and s["overall"]["random_hit_rate"] == 0.4
