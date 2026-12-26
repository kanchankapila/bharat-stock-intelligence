"""market_lab_agreement_shadow: each test pins a rule that would make the forward comparison dishonest if it broke."""
import datetime as dt
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import market_lab_agreement_shadow as M
from pg_test_support import pg_memory_conn

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MIGRATION = os.path.join(os.path.dirname(__file__), "..", "..", "..", "migrations",
                         "20261217100000_market-lab-agreement-shadow.sql")


@pytest.mark.parametrize("side,cls,want", [
    ("LONG", "Strong Buy", "agree"), ("LONG", "Buy", "agree"), ("LONG", "Sell", "disagree"),  # polarity-exempt: next line has it
    ("SHORT", "Strong Sell", "agree"), ("SHORT", "Buy", "disagree"), ("LONG", "Hold", "neutral"),
    ("SHORT", "Hold", "neutral"), ("LONG", None, "unmatched"), ("LONG", "Watch", "unmatched"),
])
def test_agreement_labels(side, cls, want):
    assert M.agreement(side, cls) == want


def test_call_is_the_latest_one_generated_before_the_signal():
    ts = dt.datetime(2026, 12, 17, 9, 6, tzinfo=IST)
    calls = [(dt.datetime(2026, 12, 16, 22, 38, tzinfo=IST), "Hold", 50.0),
             (dt.datetime(2026, 12, 17, 7, 57, tzinfo=IST), "Strong Buy", 90.0),
             (dt.datetime(2026, 12, 17, 9, 30, tzinfo=IST), "Sell", 10.0)]
    assert M.pick_call(calls, ts)[1] == "Strong Buy"  # the 09:30 call did not exist at 09:06
    assert M.pick_call(calls[2:], ts) is None


def _ledger(tmp_path, rows):
    p = tmp_path / "rec_ledger.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE rec_signals (uid TEXT PRIMARY KEY, rec_date TEXT, ts_iso TEXT, sym TEXT, horizon TEXT, "
              "side TEXT, entry REAL, stop REAL, target REAL, score REAL, status TEXT, exit_reason TEXT, "
              "r_mult REAL, ret_pct REAL)")
    c.executemany("INSERT INTO rec_signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    return str(p)


def _db():
    conn = pg_memory_conn()
    with open(MIGRATION, encoding="utf-8") as f:
        conn.execute(f.read())
    conn.execute("CREATE TABLE unified_recommendations_history (symbol TEXT, computed_at TEXT, "
                 "generated_at TIMESTAMPTZ, classification TEXT, unified_score DOUBLE PRECISION)")
    conn.execute("INSERT INTO unified_recommendations_history VALUES "
                 "('AAA','2026-12-18','2026-12-17 20:00:00+05:30','Strong Buy',92),"
                 "('AAA','2026-12-19','2026-12-18 20:00:00+05:30','Sell',20)")
    return conn


def test_run_freezes_our_call_and_refreshes_market_lab_outcome(tmp_path):
    conn = _db()
    row = ("2026-12-18|weekly|LONG|AAA", "2026-12-18", "2026-12-18T09:06:30+05:30", "AAA", "weekly", "LONG",
           100.0, 95.0, 110.0, 49.0, "OPEN", "", None, None)
    path = _ledger(tmp_path, [row, ("2026-12-18|weekly|LONG|ZZZ", "2026-12-18", "2026-12-18T09:06:30+05:30", "ZZZ",
                                    "weekly", "LONG", 1.0, 0.9, 1.2, 1.0, "OPEN", "", None, None)])
    M.run(conn, path, persist=True)
    got = {r[0]: r for r in conn.execute(
        "SELECT symbol, agreement, our_classification, in_verdict, ml_status FROM market_lab_agreement_shadow")}
    assert tuple(got["AAA"])[1:] == ("agree", "Strong Buy", True, "OPEN")
    assert got["ZZZ"][1] == "unmatched"

    closed = row[:10] + ("CLOSED", "stop", -1.1, -4.5)
    conn.execute("UPDATE unified_recommendations_history SET classification = 'Sell' WHERE symbol = 'AAA'")
    M.run(conn, _rewrite(tmp_path, closed), persist=True)
    r = conn.execute("SELECT agreement, our_classification, ml_status, ml_r_mult FROM market_lab_agreement_shadow "
                     "WHERE symbol='AAA'").fetchone()
    assert tuple(r) == ("agree", "Strong Buy", "CLOSED", -1.1)  # the 12-18 evening Sell call never leaks backwards


def _rewrite(tmp_path, row):
    c = sqlite3.connect(tmp_path / "rec_ledger.sqlite")
    c.execute("DELETE FROM rec_signals")
    c.execute("INSERT INTO rec_signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
    c.commit()
    c.close()
    return str(tmp_path / "rec_ledger.sqlite")


def test_rows_before_the_start_date_are_logged_but_outside_the_verdict(tmp_path):
    conn = _db()
    row = ("2026-12-17|weekly|LONG|AAA", "2026-12-17", "2026-12-17T21:00:00+05:30", "AAA", "weekly", "LONG",
           1.0, 0.9, 1.2, 1.0, "OPEN", "", None, None)
    M.run(conn, _ledger(tmp_path, [row]), persist=True)
    assert conn.execute("SELECT in_verdict FROM market_lab_agreement_shadow").fetchone()[0] is False


def test_missing_ledger_is_loud(tmp_path):
    assert M.main(["--ledger", str(tmp_path / "nope.sqlite")]) == 2
