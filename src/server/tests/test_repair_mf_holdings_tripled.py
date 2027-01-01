"""AF-20261229-12: a tripled fund holding is blanked over its whole run, so the nightly fill cannot copy it forward again."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def _seed(c):
    for sym, date, held, chg in (
            ("LUPIN", "2026-10-29", 14.84, 1.0), ("LUPIN", "2026-10-30", 43.74, 28.9), ("LUPIN", "2026-12-29", 43.74, 28.9),
            ("LUPIN", "2026-12-30", 15.1, 0.3), ("LICI", "2026-12-29", 5.5, 4.66), ("ACE", "2026-12-29", 21.0, 14.0)):
        c.execute("INSERT INTO technical_signals (symbol, date, mf_holding_pct, mf_chg_vs_prev) VALUES (?,?,?,?)", (sym, date, held, chg))
    c.executemany("INSERT INTO stock_mf_holdings (symbol, date, mf_holding_pct) VALUES (?, '2026-09-09', ?)",
                  [("LUPIN", 14.84), ("LICI", 0.84), ("ACE", 7.0)])


def _left(c):
    return {(r[0], str(r[1])[:10]) for r in c.execute(
        "SELECT symbol, date FROM technical_signals WHERE mf_holding_pct IS NOT NULL OR mf_chg_vs_prev IS NOT NULL").fetchall()}


def test_only_the_tripled_run_of_the_approved_stocks_is_blanked(pg_db_conn):
    import repair_mf_holdings_tripled as m
    c = pg_db_conn
    _seed(c)
    (op,), _ = m.plan(c)
    assert c.execute(op.count_sql, op.params).fetchone()[0] == 2
    c.execute(op.apply_sql, op.params)
    # the older and the later correct readings stay, a real increase (LICI) stays, ACE waits for --rest
    assert _left(c) == {("LUPIN", "2026-10-29"), ("LUPIN", "2026-12-30"), ("LICI", "2026-12-29"), ("ACE", "2026-12-29")}
    assert c.execute(op.count_sql, op.params).fetchone()[0] == 0


def test_rest_covers_the_other_stocks(pg_db_conn):
    import repair_mf_holdings_tripled as m
    c = pg_db_conn
    _seed(c)
    (op,), _ = m.plan(c, rest=True)
    c.execute(op.apply_sql, op.params)
    assert _left(c) == {("LUPIN", "2026-10-29"), ("LUPIN", "2026-10-30"), ("LUPIN", "2026-12-29"), ("LUPIN", "2026-12-30"), ("LICI", "2026-12-29")}


def test_a_stock_without_a_vendor_row_keeps_its_later_correct_reading(pg_db_conn):
    import repair_mf_holdings_tripled as m
    c = pg_db_conn
    for date, held in (("2026-12-30", 28.89), ("2026-12-31", 9.63)):
        c.execute("INSERT INTO technical_signals (symbol, date, mf_holding_pct) VALUES ('GUJTHEM', ?, ?)", (date, held))
    (op,), _ = m.plan(c, rest=True)
    c.execute(op.apply_sql, op.params)
    assert _left(c) == {("GUJTHEM", "2026-12-31")}


def test_the_two_lists_do_not_overlap():
    import repair_mf_holdings_tripled as m
    assert not set(m.FIRST) & set(m.REST) and len(m.FIRST) + len(m.REST) == 87
