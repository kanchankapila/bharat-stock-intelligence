"""news_leads_shadow: two leads from the 2026-12-28 news study tested forward (AF-20261228-10,
docs/audits/2026-12-28-news-leads-shadow-preregistration.md). Each test pins a rule whose breakage would make the
forward result dishonest."""
import copy
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import news_leads_shadow as N

R, M = N.PROTOCOL["results_fall"], N.PROTOCOL["mf_futures"]
DAYS = pd.bdate_range("2027-01-04", periods=40)


def _bars(moves):
    """Flat Rs 100 stocks with Rs 10 cr a day. `moves`: symbol -> {session: price from that close on}."""
    close = pd.DataFrame(100.0, index=DAYS, columns=[f"S{i}" for i in range(30)] + list(moves))
    for s, m in moves.items():
        for k, price in m.items():
            close.loc[DAYS[k]:, s] = price
    open_ = close.shift(1).fillna(100.0)
    return {"open": open_, "close": close, "high": close.where(close > open_, open_) + 1, "low": close.where(close < open_, open_) - 1,
            "volume": pd.DataFrame(1e6, index=DAYS, columns=close.columns)}


def test_news_after_the_close_belongs_to_the_next_session():
    at = lambda s: N.event_index(pd.Timestamp(s), DAYS)  # noqa: E731
    assert at("2027-01-05 15:29") == 1
    assert at("2027-01-05 15:30") == 2
    assert at("2027-01-09 11:00") == 5   # Saturday
    assert at("2030-01-01 11:00") == len(DAYS)


def test_only_a_fall_of_3pct_on_results_counts_and_it_is_bought_the_next_open():
    day = N.grade_results({"FELL", "ROSE", "SMALL"}, 25, _bars({
        "FELL": {25: 95.0, 30: 90.0}, "ROSE": {25: 106.0}, "SMALL": {25: 98.0}, "NOFILING": {25: 90.0}}), R)
    assert day["filers"] == 3
    assert [e["symbol"] for e in day["events"]] == ["FELL"]
    # entry is the open after the event close (95), exit the close ten sessions after the event (90)
    assert day["events"][0]["excess_pct"] + day["market_pct"] == pytest.approx((90 / 95 - 1) * 100, abs=0.01)
    assert day["entry"] == DAYS[26].date().isoformat()


def test_a_stock_locked_at_entry_or_too_thin_is_left_out():
    bars = _bars({"LOCK": {25: 95.0}, "THIN": {25: 95.0}})
    for c in ("high", "low"):
        bars[c].loc[DAYS[26], "LOCK"] = bars["open"].loc[DAYS[26], "LOCK"]
    bars["volume"]["THIN"] = 1000.0
    day = N.grade_results({"LOCK", "THIN"}, 25, bars, R)
    assert (day["filers"], day["locked"], day["events"]) == (1, 1, [])


def _weeks(values):
    return [{"entry": d.date().isoformat(), "events": [{"excess_pct": v}]}
            for d, v in zip(pd.date_range("2027-01-04", periods=len(values), freq="7D"), values)]


def test_results_verdict_waits_for_its_sample_and_can_retire():
    good = [-1.5 + (i % 5 - 2) * 0.8 for i in range(80)]
    assert N.summarise_results(_weeks(good[:79]), R)["verdict"] == "LOW-DATA"
    assert N.summarise_results(_weeks(good), R)["verdict"] == "PASS"
    assert N.summarise_results(_weeks([-x for x in good[:30]]), R)["verdict"].startswith("RETIRED")
    assert N.summarise_results(_weeks([(-1) ** i * 2.0 for i in range(80)]), R)["verdict"] in ("NOT SHOWN", "RETIRED (futile)")


def test_futures_signal_uses_only_a_file_dated_before_the_entry():
    nifty = pd.DataFrame({"open": 100.0, "close": 102.0}, index=DAYS)
    signal = pd.Series([0.05, -0.05], index=[DAYS[9], DAYS[10]])
    w = N.grade_window(10, DAYS, nifty, signal, M)
    assert (w["file"], w["rising"], w["ret_pct"]) == (DAYS[9].date().isoformat(), True, pytest.approx(2.0))
    assert N.grade_window(11, DAYS, nifty, signal, M)["rising"] is False
    assert N.grade_window(25, DAYS, nifty, signal, M)["skipped"] == "no recent file"


def test_futures_verdict_waits_for_its_sample_and_can_retire():
    w = lambda n, up, rest: [{"entry": f"{i:04d}", "rising": i % 2 == 0,  # noqa: E731
                              "ret_pct": (up if i % 2 == 0 else rest) + (i % 5 - 2) * 0.5} for i in range(n)]
    assert N.summarise_windows(w(249, 0.5, -0.2), M)["verdict"] == "LOW-DATA"
    assert N.summarise_windows(w(250, 0.5, -0.2), M)["verdict"] == "PASS"
    assert N.summarise_windows(w(100, -0.5, 0.2), M)["verdict"].startswith("RETIRED")


def test_run_grades_once_and_refuses_a_changed_rule(pg_db_conn):
    con = pg_db_conn
    for table in ("stock_ohlcv", "nse_results_filings", "nse_participant_positions"):
        con.execute(f"DELETE FROM {table}")
    con.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (N.PROTOCOL_KEY, N.REPORT_KEY))
    bars = _bars({"FELL": {25: 95.0, 30: 90.0}})
    p = copy.deepcopy(N.PROTOCOL) | {"start_date": DAYS[25].date().isoformat(), "min_symbols": 5}
    rows = [(s, d.date().isoformat(), *(float(bars[c].at[d, s]) for c in ("open", "high", "low", "close", "volume")))
            for s in bars["close"].columns for d in DAYS]
    rows += [("NIFTY50", d.date().isoformat(), 100.0, 102.0, 99.0, 101.0, 0.0) for d in DAYS]
    con.executemany("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute("INSERT INTO nse_results_filings (symbol, nse_symbol_raw, period_end, period, consolidated, cumulative, "
                "broadcast_ts, seq_number) VALUES ('FELL', 'FELL', '2026-12-31', 'Quarterly', 'Consolidated', 'Non-cumulative', ?, '1')",
                (f"{DAYS[25].date()} 12:00:00+05:30",))
    for i, d in enumerate(DAYS):
        con.execute("INSERT INTO nse_participant_positions (trade_date, kind, client_type, fut_idx_long, fut_idx_short) "
                    "VALUES (?, 'oi', 'DII', ?, 100)", (d.date().isoformat(), 100.0 + 5 * i))
    con.commit()
    first = N.run(con, persist=True, protocol=p)
    assert [e["symbol"] for d in first["days"] for e in d["events"]] == ["FELL"]
    assert len(first["days"]) == 5 and len(first["windows"]) == 3
    con.execute("UPDATE stock_ohlcv SET close = 50 WHERE symbol = 'FELL' AND date = ?", (DAYS[35].date().isoformat(),))
    con.commit()
    assert N.run(con, persist=True, protocol=p)["days"] == first["days"]
    changed = copy.deepcopy(p)
    changed["results_fall"]["max_reaction"] = -0.05
    with pytest.raises(N.ProtocolDrift):
        N.run(con, persist=True, protocol=changed)
    assert json.loads(con.execute("SELECT value FROM app_settings WHERE key = ?", (N.REPORT_KEY,)).fetchone()[0])["days"]
