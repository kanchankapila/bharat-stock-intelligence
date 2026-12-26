"""AF-20261227-16: blank returns are filled from closes; a stored return and a first row stay as they are."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def test_only_blanks_are_filled(pg_db_conn):
    import repair_macro_returns as m
    c = pg_db_conn
    for i in range(7):
        c.execute("INSERT INTO macro_asset_prices (date, symbol, close, ret_1d, ret_5d) VALUES (?, 'SP500', ?, ?, NULL)",
                  (f"2026-09-{i + 1:02d}", 100.0 + i, 0.5 if i == 3 else None))
    ops, _ = m.plan(c)
    assert [c.execute(o.count_sql).fetchone()[0] for o in ops] == [5, 2]
    for o in ops:
        c.execute(o.apply_sql)
    rows = c.execute("SELECT ret_1d, ret_5d FROM macro_asset_prices WHERE symbol='SP500' ORDER BY date").fetchall()
    assert rows[0][0] is None and rows[3][0] == 0.5 and abs(rows[1][0] - 0.01) < 1e-9
    assert [r[1] is None for r in rows] == [True] * 5 + [False] * 2 and abs(rows[5][1] - 0.05) < 1e-9
