"""AF-20261224-92: every 15-minute session is judged against the exchange row and replaced, kept or taken out.
Vendors are stubbed; the write tests use a throwaway schema (pg_db_conn), never production."""
import csv
import datetime as dt
import gzip
import sys

import pytest

import intraday_day_check as C

D, D2 = "2026-12-22", "2026-12-23"


def candles(day, scale=1.0, volume=100, swap=False):
    """25 bars rising from 100 to 125, newest first as Upstox sends them."""
    t0 = dt.datetime.fromisoformat(f"{day}T09:15:00+05:30").timestamp()
    out = []
    for i in range(25):
        o, c = (100 + i) * scale, (101 + i) * scale
        out.append((int(t0) + 900 * i, *((c, c, o, o) if swap else (o, c, o, c)), volume))
    return out[::-1]


ROW = {"open": 100.0, "high": 125.0, "low": 100.0, "close": 125.0, "volume": 2500.0}


def bars(day=D, **kw):
    return C.sessions_from(candles(day, **kw), "X", {day: ROW}, [])[day]


@pytest.mark.parametrize("kw, why", [
    ({}, None),
    ({"swap": True}, "first price is not the official open"),
    ({"volume": 32}, "volume differs"),
    ({"volume": 150}, "volume differs"),
    ({"scale": 0.5}, "outside the day's range"),
])
def test_only_the_exchange_session_passes(kw, why):
    assert C.problem(bars(**kw), ROW) == why


def test_a_block_trade_the_tape_leaves_out_does_not_make_the_day_wrong():
    # AF-20261228-03: WESTLIFE 2026-12-24, 7,083,235 shares of which one block trade was 6,875,261; the tape had 207,974.
    day = {**ROW, "volume": 2500.0 + 80_000}
    assert C.problem(bars(), day) == "volume differs"
    assert C.problem(bars(), {**day, "deals": 80_000.0}) is None
    assert C.problem(bars(volume=90), {**day, "deals": 80_000.0}) == "volume differs"      # the rest must match closely
    assert C.problem(bars(), {**ROW, "deals": 2000.0}) is None                             # a deal done on the open market


def test_exchanged_fields_are_seen_even_when_the_first_price_agrees():
    assert C.problem(bars(swap=True), {**ROW, "open": 101.0}) == "open and close exchanged"


def test_no_bars_and_empty_prices_do_not_pass():
    assert C.problem([], ROW) == "no bars"
    assert C.problem([{**b, "close": None} for b in bars()], ROW) == "empty price"


def test_a_session_with_an_unknown_bar_volume_is_refused():
    """AF-20270101-10: without its negative opening bar BEL still held 87% of the day's shares, enough to pass the total."""
    sent = [(c[0], *c[1:5], -300 if i == 24 else 100) for i, c in enumerate(candles(D))]     # the last is 09:15
    assert C.problem(C.sessions_from(sent, "X", {D: ROW}, [])[D], ROW) == "volume missing"
    assert C.problem([{**b, "volume": -1} if i == 3 else b for i, b in enumerate(bars())], ROW) == "volume missing"


def test_a_session_sent_twice_is_refused():
    """AF-20261229-03: MoneyControl sent each bar of SUNDRMBRAK 2026-12-28 twice with different volumes. The doubled total
    passed the volume test, the save hit the primary key, and every stock after S went unchecked that morning."""
    twice = candles(D, volume=50) + candles(D, volume=48)
    assert C.problem(C.sessions_from(twice, "X", {D: ROW}, [])[D], ROW) == "two bars for one time"
    assert _decide({}, lambda k, d: [], lambda k, d: twice)[0][1:3] == ("bad", None)


def test_a_split_adjusted_day_is_scaled_back_and_only_at_the_known_factor():
    half = candles(D, scale=0.5, volume=200)
    got = C.sessions_from(half, "X", {D: ROW}, [("2026-12-23", 0.5)])[D]
    assert C.problem(got, ROW) is None and got[0]["open"] == 100 and got[0]["volume"] == 100
    assert C.problem(C.sessions_from(half, "X", {D: ROW}, [("2026-12-23", 0.4)])[D], ROW)
    assert C.problem(C.sessions_from(half, "X", {D: ROW}, [(D, 0.5)])[D], ROW)      # ex-date is the day itself


def unreachable(key, days):
    raise C.VendorUnavailable("down")


def _decide(stored, upstox, mc=lambda k, d: []):
    return C.decide("X", "INE0", {D: ROW}, [], stored, [("UPSTOX", upstox), ("MC", mc)])


def test_upstox_first_then_moneycontrol_then_the_stored_bars():
    good, wrong = (lambda k, d: candles(D)), (lambda k, d: candles(D, volume=1))
    assert _decide({}, good)[0][1:3] == ("verified", "UPSTOX")
    assert _decide({}, wrong, good)[0][1:3] == ("verified", "MC")
    kept = _decide({D: bars()}, wrong)[0]
    assert kept[1:3] == ("verified", "live") and kept[4] is None
    assert _decide({D: bars()}, good)[0][4] is None                                 # identical: nothing to rewrite


def test_an_outage_leaves_the_day_unchecked_and_never_marks_it_bad():
    assert _decide({D: bars(volume=1)}, unreachable, unreachable) == []
    assert _decide({D: bars(volume=1)}, unreachable, lambda k, d: candles(D))[0][1:3] == ("verified", "MC")
    assert _decide({D: bars(volume=1)}, lambda k, d: [])[0][1] == "bad"


def test_todays_session_comes_from_the_same_day_address(monkeypatch):
    """Upstox's history address has nothing for the running date; without this the evening run had only MoneyControl."""
    today = dt.datetime.now(C.IST).date()
    asked = []

    class Resp:
        status_code, text = 200, ""
        def __init__(self, url): self.url = url
        def json(self): return {"data": {"candles": [["2026-12-24T09:15:00+05:30", 1, 2, 1, 2, 5, 0]]}}

    monkeypatch.setattr(C, "_get", lambda url: asked.append(url) or Resp(url))
    past = (today - dt.timedelta(days=3)).isoformat()
    C.fetch_upstox("INE0", [past, today.isoformat()])
    assert [("/intraday/" in u) for u in asked] == [False, True] and past in asked[0]
    asked.clear()
    C.fetch_upstox("INE0", [today.isoformat()])
    assert ["/intraday/" in u for u in asked] == [True]


def test_a_late_exchange_file_is_not_a_failed_run(db):
    result = C.run(db, "2026-12-24", "2026-12-24")
    assert result["stock_days"] == 0 and result["unchecked"] == 0


@pytest.fixture
def db(pg_db_conn, monkeypatch):
    conn = pg_db_conn
    conn.execute("INSERT INTO nse_stocks (symbol, name, isin, status) VALUES ('X', 'X', 'INE0', 'ACTIVE')")
    for d in (D, D2):
        conn.execute("INSERT INTO nse_universe_history (date, symbol, series, open, high, low, close, volume) "
                     "VALUES (?, 'X', 'EQ', 100, 125, 100, 125, 2500)", (d,))
        C.executemany_batched(conn, f"INSERT INTO intraday_ohlcv ({', '.join(C.COLS)}) VALUES ({', '.join('?' * 9)})",
                              [tuple(b[c] for c in C.COLS) for b in bars(d, volume=7)])
    conn.commit()
    monkeypatch.setattr(C, "fetch_mc", lambda k, d: [])
    return conn


def _volumes(conn):
    return {str(r[0]): r[1] for r in conn.execute(
        "SELECT (datetime AT TIME ZONE 'Asia/Kolkata')::date, sum(volume) FROM intraday_ohlcv GROUP BY 1").fetchall()}


def test_a_run_replaces_the_good_day_and_takes_the_bad_one_out(db, monkeypatch):
    monkeypatch.setattr(C, "fetch_upstox", lambda k, d: candles(D))
    result = C.run(db, D, D2)
    assert _volumes(db) == {D: 2500}
    rows = {str(r[0]): tuple(r)[1:] for r in db.execute(
        "SELECT trade_date, status, source, jsonb_array_length(rejected_bars) FROM intraday_day_check").fetchall()}
    assert rows == {D: ("verified", "UPSTOX", None), D2: ("bad", None, 25)}
    assert result["stock_days"] == 2 and result["unchecked"] == 0
    # A bad day is asked again; when the vendor has it, it comes back and its rejected bars stay on record.
    monkeypatch.setattr(C, "fetch_upstox", lambda k, d: candles(D2))
    assert C.run(db, D, D2)["stock_days"] == 1
    assert _volumes(db) == {D: 2500, D2: 2500}


def test_the_recorded_deals_of_the_day_reach_the_check(db, monkeypatch):
    db.execute("UPDATE nse_universe_history SET volume = 82500 WHERE date = ?", (D,))
    for side in ("BUY", "SELL"):
        db.execute("INSERT INTO nse_bulk_block_deals (deal_type, trade_date, symbol, client_name, buy_sell, quantity, price) "
                   "VALUES ('bulk', ?, 'X', 'A FUND', ?, 80000, 110)", (D, side))
    db.commit()
    monkeypatch.setattr(C, "fetch_upstox", lambda k, d: candles(D) + candles(D2))
    C.run(db, D, D2)
    assert _volumes(db) == {D: 2500, D2: 2500}


def test_a_history_dry_run_writes_nothing_and_the_write_leaves_the_old_rows(db, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(C, "fetch_upstox", lambda k, d: calls.append(d) or candles(D) + candles(D2))
    before = _volumes(db)
    C.run(db, D, D2, apply=False, directory=str(tmp_path), unchecked_only=False)
    assert _volumes(db) == before and db.execute("SELECT count(*) FROM intraday_day_check").fetchone()[0] == 0
    C.run(db, D, D2, apply=True, directory=str(tmp_path))
    assert _volumes(db) == {D: 2500, D2: 2500} and len(calls) == 1                  # the write used the dry run's answer
    with gzip.open(tmp_path / "before" / "X.csv.gz", "rt", newline="") as f:
        old = list(csv.DictReader(f))
    assert len(old) == 50 and {r["volume"] for r in old} == {"7"}


def test_the_evening_run_settles_the_same_day_exits(db, monkeypatch):
    """AF-20261228-09: replacing the bars alone left the exit price that 16:55 took from the old ones."""
    monkeypatch.setattr(C, "fetch_upstox", lambda k, d: candles(D) + candles(D2))
    monkeypatch.setattr(C, "connect", lambda: db)
    monkeypatch.setattr(sys, "argv", ["intraday_day_check.py"])
    db.execute("INSERT INTO unified_signals (symbol, signal_date, signal_generated_at, signal_source, signal_type, entry_price, "
               "status, horizon_sessions, closed_at, exit_price, exit_reason) VALUES "
               f"('X', '{D}T00:00:00+00:00', '{D}T14:40:00+05:30', 'screener', 'BUY', 100, 'EXPIRED', 0, '{D}', 118, 'TIME_EXIT')")
    db.commit()
    # Put close() back before the clean-up: a connection left open keeps its lock, and the next database test waits forever.
    with monkeypatch.context() as m:
        m.setattr(db, "close", lambda: None)
        assert C.main() == 0
    assert db.execute("SELECT exit_price FROM unified_signals").fetchone()[0] == 125
