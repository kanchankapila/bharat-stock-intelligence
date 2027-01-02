"""AF-20261231-14: stocks that left a list go, current members stay."""
import importlib.util
import sys
from pathlib import Path

from pg_test_support import write_fake_dump

ROOT = Path(__file__).resolve().parents[3]
REPAIR = ROOT / "scripts" / "repair"
STOCKS = {"moneycontrol_screener_stocks": "scan_id", "et_marketstats_screener_stocks": "screener_key",
          "trendlyne_screener_stocks": "screener_id", "etnow_screener_stocks": "screener_id"}


def _run(argv, conn):
    sys.path.insert(0, str(REPAIR))
    spec = importlib.util.spec_from_file_location("repair_left_screener_members", REPAIR / "repair_left_screener_members.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.run(mod.parser("t").parse_args(argv), conn, mod.plan)


def _build(c):
    c.execute("CREATE TABLE screener_appearances (screener_id TEXT, source TEXT, symbol TEXT, appeared_date TIMESTAMPTZ, exited_date TIMESTAMPTZ)")
    for table, key in STOCKS.items():
        source = table.replace("_screener_stocks", "")
        c.execute(f"CREATE TABLE {table} ({key} TEXT, symbol TEXT, last_seen TEXT)")
        # LEFT closed; STAYS open; BACK left and came back, open; SAMEDAY seen on the day its episode closed; UNKNOWN has no episode
        for sym, seen, episodes in (("LEFT", "2026-12-01", [("2026-11-01", "2026-12-02")]),
                                    ("STAYS", "2026-12-20", [("2026-11-01", None)]),
                                    ("BACK", "2026-12-01", [("2026-11-01", "2026-12-02"), ("2026-12-10", None)]),
                                    ("SAMEDAY", "2026-12-02", [("2026-11-01", "2026-12-02")]),
                                    ("UNKNOWN", "2026-12-01", [])):
            c.execute(f"INSERT INTO {table} VALUES ('l1', ?, ?)", (sym, seen))
            for a, b in episodes:
                c.execute("INSERT INTO screener_appearances VALUES ('l1', ?, ?, ?, ?)", (source, sym, a, b))
        # l2 came back empty: nobody is open, and the sync keeps its stored rows
        c.execute(f"INSERT INTO {table} VALUES ('l2', 'EMPTIED', '2026-12-01')")
        c.execute("INSERT INTO screener_appearances VALUES ('l2', ?, 'EMPTIED', '2026-11-01', '2026-12-02')", (source,))
    c.commit()


def _members(c, table):
    return {r[0] for r in c.execute(f"SELECT symbol FROM {table}").fetchall()}


def test_only_stocks_that_left_are_removed_and_a_dry_run_writes_nothing(pg_conn, tmp_path):
    c = pg_conn
    _build(c)
    assert _run([], c) == 0
    assert all("LEFT" in _members(c, t) for t in STOCKS)
    assert _run(["--apply", "--dump-path", write_fake_dump(tmp_path, *STOCKS)], c) == 0
    for table in STOCKS:
        assert _members(c, table) == {"STAYS", "BACK", "SAMEDAY", "UNKNOWN", "EMPTIED"}, table
