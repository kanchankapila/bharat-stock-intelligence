"""AF-20261208-13 clean-up: a made-up 1.0 becomes the real same-day ratio or blank; real ratios stay."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
FRI, MON = "2026-12-18", "2026-12-21"
IN_TIME, LATE = "2026-12-18 14:30:00+00", "2026-12-21 05:30:00+00"   # Friday 20:00 IST, Monday 11:00 IST


def _rows(c):
    return {r[0]: (r[1], r[2]) for r in c.execute("SELECT symbol, pcr_oi, pcr_vol FROM technical_signals").fetchall()}


def test_only_made_up_ratios_change(pg_db_conn):
    import repair_default_pcr as m
    c = pg_db_conn
    for d in (FRI, MON):
        c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('A', ?, 1, 1, 1, 1, 1)", (d,))
    for sym, oi, vol in (("REAL", 1, 1), ("NONE", 1, 1), ("LATE", 1, 1), ("KEEP", 0.7, 0.9), ("ONE", 1, 0.8), ("VOL", 0.6, 1)):
        c.execute("INSERT INTO technical_signals (symbol, date, signal_score, pcr_oi, pcr_vol) VALUES (?, ?, 1, ?, ?)", (sym, FRI, oi, vol))
    for sym, expiry, pcr, at in (("REAL", "2026-12-29", 0.55, IN_TIME), ("REAL", "2027-01-26", 0.99, IN_TIME),
                                 ("LATE", "2026-12-29", 0.44, LATE), ("KEEP", "2026-12-29", 0.33, IN_TIME),
                                 ("ONE", "2026-12-29", 1.0, IN_TIME)):
        c.execute("INSERT INTO stock_options_oi (symbol, date, expiry, pcr, fetched_at) VALUES (?, ?, ?, ?, ?)", (sym, FRI, expiry, pcr, at))
    c.commit()
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]]
    assert counted == [1, 2, 1]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in m.plan(c)[0]] == counted
    assert _rows(c) == {"REAL": (0.55, None), "NONE": (None, None), "LATE": (None, None),
                        "KEEP": (0.7, 0.9), "ONE": (1.0, 0.8), "VOL": (0.6, None)}
    assert [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]] == [0, 0, 0]


def test_apply_is_refused_without_a_dump(pg_db_conn):
    import repair_default_pcr as m
    assert m.main(["--apply"], conn=pg_db_conn) == 2
