"""AF-20261003-10: the live-screener resolver resolved ONE page of MAX_PER_RUN rows per run while
~260k appearances arrive a day, so capacity sat below inflow and the newest outcome was 3+ weeks
old. It now drains pages (committed one at a time) until the backlog is empty or a budget is
spent, with a keyset cursor so a row that can never resolve cannot hold the head of every page."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

import live_screener_resolver as lsr  # noqa: E402

DATES = [f"2026-09-{d:02d}" for d in range(1, 12)]
CLOSES = [100.0 + i for i in range(len(DATES))]


def _db(appearances):
    """appearances: list of (id, symbol, price, created_at)."""
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE live_screener_runs (id INTEGER PRIMARY KEY, created_at TEXT);
        CREATE TABLE live_screener_appearances (
            id INTEGER PRIMARY KEY, run_id INTEGER, symbol TEXT, filter_key TEXT, price REAL);
        CREATE TABLE live_screener_outcomes (
            appearance_id BIGINT PRIMARY KEY, symbol TEXT, filter_key TEXT, appeared_at TEXT,
            entry_price REAL, return_1d REAL, return_3d REAL, return_5d REAL, return_intraday REAL);
        CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT);
    """)
    for i, (app_id, symbol, price, created_at) in enumerate(appearances):
        conn.execute("INSERT INTO live_screener_runs (id, created_at) VALUES (?, ?)", (app_id, created_at))
        conn.execute("INSERT INTO live_screener_appearances (id, run_id, symbol, filter_key, price) "
                     "VALUES (?, ?, ?, 'F', ?)", (app_id, app_id, symbol, price))
    conn.commit()
    return conn


def _patch(monkeypatch, page):
    monkeypatch.setattr(lsr, "MAX_PER_RUN", page)
    monkeypatch.setattr(lsr, "try_advisory_lock", lambda name: True)
    monkeypatch.setattr(lsr, "release_advisory_lock", lambda name: None)
    monkeypatch.setattr(lsr, "prune_old_appearances", lambda conn: 0)
    monkeypatch.setattr(lsr, "_load_price_series",
                        lambda symbols, start: {"AAA": lsr._PriceSeries(DATES, CLOSES)})
    monkeypatch.setattr(lsr, "_load_intraday_close_series", lambda symbols, start, end: {})
    monkeypatch.setattr(lsr, "_load_raw_closes", lambda symbols, start, end: {})
    monkeypatch.setattr(lsr, "_session_cutoffs", lambda conn: lsr.cutoffs_from_dates(DATES))


def _outcome_ids(conn):
    return sorted(r[0] for r in conn.execute("SELECT appearance_id FROM live_screener_outcomes").fetchall())


def test_a_run_drains_every_page_not_just_the_first(monkeypatch):
    conn = _db([(i, "AAA", 100.0, "2026-09-01T04:00:00") for i in range(1, 6)])
    _patch(monkeypatch, page=2)

    lsr.resolve_outcomes(conn=conn)

    assert _outcome_ids(conn) == [1, 2, 3, 4, 5]


def test_one_page_budget_reproduces_the_old_starvation(monkeypatch):
    """Negative control: a zero budget stops after the first page, which is what every run did
    before the fix -- 2 of 5 here."""
    conn = _db([(i, "AAA", 100.0, "2026-09-01T04:00:00") for i in range(1, 6)])
    _patch(monkeypatch, page=2)

    lsr.resolve_outcomes(conn=conn, budget_s=-1)

    assert _outcome_ids(conn) == [1, 2]


def test_rows_that_can_never_resolve_do_not_hold_the_head_of_the_queue(monkeypatch):
    """Two oldest appearances have no price and no series -> every return is None -> no outcome
    row is ever written -> they stay pending. The cursor must skip past them."""
    rows = [(1, "ZZZ", None, "2026-09-01T04:00:00"), (2, "ZZZ", None, "2026-09-01T04:00:00")]
    rows += [(i, "AAA", 100.0, "2026-09-02T04:00:00") for i in range(3, 6)]
    conn = _db(rows)
    _patch(monkeypatch, page=2)

    lsr.resolve_outcomes(conn=conn)

    assert _outcome_ids(conn) == [3, 4, 5]


def test_rows_waiting_on_an_unclosed_horizon_do_not_hold_the_head_of_the_queue(monkeypatch):
    """AF-20261210-07: every row with return_5d NULL was re-selected on every run, so ~1M rows
    whose fifth session had not closed filled each 14-minute budget and new appearances got
    no outcome (2026-12-08: 5,740 of 262,786; 2026-12-09: none). A one-page run must reach the
    new appearance and the row whose fifth session has closed, and skip the ones still waiting."""
    conn = _db([(1, "AAA", 100.0, "2026-09-08T04:00:00"), (2, "AAA", 100.0, "2026-09-08T04:00:00"),
                (3, "AAA", 100.0, "2026-09-09T04:00:00"), (4, "AAA", 100.0, "2026-09-02T04:00:00")])
    for app_id, day in ((1, "2026-09-08"), (2, "2026-09-08"), (4, "2026-09-02")):
        conn.execute("INSERT INTO live_screener_outcomes (appearance_id, symbol, filter_key, appeared_at, "
                     "entry_price, return_1d, return_3d, return_5d, return_intraday) "
                     "VALUES (?, 'AAA', 'F', ?, 100.0, 1.0, 1.0, NULL, 0.0)", (app_id, day))
    conn.commit()
    _patch(monkeypatch, page=2)

    lsr.resolve_outcomes(conn=conn, budget_s=-1)

    assert 3 in _outcome_ids(conn)
    r5 = dict(conn.execute("SELECT appearance_id, return_5d FROM live_screener_outcomes").fetchall())
    assert r5[4] is not None
    assert r5[1] is None and r5[2] is None


def test_cutoffs_name_the_nth_latest_session():
    # A row dated D has its n-th later session once D < the n-th latest stored session.
    assert lsr.cutoffs_from_dates(DATES) == {1: "2026-09-11", 3: "2026-09-09", 5: "2026-09-07"}
    assert lsr.cutoffs_from_dates([]) == {1: "9999-12-31", 3: "9999-12-31", 5: "9999-12-31"}


def test_dry_run_writes_nothing(monkeypatch):
    conn = _db([(i, "AAA", 100.0, "2026-09-01T04:00:00") for i in range(1, 4)])
    _patch(monkeypatch, page=2)

    lsr.resolve_outcomes(dry_run=True, conn=conn)

    assert _outcome_ids(conn) == []


def _returns(conn, app_id):
    return conn.execute("SELECT return_1d, return_3d, return_5d, return_intraday FROM live_screener_outcomes "
                        "WHERE appearance_id = ?", (app_id,)).fetchone()


# AF-20261211-08. stock_ohlcv is back-adjusted after a split; intraday bars and the live entry price
# are raw. Below, the daily series (101 on 09-02) is half the raw price (entry 200).

def test_intraday_exit_is_read_on_the_entry_price_basis(monkeypatch):
    conn = _db([(1, "AAA", 200.0, "2026-09-02T04:00:00")])
    _patch(monkeypatch, page=10)
    monkeypatch.setattr(lsr, "_load_intraday_close_series", lambda symbols, start, end: {("AAA", "2026-09-02"): 202.0})

    lsr.resolve_outcomes(conn=conn)

    assert _returns(conn, 1)[3] == 1.0


def test_without_an_intraday_bar_the_raw_exchange_close_is_the_same_day_exit(monkeypatch):
    conn = _db([(1, "AAA", 200.0, "2026-09-02T04:00:00")])
    _patch(monkeypatch, page=10)
    monkeypatch.setattr(lsr, "_load_raw_closes", lambda symbols, start, end: {("AAA", "2026-09-02"): 204.0})

    lsr.resolve_outcomes(conn=conn)

    assert _returns(conn, 1)[3] == 2.0


def test_a_row_graded_before_its_split_was_adjusted_is_regraded_once_the_adjustment_lands(monkeypatch):
    import datetime
    today = datetime.date.today()
    days = [(today - datetime.timedelta(days=12 - i)).isoformat() for i in range(11)]
    conn = _db([(1, "AAA", 102.0, days[2] + "T04:00:00"), (2, "AAA", 108.0, days[8] + "T04:00:00")])
    stale = (-1.0, -2.0, -45.0, 0.5)
    for app_id, day in ((1, days[2]), (2, days[8])):
        conn.execute("INSERT INTO live_screener_outcomes (appearance_id, symbol, filter_key, appeared_at, entry_price, "
                     "return_1d, return_3d, return_5d, return_intraday) VALUES (?, 'AAA', 'F', ?, 100.0, ?, ?, ?, ?)",
                     (app_id, day, *stale))
    conn.execute("INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor, source) VALUES ('AAA', ?, 0.5, 't')",
                 (days[5],))
    conn.commit()
    _patch(monkeypatch, page=10)
    monkeypatch.setattr(lsr, "_load_price_series", lambda symbols, start: {"AAA": lsr._PriceSeries(days, CLOSES)})
    monkeypatch.setattr(lsr, "_session_cutoffs", lambda conn: lsr.cutoffs_from_dates(days))

    lsr.resolve_outcomes(conn=conn)

    r1, r3, r5, _ = _returns(conn, 1)
    assert (r1, r3, r5) == (lsr._ret(102.0, 103.0), lsr._ret(102.0, 105.0), lsr._ret(102.0, 107.0))
    assert tuple(_returns(conn, 2)) == stale  # after the ex-date: outside the window, left alone


def test_an_invalid_price_gives_no_return_not_a_nan():
    nan, inf = float("nan"), float("inf")
    assert [lsr._ret(*p) for p in ((nan, 100.0), (100.0, nan), (100.0, inf), (0.0, 100.0), (None, 1.0))] == [None] * 5
    assert lsr._ret(100.0, 101.0) == 1.0


def test_an_invalid_intraday_or_daily_close_does_not_hide_a_good_exit():
    nan = float("nan")
    prices = {"AAA": lsr._PriceSeries(DATES, [nan] * len(DATES))}
    day = DATES[0]
    graded = lsr._grade("AAA", 100.0, day, prices, {("AAA", day): nan}, {("AAA", day): 102.0})
    assert graded == (None, None, None, 2.0, None)


def test_a_stored_nan_return_is_graded_again(monkeypatch):
    """A blank last intraday bar was once stored as a NaN return; only NULL returns were picked up again."""
    conn = _db([(1, "AAA", 100.0, "2026-09-02T04:00:00")])
    conn.execute("INSERT INTO live_screener_outcomes (appearance_id, symbol, filter_key, appeared_at, entry_price, "
                 "return_1d, return_3d, return_5d, return_intraday) VALUES (1, 'AAA', 'F', '2026-09-02', 100.0, 1, 1, 1, 'NaN')")
    conn.commit()
    _patch(monkeypatch, page=10)
    monkeypatch.setattr(lsr, "_load_raw_closes", lambda symbols, start, end: {("AAA", "2026-09-02"): 104.0})

    lsr.resolve_outcomes(conn=conn)

    assert _returns(conn, 1)[3] == 4.0
