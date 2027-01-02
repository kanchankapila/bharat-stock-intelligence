"""gap_fill() must not mint bars for symbols the exchange stopped printing.

AF-20260914-05 / AF-20260917-04. `backfill_ohlcv.gap_fill()` takes its universe from
`SELECT DISTINCT symbol FROM stock_ohlcv` -- every symbol that has EVER had a bar,
including delisted ones -- then asks yfinance to fill the days it thinks are missing.
Yahoo keeps serving a frozen last snapshot for a dead name, so every run mints another
bar and the next run sees an even longer history to extend. Self-perpetuating.

3,199 such bars were purged on 2026-09-14 and a write-side guard was added -- but only to
`liveStockData.ts`. Measured 2026-09-17: 42 more bars across 17 symbols had already
accumulated, and EVERY ONE was dated AFTER that purge, so the leak was never closed. The
tell is in the values: the bad bars carry float32 artifacts (34.29999923706055) with
volume=0, while the same symbol's genuine bars are clean float64 with real volume.

The guard could not be shared because it lived in TypeScript and the leaking writer is
Python. `post_exit_symbols()` is the Python half; POST_EXIT_GRACE_DAYS must stay in step
with liveStockData.ts's constant of the same name and with the
`ohlcv-exit-carryforward` data-quality check's `+ 7`.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import datetime as _dt

from as_of import filter_stock_ohlcv_records, post_exit_symbols, POST_EXIT_GRACE_DAYS


EVENING = _dt.datetime.combine(_dt.date.today(), _dt.time(20, 0))  # today's bars below are finished ones


def _setup(conn):
    cur = conn
    cur.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE)")
    today = _dt.date.today()
    # ALIVE: printed by bhavcopy yesterday.
    cur.execute("INSERT INTO nse_universe_history (symbol, date) VALUES (?, ?)",
                ("ALIVE", today - _dt.timedelta(days=1)))
    # EDGE: exactly at the grace boundary -- must NOT be treated as dead.
    cur.execute("INSERT INTO nse_universe_history (symbol, date) VALUES (?, ?)",
                ("EDGE", today - _dt.timedelta(days=POST_EXIT_GRACE_DAYS)))
    # DEAD: absent well beyond the grace window.
    cur.execute("INSERT INTO nse_universe_history (symbol, date) VALUES (?, ?)",
                ("DEAD", today - _dt.timedelta(days=POST_EXIT_GRACE_DAYS + 30)))
    conn.commit()


def test_identifies_only_symbols_past_the_grace_window(pg_conn):
    _setup(pg_conn)
    dead = post_exit_symbols(pg_conn)
    assert "DEAD" in dead, "a symbol absent from bhavcopy for >grace is post-exit"
    assert "ALIVE" not in dead, "a currently-trading symbol must never be filtered out"
    assert "EDGE" not in dead, (
        "the boundary is exclusive -- filtering at exactly the grace day would drop names "
        "that are merely between bhavcopy publications"
    )


def test_grace_matches_the_typescript_guard_and_the_dq_check():
    """These three must move together or the guard and its backstop disagree."""
    ts = (pathlib.Path(__file__).resolve().parents[1] / "liveStockData.ts").read_text(
        encoding="utf-8", errors="replace")
    assert f"POST_EXIT_GRACE_DAYS = {POST_EXIT_GRACE_DAYS}" in ts, (
        "liveStockData.ts's POST_EXIT_GRACE_DAYS drifted from as_of.py's"
    )
    dq = (pathlib.Path(__file__).resolve().parents[1] / "dataQualityChecks.ts").read_text(
        encoding="utf-8", errors="replace")
    assert f"u.last_trade + {POST_EXIT_GRACE_DAYS}" in dq, (
        "ohlcv-exit-carryforward's grace drifted from as_of.py's"
    )


def test_missing_table_fails_open(pg_conn):
    """Fail OPEN, matching the TS guard: an unreachable exchange record must not block
    a legitimate backfill. The DQ check is the backstop."""
    assert post_exit_symbols(pg_conn) == set()


def test_write_guard_drops_post_exit_and_universe_wide_flat_rows(pg_conn):
    _setup(pg_conn)
    today = _dt.date.today().isoformat()
    rows = [
        ("DEAD", today, 10, 10, 10, 10, 0, "yfinance"),
        ("ALIVE", today, 10, 11, 9, 10, 100, "yfinance"),
    ]
    kept, stats = filter_stock_ohlcv_records(rows, pg_conn, now=EVENING)
    assert [r[0] for r in kept] == ["ALIVE"]
    assert stats["post_exit"] == 1


def test_write_guard_drops_universe_wide_flat_zero_session(pg_conn):
    _setup(pg_conn)
    day = _dt.date.today().isoformat()
    rows = [
        (f"S{i}", day, 10, 10, 10, 10, 0, "yfinance")
        for i in range(51)
    ]
    kept, stats = filter_stock_ohlcv_records(rows, pg_conn, now=EVENING)
    assert kept == []
    assert stats["closed_session"] == 51


def test_write_guard_uses_existing_universe_for_small_carry_forward_batch(pg_conn):
    _setup(pg_conn)
    pg_conn.execute("""
        CREATE TABLE stock_ohlcv (
            symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER
        )
    """)
    day = _dt.date.today().isoformat()
    pg_conn.executemany(
        "INSERT INTO stock_ohlcv VALUES (?, ?, 10, 10, 10, 10, 0)",
        [(f"S{i}", day) for i in range(51)],
    )
    pg_conn.commit()

    kept, stats = filter_stock_ohlcv_records(
        [("NEW", day, 10, 10, 10, 10, 0, "yfinance")], pg_conn, now=EVENING
    )
    assert kept == []
    assert stats["closed_session"] == 1


def test_write_guard_never_rewrites_a_partial_special_session(pg_conn, monkeypatch):
    """AF-20261129-02. The 2026-11-08 Muhurat capture held 147 names; its rows blank every
    rolling window over a date x symbol grid, so no backfill may bring them back."""
    monkeypatch.setattr("as_of.PARTIAL_SESSIONS", ("2026-11-08",))
    _setup(pg_conn)
    rows = [
        ("ALIVE", "2026-11-08", 10, 11, 9, 10, 100, "split_only"),
        ("ALIVE", _dt.date(2026, 11, 8), 10, 11, 9, 10, 100, "split_only"),
        ("ALIVE", "2026-11-09", 10, 11, 9, 10, 100, "split_only"),
    ]
    kept, stats = filter_stock_ohlcv_records(rows, pg_conn, now=EVENING)
    assert [str(r[1]) for r in kept] == ["2026-11-09"]
    assert stats["partial_session"] == 2


def test_a_bar_of_the_running_day_is_refused_until_the_close_is_final(pg_conn):
    """AF-20261228-08: Yahoo bars saved during the session stood as the daily close of ten indices on three days."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    rows = [("NIFTYIT", d, 100.0, 102.0, 99.0, 101.0, 5000) for d in ("2026-12-24", "2026-12-28")]
    at = lambda h, m: datetime(2026, 12, 28, h, m, tzinfo=ZoneInfo("Asia/Kolkata"))
    kept, stats = filter_stock_ohlcv_records(rows, pg_conn, now=at(15, 20))
    assert [r[1] for r in kept] == ["2026-12-24"] and stats["unfinished_day"] == 1
    kept, stats = filter_stock_ohlcv_records(rows, pg_conn, now=at(18, 0))
    assert len(kept) == 2 and stats["unfinished_day"] == 0


def test_gap_fill_never_replaces_a_bar_older_than_its_window(pg_conn, monkeypatch):
    """AF-20261229-01: asked for bars from 25 December, Yahoo answered with 24 December for two stocks that had not
    traded since. The window's lookup holds no older day, so NSE's official bar looked missing and was replaced."""
    import pandas as pd
    import backfill_ohlcv as b
    old, new = (_dt.date.today() - _dt.timedelta(days=n) for n in (4, 1))
    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, close REAL)")
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open REAL, high REAL, low REAL, close REAL, "
                    "volume BIGINT, adjustment_basis TEXT, PRIMARY KEY (symbol, date))")
    for sym in ("QUIET", "NIFTYX"):
        pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?, ?, 30, 32, 30, 31.5, 100, 'nse_bhavcopy_raw')", (sym, old))
    pg_conn.commit()
    bars = pd.DataFrame({"Open": [30.0, 31.0], "High": [32.0, 33.0], "Low": [30.0, 31.0], "Close": [31.75, 32.5],
                         "Volume": [100, 200]}, index=pd.DatetimeIndex([old, new], name="Date"))
    monkeypatch.setattr(b, "_get_index_tickers", lambda: {"NIFTYX": "^X"})
    monkeypatch.setattr(b, "_canonical_gap_fill_symbols", lambda *a: (["QUIET"], 0))
    monkeypatch.setattr(b, "filter_stock_ohlcv_records", lambda r, c: (r, {}))
    monkeypatch.setattr(b, "filter_holiday_records", lambda r, c: (r, []))
    monkeypatch.setattr(b.yf, "download", lambda *a, **k: bars.copy())
    monkeypatch.setattr(b.time, "sleep", lambda s: None)
    b.gap_fill(pg_conn, lookback_days=3)
    got = {(r[0], str(r[1])[:10]): (float(r[2]), r[3]) for r in pg_conn.execute(
        "SELECT symbol, date, close, adjustment_basis FROM stock_ohlcv").fetchall()}
    for sym in ("QUIET", "NIFTYX"):
        assert got[(sym, str(old))] == (31.5, "nse_bhavcopy_raw")
        assert got[(sym, str(new))] == (32.5, "split_only")
