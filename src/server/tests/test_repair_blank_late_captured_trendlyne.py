"""AF-20261223-42 clean-up: only a value captured during the next session is blanked."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
FRI, MON = "2026-12-18", "2026-12-21"
LATE, IN_TIME = "2026-12-21 05:30:00+00", "2026-12-18 13:00:00+00"   # Monday 11:00 IST, Friday 18:30 IST


@pytest.fixture
def con(pg_db_conn):
    c = pg_db_conn
    from trendlyne_adv_tech_fetcher import ensure_schema as adv
    from trendlyne_price_analysis_fetcher import ensure_schema as price
    from trendlyne_fundamentals_fetcher import ensure_schema as fund
    for f in (adv, price, fund):
        f(c)
    for d in (FRI, MON):
        c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('A', ?, 1, 1, 1, 1, 1)", (d,))
    for sym, at in (("LATE", LATE), ("INTIME", IN_TIME), ("OTHER", LATE)):
        c.execute("INSERT INTO trendlyne_adv_tech_daily (symbol, date, pivot_dist_pct, ret_1m, fetched_at) VALUES (?, ?, 1.2345, 7.5, ?)", (sym, FRI, at))
        c.execute("INSERT INTO technical_signals (symbol, date, signal_score, rsi, pivot_dist_pct_tl, ret_1m_tl) VALUES (?, ?, 1, 55, ?, 7.5)",
                  (sym, FRI, 9.9 if sym == "OTHER" else 1.2345))
    c.commit()
    return c


def _row(c, sym):
    return tuple(c.execute("SELECT rsi, pivot_dist_pct_tl, ret_1m_tl FROM technical_signals WHERE symbol = ?", (sym,)).fetchone())


def test_blanks_only_values_that_equal_the_late_capture(con):
    import blank_late_captured_trendlyne as m
    for o in m.plan(con)[0]:
        n = con.execute(o.count_sql, o.params).fetchone()[0]
        assert con.execute(o.apply_sql, o.params).rowcount == n
    assert _row(con, "LATE") == (55, None, None)
    assert _row(con, "INTIME") == pytest.approx((55, 1.2345, 7.5))
    other = _row(con, "OTHER")
    assert other[1] == pytest.approx(9.9) and other[2] is None   # written later by another run: kept
    assert all(con.execute(o.count_sql, o.params).fetchone()[0] == 0 for o in m.plan(con)[0])


def test_relative_returns_need_every_column_to_match(con):
    import blank_late_captured_trendlyne as m
    for sym, stored in (("P1", 3.0), ("P2", 4.0)):
        con.execute("INSERT INTO trendlyne_price_analysis (symbol, date, alpha_nifty_1m, dist_3m_high_pct, fetched_at) VALUES (?, ?, 3.0, -2.0, ?)", (sym, MON, LATE))
        con.execute("INSERT INTO technical_signals (symbol, date, signal_score, tl_vs_nifty_1m, tl_dist_3m_high_pct) VALUES (?, ?, 1, ?, -2.0)", (sym, FRI, stored))
    con.commit()
    con.execute(m.plan(con)[0][2].apply_sql)
    got = dict((r[0], r[1]) for r in con.execute("SELECT symbol, tl_dist_3m_high_pct FROM technical_signals WHERE symbol IN ('P1','P2')").fetchall())
    assert got == {"P1": None, "P2": -2.0}


def test_apply_is_refused_without_a_dump(con):
    import blank_late_captured_trendlyne as m
    assert m.main(["--apply"], conn=con) == 2
    assert _row(con, "LATE")[1] == pytest.approx(1.2345)
