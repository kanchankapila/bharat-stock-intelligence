"""AF-20261227-15: only blank indicators are filled, and only from bars at or before the row's date."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def test_only_blanks_are_filled(pg_db_conn):
    import repair_feature_store_long_windows as m
    c = pg_db_conn
    days = pd.bdate_range("2024-03-01", "2025-08-29")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.01, len(days))))
    c.executemany("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) VALUES ('A',?,?,?,?,?,1000,0)",
                  [(d.date().isoformat(), x, x * 1.01, x * 0.99, x) for d, x in zip(days, close)])
    for d, kept in (("2025-03-31", None), ("2025-06-02", 7.0)):
        c.execute("INSERT INTO feature_store (symbol, date, timeframe, rsi_14) VALUES ('A', ?, 'D', ?)", (d, kept))
    ops, _ = m.plan(c)
    assert c.execute(ops[0].count_sql).fetchone()[0] == 1
    c.execute(ops[0].apply_sql)
    got = [tuple(r) for r in c.execute("SELECT sma200, rsi_14 FROM feature_store WHERE symbol='A' ORDER BY date").fetchall()]
    i = list(days).index(pd.Timestamp("2025-06-02"))
    assert got[0] == (None, None)
    assert abs(got[1][0] - close[i - 199:i + 1].mean()) < 1e-3 and got[1][1] == 7.0
