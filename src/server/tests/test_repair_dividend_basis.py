"""AF-20261221-10: the repair rescales only bars whose whole bar is off by one dividend-sized ratio."""
import os
import sys

HERE = os.path.dirname(__file__)
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "..", "scripts", "repair")]
from pg_test_support import pg_memory_conn  # noqa: E402
import repair_dividend_basis as rdb  # noqa: E402

D = "2026-06-04"


def _db():
    c = pg_memory_conn()
    c.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume BIGINT, "
              "is_suspect INTEGER DEFAULT 0, adjustment_basis TEXT, PRIMARY KEY (symbol, date))")
    c.execute("CREATE TABLE nse_universe_history (date DATE, symbol TEXT, series TEXT, open DOUBLE PRECISION, close DOUBLE PRECISION)")
    c.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT)")
    c.execute("CREATE TABLE corporate_actions (symbol TEXT, ex_date DATE, action_type TEXT, ratio DOUBLE PRECISION, amount DOUBLE PRECISION)")
    k = 0.9954
    bars = [("DIV", 100 * k, 110 * k, 90 * k, 105 * k, 0), ("RIGHT", 100, 110, 90, 105, 0), ("PARTIAL", 100, 104, 90, 103, 0),
            ("BONUS", 90.909, 100, 81.818, 95.4545, 0), ("SPLIT", 50, 55, 45, 52.5, 0), ("RIGHTS", 95, 104.5, 85.5, 99.75, 0),
            ("NODIV", 100 * k, 110 * k, 90 * k, 105 * k, 0), ("QUAR", 100 * k, 110 * k, 90 * k, 105 * k, 1)]
    for s, o, h, l, cl, q in bars:
        c.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,?,?)", (s, D, o, h, l, cl, 1000, q, None))
        if s != "NODIV":  # Rs 0.50 explains a 0.46% gap, not the 5% of an adjusted rights issue
            c.execute("INSERT INTO corporate_actions VALUES (?, '2026-06-05', 'DIVIDEND', NULL, 0.5)", (s,))
        c.execute("INSERT INTO nse_universe_history VALUES (?,?,?,?,?)", (D, s, "EQ", 100.0, 105.0))
    c.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('BONUS', '2026-08-01', 0.90909, 'x')")
    c.commit()
    return c


def test_only_the_dividend_scaled_bar_moves_and_a_second_run_finds_nothing(tmp_path):
    c = _db()
    out = tmp_path / "roll.csv"
    ops, notes = rdb.plan(c, str(out))
    assert notes[0].startswith("1 bars in 1 symbols")
    assert "DIV" in out.read_text() and len(out.read_text().splitlines()) == 2
    before = {r[0]: tuple(r) for r in c.execute("SELECT symbol, open, high, low, close, volume FROM stock_ohlcv").fetchall()}
    assert c.execute(ops[0].count_sql, ops[0].params).fetchall()[0][0] == 1
    c.execute(ops[0].apply_sql, ops[0].params)
    after = {r[0]: tuple(r) for r in c.execute("SELECT symbol, open, high, low, close, volume FROM stock_ohlcv").fetchall()}
    assert [round(float(x), 2) for x in after["DIV"][1:5]] == [100, 110, 90, 105] and after["DIV"][5] == 1000
    assert all(after[s] == before[s] for s in before if s != "DIV")
    assert rdb.plan(c)[0] == []


def test_apply_is_refused_without_a_rollback_file(capsys):
    assert rdb.main(["--apply", "--dump-path", "x"]) == 2
    assert "rollback" in capsys.readouterr().out
