"""AF-20261231-12 clean-up: the option change is one contract over one session, or blank; the sector ratio uses every
stock whose option row was stored in time."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
THU, FRI, SAT, MON, TUE = "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22"
DEC, JAN = "2026-12-29", "2027-01-26"
EVENING = " 14:30:00+00"   # 20:00 IST


def _seed(c):
    for d in (THU, FRI, SAT, MON, TUE):   # the Saturday bar is not a session
        c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('A', ?, 1, 1, 1, 1, 1)", (d,))
    for sym, d, expiry, calls, puts, at in (
            ("SAME", FRI, DEC, 100, 100, FRI + EVENING), ("SAME", MON, DEC, 150, 100, MON + EVENING),
            ("ROLL", FRI, DEC, 900, 100, FRI + EVENING), ("ROLL", MON, JAN, 100, 100, MON + EVENING),
            ("GAP", THU, DEC, 100, 100, THU + EVENING), ("GAP", MON, DEC, 300, 100, MON + EVENING),
            ("LATE", FRI, DEC, 100, 100, MON + " 05:30:00+00"), ("LATE", MON, DEC, 100, 300, MON + EVENING),
            ("SAME", TUE, DEC, 100, 100, TUE + " 05:30:00+00"),   # 11:00 IST, during the session
            ("COPY", FRI, DEC, 100, 300, FRI + EVENING), ("COPY", MON, DEC, 100, 300, MON + EVENING)):   # the vendor served Friday again
        c.execute("INSERT INTO stock_options_oi (symbol, date, expiry, total_call_oi, total_put_oi, fetched_at) "
                  "VALUES (?, ?, ?, ?, ?, ?)", (sym, d, expiry, calls, puts, at))
    for sym in ("SAME", "ROLL", "GAP", "LATE", "COPY"):
        c.execute("INSERT INTO nse_stocks (symbol, name, sector) VALUES (?, ?, ?)", (sym, sym, "C" if sym == "COPY" else "S"))
        c.execute("INSERT INTO technical_signals (symbol, date, signal_score, oi_net_change_pct) VALUES (?, ?, 1, -80)", (sym, MON))
    c.execute("INSERT INTO technical_signals (symbol, date, signal_score, oi_net_change_pct) VALUES ('SAME', ?, 1, -80)", (TUE,))
    for d, pcr in ((MON, 9), (TUE, 9), (SAT, 7)):
        c.execute("INSERT INTO sector_fo_sentiment (sector, date, sector_pcr, total_call_oi, total_put_oi, symbol_count) "
                  "VALUES ('S', ?, ?, 1, 9, 1)", (d, pcr))
    c.execute("INSERT INTO sector_fo_sentiment (sector, date, sector_pcr, total_call_oi, total_put_oi, symbol_count) "
              "VALUES ('C', ?, 3, 100, 300, 1)", (MON,))
    c.commit()


def test_only_comparable_and_in_time_rows_count(pg_db_conn):
    import repair_option_change_and_sector_ratio as m
    from oi_delta_features import compute_oi_delta
    c = pg_db_conn
    _seed(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]]
    assert counted == [1, 5, 4, 2]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in m.plan(c)[0]] == counted

    change = {(r[0], str(r[1])[:10]): r[2] for r in c.execute("SELECT symbol, date, oi_net_change_pct FROM technical_signals").fetchall()}
    assert change == {("SAME", MON): 25, ("ROLL", MON): None, ("GAP", MON): None, ("LATE", MON): None, ("COPY", MON): None, ("SAME", TUE): None}
    live = compute_oi_delta(c, MON).set_index("symbol")["oi_net_change_pct"]
    assert live["SAME"] == 25 and "COPY" not in live

    sector = {str(r[0])[:10]: tuple(r)[1:] for r in c.execute(
        "SELECT date, total_call_oi, total_put_oi, symbol_count, sector_pcr FROM sector_fo_sentiment WHERE sector = 'S'").fetchall()}
    assert [str(r[0])[:10] for r in c.execute("SELECT date FROM sector_fo_sentiment WHERE sector = 'C'").fetchall()] == [FRI]
    assert {d: v[:3] for d, v in sector.items()} == {THU: (100, 100, 1), FRI: (1000, 200, 2), SAT: (1, 9, 1), MON: (650, 600, 4)}
    assert round(float(sector[MON][3]), 4) == 0.9231
    assert [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]] == [0, 0, 0, 0]


def test_apply_is_refused_without_a_dump(pg_db_conn):
    import repair_option_change_and_sector_ratio as m
    assert m.main(["--apply"], conn=pg_db_conn) == 2
