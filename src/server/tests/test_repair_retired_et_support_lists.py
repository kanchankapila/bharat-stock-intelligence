"""AF-20261231-15: three ET lists replaced on 2026-11-06 stop counting as current bullish lists."""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
OLD, NEW = "negative-breakout-first-support-e1d50602", "negative-breakout-first-support-659ef18b"


def _seed(c):
    # The schema snapshot the test database is built from has no triggers.
    for f in ("20261210200000_screener-bias-overrides.sql", "20261210210000_screener-overrides-horizon-master.sql"):
        with open(os.path.join(HERE, "..", "..", "..", "migrations", f), encoding="utf-8") as fh:
            c.cursor().execute(fh.read())
    for sid, bias in ((OLD, "bullish"), (NEW, "bearish")):
        c.execute("INSERT INTO screener_catalog (screener_id, source, screener_name, category, confidence, signal_bias) VALUES (?, 'et_marketstats', 'x', 'technical', 1, ?)", (sid, bias))
        c.execute("INSERT INTO screener_master (scan_id, source, name, inferred_sentiment) VALUES (?, 'et_marketstats', 'x', ?)", (sid, bias))
        c.execute("INSERT INTO et_marketstats_screeners (screener_key, label, endpoint) VALUES (?, 'x', 'e')", (sid,))
        c.execute("INSERT INTO et_marketstats_screener_stocks (screener_key, symbol) VALUES (?, 'A')", (sid,))
        for sym, seen, left in (("A", "2026-11-05", None), ("B", "2026-10-01", "2026-10-05")):
            c.execute("INSERT INTO screener_appearances (screener_id, source, symbol, appeared_date, exited_date) "
                      "VALUES (?, 'et_marketstats', ?, ?, ?)", (sid, sym, seen, left))
    c.commit()


def test_only_the_retired_lists_are_closed_and_locked(pg_db_conn):
    import repair_retired_et_support_lists as m
    c = pg_db_conn
    _seed(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]]
    assert counted == [1, 1, 1, 1, 1]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in m.plan(c)[0]] == counted

    exits = {(r[0], r[1]): r[2] and str(r[2])[:10] for r in c.execute(
        "SELECT screener_id, symbol, exited_date AT TIME ZONE 'UTC' FROM screener_appearances").fetchall()}
    assert exits == {(OLD, "A"): "2026-11-05", (OLD, "B"): "2026-10-05", (NEW, "A"): None, (NEW, "B"): "2026-10-05"}
    assert [r[0] for r in c.execute("SELECT screener_key FROM et_marketstats_screener_stocks").fetchall()] == [NEW]

    c.execute("UPDATE screener_catalog SET signal_bias = 'bullish' WHERE screener_id = ?", (OLD,))
    c.execute("UPDATE screener_master SET inferred_sentiment = 'bullish' WHERE scan_id = ?", (OLD,))
    assert dict(map(tuple, c.execute("SELECT screener_id, signal_bias FROM screener_catalog").fetchall())) == {OLD: "neutral", NEW: "bearish"}
    assert dict(map(tuple, c.execute("SELECT scan_id, inferred_sentiment FROM screener_master").fetchall())) == {OLD: "neutral", NEW: "bearish"}
    assert tuple(c.execute("SELECT previous_bias, previous_master_bias FROM screener_bias_overrides").fetchone()) == ("bullish", "bullish")
    assert [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]] == [0] * 5


def test_the_locked_lists_are_in_the_reviewed_corrections():
    import repair_retired_et_support_lists as m
    path = os.path.join(HERE, "..", "config", "screener_bias_corrections.csv")
    with open(path, newline="", encoding="utf-8") as fh:
        rows = {r["screener_id"]: r["corrected_bias"] for r in csv.DictReader(fh)}
    assert [rows.get(i) for i in m.RETIRED] == ["neutral"] * 3


def test_apply_is_refused_without_a_dump(pg_db_conn):
    import repair_retired_et_support_lists as m
    assert m.main(["--apply"], conn=pg_db_conn) == 2
