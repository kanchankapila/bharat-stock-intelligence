"""AF-20270101-14 (price limits) and AF-20270101-13 (Diwali session), filled from NSE's own daily files."""
import json
import os
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
import fill_from_nse_files as m  # noqa: E402
import mc_pricefeed_fetcher as mpf  # noqa: E402

DAY = "2026-08-19"


def bar(prev=100.0, high=105.0, low=95.0, close=101.0):
    return ("EQ", prev, prev, high, low, close, 1000.0)


@pytest.mark.parametrize("prev,band,want", [(100.0, 20, (120.0, 80.0)), (17.94, 20, (21.52, 14.36)), (2068.2, 20, (2481.8, 1654.6)), (279.15, 5, (293.1, 265.2))])
def test_a_limit_is_the_band_around_the_previous_close_rounded_inwards(prev, band, want):
    assert m.limits(prev, band) == want


@pytest.mark.parametrize("why,band,ex,upper,lower,want", [
    ("right already", 20, False, 120.0, 80.0, ("keep", 120.0, 80.0)),
    ("missing", 20, False, None, None, ("fill", 120.0, 80.0)),
    ("another company's", 20, False, 850.0, 570.0, ("replace", 120.0, 80.0)),
    ("the stock traded above it", 20, False, 102.0, 98.0, ("replace", 120.0, 80.0)),
    ("only a narrower band", 20, False, 110.0, 90.0, ("keep", 110.0, 90.0)),
    ("ex-date: NSE's base price is not the previous close", 20, True, 115.0, 77.0, ("keep", 115.0, 77.0)),
    ("ex-date and missing", 20, True, None, None, ("keep", None, None)),
    ("ex-date but another company's", 20, True, 850.0, 570.0, ("empty", None, None)),
    ("no fixed band", None, False, 110.0, 90.0, ("keep", 110.0, 90.0)),
    ("the file's band cannot be right, the stock traded outside it", 2, False, 110.0, 90.0, ("keep", 110.0, 90.0)),
])
def test_only_a_limit_that_cannot_belong_to_the_stock_is_replaced(why, band, ex, upper, lower, want):
    assert m.decide(bar(), band, ex, upper, lower) == want, why


def write(files, day, rows, band="20"):
    for d in ("sec", "bhav", "ca"):
        (files / d).mkdir(exist_ok=True)
    (files / "sec" / f"{day}.csv").write_text("Symbol,Series,Security Name,Band,Remarks\n" + "".join(f"{r[0]},EQ,x,{band},-\n" for r in rows))
    head = "TckrSymb,SctySrs,PrvsClsgPric,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol\n"
    with zipfile.ZipFile(files / "bhav" / f"{day}.zip", "w") as z:
        z.writestr("x.csv", head + "".join(",".join(map(str, (r[0], "EQ", *r[1:]))) + "\n" for r in rows))
    (files / "ca" / "x.json").write_text(json.dumps([{"symbol": "EXD", "exDate": "19-Aug-2026"}, {"symbol": "ODD", "exDate": "-"}]))


def apply(plan, conn):
    ops, notes = plan(conn)
    for op in ops:
        assert conn.execute(op.count_sql, op.params).fetchall()[0][0] == conn.execute(op.apply_sql, op.params).rowcount
    conn.commit()
    return ops, notes


def test_limits_reach_the_price_table_and_the_signal_copy(pg_db_conn, tmp_path):
    write(tmp_path, DAY, [(s, 100, 100, 105, 95, 100, 10) for s in ("WRONG", "BLANK", "GOOD", "EXD")])
    for s, u, lo, cd in (("WRONG", 850, 570, 20.24), ("BLANK", None, None, None), ("GOOD", 120, 80, 20.0), ("EXD", 115, 77, 15.0)):
        pg_db_conn.execute("INSERT INTO mc_pricefeed_daily (symbol, date, upper_circuit, lower_circuit, circuit_dist_pct) VALUES (?, ?, ?, ?, ?)", (s, DAY, u, lo, cd))
        pg_db_conn.execute("INSERT INTO technical_signals (symbol, date, mc_circuit_dist_pct) VALUES (?, ?, ?)", (s, DAY, cd))
    pg_db_conn.commit()
    apply(m.plan_limits(tmp_path), pg_db_conn)
    got = {r[0]: tuple(r)[1:] for r in pg_db_conn.execute("SELECT p.symbol, upper_circuit, lower_circuit, circuit_dist_pct, mc_circuit_dist_pct "
                                                         "FROM mc_pricefeed_daily p JOIN technical_signals USING (symbol)").fetchall()}
    assert got == {"WRONG": (120, 80, 20, 20), "BLANK": (120, 80, 20, None), "GOOD": (120, 80, 20, 20), "EXD": (115, 77, 15, 15)}
    assert m.plan_limits(tmp_path)(pg_db_conn)[0] == []


def test_a_signal_copy_from_another_session_follows_the_price_table(pg_db_conn, tmp_path):
    """5,199 copies were still wrong after the first run: their price row was right, or had been blank."""
    write(tmp_path, DAY, [(s, 100, 100, 105, 95, 100, 10) for s in ("GOOD", "BLANK", "SAME")])
    for s, u, lo, cd, copy in (("GOOD", 120, 80, 20.0, 9.5), ("BLANK", None, None, None, 9.5), ("SAME", 120, 80, 20.0, 20.01)):
        pg_db_conn.execute("INSERT INTO mc_pricefeed_daily (symbol, date, upper_circuit, lower_circuit, circuit_dist_pct) VALUES (?, ?, ?, ?, ?)", (s, DAY, u, lo, cd))
        pg_db_conn.execute("INSERT INTO technical_signals (symbol, date, mc_circuit_dist_pct) VALUES (?, ?, ?)", (s, DAY, copy))
    pg_db_conn.commit()
    apply(m.plan_limits(tmp_path), pg_db_conn)
    got = {r[0]: round(r[1], 2) for r in pg_db_conn.execute("SELECT symbol, mc_circuit_dist_pct FROM technical_signals").fetchall()}
    assert got == {"GOOD": 20, "BLANK": 20, "SAME": 20.01}
    assert m.plan_limits(tmp_path)(pg_db_conn)[0] == []


def test_the_diwali_session_is_stored_on_the_basis_of_its_neighbours(pg_db_conn, tmp_path):
    names = [f"S{i}" for i in range(20)]
    for day, close in ((m.BEFORE, 100), (m.DIWALI, 110), (m.AFTER, 120)):
        write(tmp_path, day, [(s, 100, close, close, close, close, 50) for s in (*names, "SPLIT", "NEW")])
        for s in (*names, "SPLIT"):
            if day != m.DIWALI:
                ratio = 0.1 if s == "S0" or (s == "SPLIT" and day == m.AFTER) else 1
                pg_db_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect, adjustment_basis) "
                                   "VALUES (?, ?, 1, 1, 1, ?, 1, 0, 'split_only')", (s, day, close * ratio))
    pg_db_conn.commit()
    _, notes = apply(m.plan_diwali(tmp_path), pg_db_conn)
    got = {r[0]: tuple(r)[1:] for r in pg_db_conn.execute("SELECT symbol, close, volume, adjustment_basis FROM stock_ohlcv WHERE date = ?", (m.DIWALI,)).fetchall()}
    assert got["S0"] == (11, 500, "split_only") and got["S1"] == (110, 50, "split_only")
    assert set(got) == set(names) and "SPLIT" in notes[0]


def test_a_part_of_the_diwali_session_is_refused(pg_db_conn, tmp_path):
    for day in (m.BEFORE, m.DIWALI, m.AFTER):
        write(tmp_path, day, [(f"S{i}", 100, 100, 100, 100, 100, 50) for i in range(20 if day != m.DIWALI else 5)])
        for i in range(20):
            if day != m.DIWALI:
                pg_db_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) VALUES (?, ?, 1, 1, 1, 100, 1, 0)", (f"S{i}", day))
    pg_db_conn.commit()
    ops, notes = m.plan_diwali(tmp_path)(pg_db_conn)
    assert ops == [] and "REFUSED" in notes[-1]


@pytest.mark.parametrize("prev,upper,lower,kept", [("4.20", "5.85", "3.91", False), ("702.50", "843.00", "562.00", True), ("140.53", "167.43", "111.62", True)])
def test_the_daily_fetcher_drops_a_band_that_is_not_around_the_previous_close(prev, upper, lower, kept):
    f = mpf.extract_features({"pricecurrent": prev, "priceprevclose": prev, "upper_circuit_limit": upper, "lower_circuit_limit": lower})
    assert (f["upper_circuit"], f["lower_circuit"]) == ((float(upper), float(lower)) if kept else (None, None))
    assert (f["circuit_dist_pct"] is not None) == kept


def test_only_a_dividend_nobody_stored_is_added_on_todays_share_basis(pg_db_conn, tmp_path):
    con = pg_db_conn
    for s in ("ZZHELD", "ZZSPLIT", "ZZTWO", "ZZMUTE"):
        con.execute("INSERT INTO nse_stocks (symbol, name) VALUES (?, ?)", (s, s))
    con.execute("INSERT INTO corporate_actions (symbol, ex_date, action_type, amount) VALUES ('ZZHELD', '2025-08-11', 'DIVIDEND', 4)")
    con.execute("INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor) VALUES ('ZZSPLIT', '2025-09-23', 0.5)")
    (tmp_path / "ca").mkdir()
    (tmp_path / "ca" / "2025.json").write_text(json.dumps([
        {"symbol": s, "exDate": "13-Aug-2025", "subject": t} for s, t in (
            ("ZZHELD", "Dividend - Rs 4 Per Share"), ("ZZSPLIT", "Special Dividend - Rs 10 Per Share"), ("ZZMUTE", "Interim Dividend"),
            ("ZZTWO", "Dividend - Rs 3 Per Share/ Special Dividend - Rs 2.50 Per Share"), ("ZZOUTSIDE", "Dividend - Re 1 Per Share"))]), "utf8")
    ops, notes = m.plan_dividends(tmp_path)(con)
    for op in ops:
        con.execute(op.apply_sql, op.params)
    got = {(r[0], r[1], round(float(r[2]), 2)) for r in con.execute("SELECT symbol, action_type, amount FROM corporate_actions WHERE source = 'NSE_HIST'").fetchall()}
    assert got == {("ZZSPLIT", "DIVIDEND", 5.0), ("ZZTWO", "DIVIDEND", 5.5)}
    assert "ZZMUTE" in notes[0]
