"""AF-20261230-30: stored end-of-day screens move to their own session; nothing else in the table changes."""
import importlib.util
import json
import os
import sys

from pg_test_support import write_fake_dump

REPAIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "repair"))


def _load():
    sys.path.insert(0, REPAIR)
    spec = importlib.util.spec_from_file_location(
        "repair_eod_screen_session_dates", os.path.join(REPAIR, "repair_eod_screen_session_dates.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rows_move_to_their_session_and_a_second_run_finds_nothing(pg_conn, tmp_path, capsys):
    c = pg_conn
    c.execute("CREATE TABLE mover_snapshots (source TEXT, trade_date DATE, symbol TEXT, pct_change REAL, payload_json TEXT, "
              "PRIMARY KEY (source, trade_date, symbol))")
    rows = [  # source, stored day, symbol, value, session in the payload
        ("nteod_gain5", "2026-12-21", "AAA", 1, "2026-12-18"),       # over a weekend
        ("nteod_gain5", "2026-12-22", "AAA", 2, "2026-12-21"),       # a chain: each lands on the key before it
        ("nteod_gain5", "2026-12-23", "AAA", 3, "2026-12-22T00:00:00"),
        ("nteod_gain5", "2026-12-01", "BBB", 4, "2026-12-01"),       # right already, but captured again the next day
        ("nteod_gain5", "2026-12-02", "BBB", 5, "2026-12-01"),
        ("nteod_gain5", "2026-12-03", "CCC", 6, "2026-12-03"),       # right already
        ("nteod_gain5", "2026-08-24", "SBIN", 7, None),              # test data
        ("ntlive_gain5", "2026-12-22", "AAA", 8, "2026-12-21"),      # another list
        ("calc_gap_up", "2026-12-22", "AAA", 9, None),
    ]
    for s, d, sym, v, t0 in rows:
        c.execute("INSERT INTO mover_snapshots VALUES (?, ?, ?, ?, ?)", (s, d, sym, v, json.dumps({"t0_date": t0} if t0 else {})))
    c.commit()
    stored = lambda: {int(r[3]): (r[0], str(r[1]), r[2]) for r in c.execute(
        "SELECT source, trade_date, symbol, pct_change FROM mover_snapshots").fetchall()}
    before, mod = stored(), _load()

    assert mod.main([], conn=c) == 0 and stored() == before
    dry = capsys.readouterr().out
    assert "test data): would delete 1" in dry and "twice: would delete 1" in dry and "wrong day: would move 4" in dry

    assert mod.main(["--apply", "--dump-path", write_fake_dump(tmp_path, "mover_snapshots")], conn=c) == 0
    done = capsys.readouterr().out
    assert "wrong day: move (done) 4" in done and "in place: place (done) 4" in done
    assert stored() == {
        1: ("nteod_gain5", "2026-12-18", "AAA"), 2: ("nteod_gain5", "2026-12-21", "AAA"), 3: ("nteod_gain5", "2026-12-22", "AAA"),
        5: ("nteod_gain5", "2026-12-01", "BBB"), 6: before[6], 8: before[8], 9: before[9]}

    assert mod.main([], conn=c) == 0
    assert "would move 0" in capsys.readouterr().out
