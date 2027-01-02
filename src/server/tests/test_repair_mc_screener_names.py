"""AF-20270102-30: MoneyControl lists stored under another provider's name get their own name back."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))


def test_only_the_wrong_moneycontrol_names_change(pg_db_conn):
    import repair_mc_screener_names as m
    c = pg_db_conn
    for sid, real in (("362", "Cash Kings"), ("169", "Improving ROE"), ("9", "MC Screener 9")):
        c.execute("INSERT INTO moneycontrol_screeners (scan_id, cat_id, screener_name, type, is_positive) VALUES (?, '1', ?, 'pro', 1)", (sid, real))
        for src in ("MoneyControl", "ETnow"):
            name = "improving ROE " if sid == "169" else "Oversold"
            c.execute("INSERT INTO screener_master (scan_id, source, name) VALUES (?, ?, ?)", (sid, src, name))
            c.execute("INSERT INTO screener_catalog (screener_id, source, screener_name, category, confidence, signal_bias) "
                      "VALUES (?, ?, ?, 'technical', 1, 'neutral')", (sid, src.lower(), name))
    c.commit()
    ops = m.plan(c)[0]
    assert [c.execute(o.count_sql).fetchone()[0] for o in ops] == [1, 1]
    assert [c.execute(o.apply_sql).rowcount for o in ops] == [1, 1]
    for table, col, key in (("screener_master", "name", "scan_id"), ("screener_catalog", "screener_name", "screener_id")):
        got = {(r[0].lower(), r[1]): r[2] for r in c.execute(f"SELECT source, {key}, {col} FROM {table}").fetchall()}
        assert got == {("moneycontrol", "362"): "Cash Kings", ("etnow", "362"): "Oversold",
                       ("moneycontrol", "169"): "improving ROE ", ("etnow", "169"): "improving ROE ",
                       ("moneycontrol", "9"): "Oversold", ("etnow", "9"): "Oversold"}, table
    assert [c.execute(o.count_sql).fetchone()[0] for o in ops] == [0, 0]
