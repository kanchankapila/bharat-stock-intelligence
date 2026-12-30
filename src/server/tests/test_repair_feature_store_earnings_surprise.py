"""AF-20261229-17: a stored surprise is moved to the day the result had to be public; blank rows stay blank."""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def test_early_values_are_replaced(pg_db_conn, monkeypatch):
    import feature_engineering
    import repair_feature_store_earnings_surprise as m
    c = pg_db_conn

    def read(sql, params=()):
        cur = c.execute(sql, params)
        return pd.DataFrame([tuple(r) for r in cur.fetchall()], columns=[d[0] for d in cur.description])
    monkeypatch.setattr(feature_engineering, "read_df", read)
    for q, pct, score in (("2024-03-31", 4.0, 1), ("2025-03-31", -9.0, -1)):
        c.execute("INSERT INTO stock_earnings_beats (symbol, quarter_date, period_type, beat_type, beat_score, surprise_pct) "
                  "VALUES ('A', ?, 'annual', 'x', ?, ?)", (q, score, pct))
    # 90 days after the year end is 2025-06-29: until then the older result, stale after 400 days, is the newest public one
    for d, pct in (("2025-04-15", -9.0), ("2025-06-02", -9.0), ("2025-07-01", -9.0), ("2025-07-02", None)):
        c.execute("INSERT INTO feature_store (symbol, date, timeframe, last_eps_surprise_pct, last_beat_score) "
                  "VALUES ('A', ?, 'D', ?, ?)", (d, pct, None if pct is None else -1))
    ops, _ = m.plan(c)
    assert c.execute(ops[0].count_sql).fetchone()[0] == 2
    c.execute(ops[0].apply_sql)
    got = [tuple(r) for r in c.execute("SELECT last_eps_surprise_pct, last_beat_score FROM feature_store WHERE symbol='A' ORDER BY date").fetchall()]
    assert got == [(4.0, 1.0), (None, None), (-9.0, -1.0), (None, None)]
