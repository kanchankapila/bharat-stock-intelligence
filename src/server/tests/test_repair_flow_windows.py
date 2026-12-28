"""AF-20261206-01 clean-up: one fund-flow value per date, and only where the flow table is one series."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))

SESSIONS = ["2026-09-21", "2026-09-22", "2026-09-23", "2026-09-24", "2026-09-25", "2026-09-28", "2026-09-29", "2026-09-30",
            "2026-10-01", "2026-10-05", "2026-10-06"]


@pytest.fixture
def c(pg_db_conn):
    con = pg_db_conn
    for i, d in enumerate(SESSIONS):
        zero = d == "2026-09-23"
        con.execute("INSERT INTO fii_dii_flow (date, fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net, source) "
                    "VALUES (?, ?, 0, ?, ?, 0, ?, 'NSE')", (d, *([0] * 4 if zero else [i + 1, i + 1, 10 * (i + 1), 10 * (i + 1)])))
    # 9 August is a Sunday holding 8 September's figure; 7 June has no twin, so it is not proven false and stays.
    for d, dii in (("2026-08-09", 55), ("2026-09-08", 55), ("2026-06-07", 66)):
        con.execute("INSERT INTO fii_dii_flow (date, fii_net, dii_net, source) VALUES (?, ?, ?, 'tradebrains')", (d, 7 if d == "2026-09-08" else None, dii))
    for sym, d, f3, f10, d3 in (("OLD", "2026-10-01", 1, 1, 1), ("GOOD", "2026-10-06", 27, 0, 270), ("OFF", "2026-10-06", 99, 0, 270),
                                ("BLANK", "2026-10-06", None, None, None)):
        con.execute("INSERT INTO technical_signals (symbol, date, signal_score, fii_3d_net, fii_10d_net, dii_3d_net) VALUES (?, ?, 1, ?, ?, ?)",
                    (sym, d, f3, f10, d3))
    con.commit()
    return con


def test_rows_get_the_strict_window_and_older_rows_stay(c):
    import repair_flow_windows as m
    ops, notes = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted == [1, 0, 0, 1, 3] and notes == []
    rows = {r[0]: (r[1], r[2], r[3]) for r in c.execute("SELECT symbol, fii_3d_net, fii_10d_net, dii_3d_net FROM technical_signals").fetchall()}
    # Ten sessions before 6 October: 1..10 without the third (the zero day, now 1,617.45).
    want = (pytest.approx(8 + 9 + 10), pytest.approx(52 + 1617.45), pytest.approx(270))
    assert rows == {"OLD": (1, 1, 1), "GOOD": want, "OFF": want, "BLANK": want}
    left = {str(r[0]) for r in c.execute("SELECT date FROM fii_dii_flow WHERE date < '2026-09-20'").fetchall()}
    assert left == {"2026-09-08", "2026-06-07"}
    assert sum(c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]) == 0


def test_a_real_trading_day_is_never_deleted(c):
    import repair_flow_windows as m
    c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('A', '2026-08-09', 1, 1, 1, 1, 1)")
    assert sum(c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0] if o.verb == "delete") == 0


def test_apply_is_refused_without_a_dump(c):
    import repair_flow_windows as m
    assert m.main(["--apply"], conn=c) == 2
