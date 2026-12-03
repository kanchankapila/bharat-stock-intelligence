"""nse_bhavcopy_fetcher gap-fill (AF-20261203-02).

The scheduled run fetched only the newest published file, so a night the step failed or ran late left a permanent
hole: 2026-09-15 and 2026-09-30 were full sessions with no nse_universe_history rows for weeks."""
import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pg_test_support import pg_memory_conn  # noqa: E402

import nse_bhavcopy_fetcher as nbf  # noqa: E402


def _db():
    con = pg_memory_conn()
    con.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, is_suspect BIGINT DEFAULT 0)")
    con.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE)")
    return con


def _bars(con, days_ago, n, suspect=0):
    con.executemany("INSERT INTO stock_ohlcv (symbol, date, is_suspect) VALUES (?, current_date - make_interval(days => ?), ?)",
                    [(f"S{i}", days_ago, suspect) for i in range(n)])


def _hist(con, days_ago, n=3):
    con.executemany("INSERT INTO nse_universe_history (symbol, date) VALUES (?, current_date - make_interval(days => ?))",
                    [(f"S{i}", days_ago) for i in range(n)])


def _days_ago(con, d):
    today = con.execute("SELECT current_date").fetchone()[0]
    today = today if isinstance(today, datetime.date) else datetime.date.fromisoformat(str(today)[:10])
    return (today - d).days


def test_a_real_session_with_no_bhavcopy_rows_is_found_and_everything_else_is_not():
    con = _db()
    _bars(con, 3, 1200)                      # real session, no bhavcopy -> the hole
    _bars(con, 4, 1200); _hist(con, 4)       # real session, bhavcopy present
    _bars(con, 5, 1200, suspect=1)           # closed-day bars flagged 'closed session: universe'
    _bars(con, 6, 50)                        # thin special session
    _bars(con, 40, 1200)                     # older than the lookback
    con.commit()
    missing = nbf.missing_sessions(con, lookback_days=14, min_symbols=1000)
    assert [_days_ago(con, d) for d in missing] == [3]


def test_fill_gaps_runs_each_missing_session_and_one_failure_does_not_stop_the_rest():
    con = _db()
    for k in (2, 3, 4):
        _bars(con, k, 1200)
    con.commit()
    seen = []

    def fake_run_one(c, d):
        seen.append(_days_ago(con, d))
        if _days_ago(con, d) == 3:
            raise RuntimeError("archive down")
        return 3000

    out = nbf.fill_gaps(con, run_one_fn=fake_run_one, lookback_days=14, min_symbols=1000)
    assert seen == [4, 3, 2], "oldest first, every session attempted"
    assert out["filled"] == 2 and out["failed"] == 1 and out["found"] == 3


def test_nothing_missing_means_nothing_fetched():
    con = _db()
    _bars(con, 2, 1200); _hist(con, 2)
    con.commit()
    out = nbf.fill_gaps(con, run_one_fn=lambda c, d: (_ for _ in ()).throw(AssertionError("must not fetch")))
    assert out == {"found": 0, "filled": 0, "failed": 0}


def test_the_scheduled_path_runs_the_gap_fill():
    import inspect
    src = inspect.getsource(nbf.main)
    assert "fill_gaps(conn)" in src, "main()'s scheduled (no --date) path must call fill_gaps"
    assert src.index("fetch_latest_bhavcopy()") < src.index("fill_gaps(conn)"), "today's file first, gaps after"
