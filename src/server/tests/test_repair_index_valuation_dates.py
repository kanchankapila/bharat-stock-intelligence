"""AF-20261229-14: NSE's daily index file corrects index_valuation; a day without a session holds no ratio."""
import os
import sys
from datetime import date

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "repair"))
from pg_test_support import pg_memory_conn  # noqa: E402
from repair_index_valuation_dates import plan  # noqa: E402

D = [date(2026, 12, d) for d in (24, 25, 28, 29)]  # the 25th is a holiday, the 29th is not in the official file yet


def test_official_figures_replace_ours_and_the_holiday_is_blanked():
    conn = pg_memory_conn()
    conn.executescript("CREATE TABLE index_valuation (index_name TEXT, date DATE, pe REAL, pb REAL, div_yield REAL, fetched_at TEXT, eps REAL,"
                       " PRIMARY KEY (index_name, date)); CREATE TABLE stock_ohlcv (symbol TEXT, date DATE);"
                       " CREATE TABLE index_provider_map (index_name TEXT, provider TEXT, provider_id TEXT);"
                       " INSERT INTO index_provider_map VALUES ('NIFTY50','mc_pe','9'), ('NIFTY750','mc_pe','136'), ('SENSEX','mc_pe','4');")
    for d in (D[0], D[2], D[3]):
        conn.execute("INSERT INTO stock_ohlcv VALUES ('RELIANCE', ?)", (d,))
    for row in [("NIFTY50", D[0], 20.59, 3.1, 1.34), ("NIFTY50", D[1], 20.59, 3.0, 1.35), ("NIFTY50", D[2], 20.68, 3.11, None),
                ("NIFTY50", D[3], 20.68, 3.0, 1.34), ("SENSEX", D[1], 21.0, 3.0, 1.1), ("SENSEX", D[2], 21.5, 3.4, 1.1)]:
        conn.execute("INSERT INTO index_valuation VALUES (?, ?, ?, ?, ?, 'x', 1)", row)
    official = [("NIFTY50", D[0], 20.59, 3.1, 1.35), ("NIFTY50", D[2], 20.68, 3.11, 1.34), ("NIFTY750", D[2], 22.24, 3.4, 1.1),
                ("NIFTYNOTOURS", D[2], 1.0, 1.0, 1.0)]
    ops = plan(conn, official)[0]
    assert [conn.execute(op.count_sql).fetchall()[0][0] for op in ops] == [2, 1, 2]
    for op in ops:
        conn.execute(op.apply_sql)
    got = {(r[0], date.fromisoformat(str(r[1]))): tuple(None if x is None else round(x, 2) for x in list(r)[2:]) for r in
           conn.execute("SELECT index_name, date, pe, pb, div_yield FROM index_valuation").fetchall()}
    assert got == {("NIFTY50", D[0]): (20.59, 3.1, 1.35), ("NIFTY50", D[1]): (None,) * 3, ("NIFTY50", D[2]): (20.68, 3.11, 1.34),
                   ("NIFTY50", D[3]): (20.68, 3.0, 1.34), ("SENSEX", D[1]): (None,) * 3, ("SENSEX", D[2]): (21.5, 3.4, 1.1),
                   ("NIFTY750", D[2]): (22.24, 3.4, 1.1)}
