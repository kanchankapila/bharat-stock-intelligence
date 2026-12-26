"""AF-20261227-10: grid rows get Wilder ADX from the bars known that day; scanner rows and uncomputable rows stay."""
import math
import os
import sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def test_only_grid_rows_with_enough_bars_change(pg_db_conn):
    import repair_grid_adx as m
    from backfill_technical_features import _adx
    c = pg_db_conn
    days = [(date(2026, 10, 1) + timedelta(days=i)).isoformat() for i in range(60)]
    bars = []
    for i, d in enumerate(days):
        x = 100 + 5 * math.sin(i / 4) + i * 0.1
        bars.append({"high": x + 1.5, "low": x - 1, "close": x})
        c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) VALUES ('A', ?, ?, ?, ?, ?, 1, 0)",
                  (d, x, x + 1.5, x - 1, x))
    # A spike flagged as suspect must not enter the window.
    c.execute("UPDATE stock_ohlcv SET high = 900, is_suspect = 1 WHERE symbol = 'A' AND date = ?", (days[30],))
    for sym, d, kind in (("A", days[45], "GRID"), ("A", days[50], "BACKFILL"), ("A", days[51], None),
                         ("A", days[10], "GRID"), ("NOBARS", days[45], "GRID")):
        c.execute("INSERT INTO technical_signals (symbol, date, signal_score, signal_type, adx) VALUES (?, ?, 1, ?, 77)", (sym, d, kind))
    c.commit()
    ops, notes = m.plan(c)
    assert c.execute(ops[0].count_sql).fetchone()[0] == 2 == c.execute(ops[0].apply_sql).rowcount
    clean = lambda n: _adx([b for k, b in enumerate(bars[:n + 1]) if k != 30])  # noqa: E731
    got = {(r[0], str(r[1])[:10]): r[2] for r in c.execute("SELECT symbol, date, adx FROM technical_signals").fetchall()}
    assert got == {("A", days[45]): clean(45), ("A", days[50]): clean(50), ("A", days[51]): 77, ("A", days[10]): 77, ("NOBARS", days[45]): 77}
    assert "2 keep their value" in notes[0]
    assert c.execute(m.plan(c)[0][0].count_sql).fetchone()[0] == 0
