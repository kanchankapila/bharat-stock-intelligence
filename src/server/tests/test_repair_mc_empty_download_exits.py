"""AF-20270102-06: memberships closed by an empty MoneyControl download become one membership again."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
TABLES = (("screener_appearances", "appeared_date", "exited_date"), ("screener_history_log", "entry_date", "exit_date"))
STOCKS = [f"S{i:02d}" for i in range(12)]


def _add(c, sid, sym, came, left, source="moneycontrol"):
    for table, a, x in TABLES:
        c.execute(f"INSERT INTO {table} (screener_id, source, symbol, {a}, {x}) VALUES (?, ?, ?, ?, ?)", (sid, source, sym, came, left))


def _rows(c, table, came, left, sid, source="moneycontrol"):
    return {(r[0], str(r[1])[:10], r[2] and str(r[2])[:10]) for r in c.execute(
        f"SELECT symbol, {came}::date, {left}::date FROM {table} WHERE screener_id = ? AND source = ?", (sid, source)).fetchall()}


def _seed(c):
    for s in STOCKS:
        _add(c, "519", s, "2026-11-23", "2026-12-30")      # empty on both days
        _add(c, "600", s, "2026-11-23", "2026-12-30")      # empty on the 30th only
        _add(c, "700", s, "2026-11-23", "2026-12-30")      # one member stayed, so the exits are real
        _add(c, "519", s, "2026-11-23", "2026-12-30", source="trendlyne")
        _add(c, "519", s, "2026-12-31", "2027-01-01", source="trendlyne")
        _add(c, "519", s, "2026-12-31", "2027-01-01")
    for s in STOCKS[2:]:
        _add(c, "600", s, "2026-12-31", "2027-01-01" if s == "S02" else None)   # S00 and S01 had left, S02 left a day later
    _add(c, "600", "NEW", "2026-12-31", None)
    _add(c, "700", "STAY", "2026-11-23", None)
    _add(c, "700", "S00", "2026-12-31", None)
    c.execute("DELETE FROM screener_history_log WHERE screener_id = '600' AND symbol = 'S05' AND exit_date IS NOT NULL")
    for s in STOCKS[:3]:
        _add(c, "800", s, "2026-11-23", "2026-12-30")      # three members: may really have emptied
        _add(c, "800", s, "2026-12-31", None)
    c.commit()


def test_only_the_lists_served_empty_are_joined_again(pg_db_conn):
    import repair_mc_empty_download_exits as m
    c = pg_db_conn
    _seed(c)
    before = {(t[0], k): _rows(c, *t, *k) for t in TABLES for k in (("700",), ("800",), ("519", "trendlyne"))}
    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert counted == [1, 2, 22, 12, 2, 21, 12]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted

    for t in TABLES:
        assert _rows(c, *t, "519") == {(s, "2026-11-23", None) for s in STOCKS}
        assert _rows(c, *t, "600") == (
            {(s, "2026-11-23", "2026-12-31") for s in STOCKS[:2]} | {("S02", "2026-11-23", "2027-01-01")}
            | {(s, "2026-11-23", None) for s in STOCKS[3:] if s != "S05" or t[0] == "screener_appearances"}
            | {("NEW", "2026-12-31", None)})
        for k in (("700",), ("800",), ("519", "trendlyne")):
            assert _rows(c, *t, *k) == before[(t[0], k)]
    assert m.plan(c)[0] == []


def test_apply_is_refused_without_a_dump(pg_db_conn):
    import repair_mc_empty_download_exits as m
    assert m.main(["--apply"], conn=pg_db_conn) == 2
