"""AF-20261230-23: the clean-up keeps a block deal on its own day and blanks the copies on later days."""
import importlib.util
import os
import sys

from pg_test_support import write_fake_dump

REPAIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "repair"))


def _load():
    sys.path.insert(0, REPAIR)
    spec = importlib.util.spec_from_file_location("repair_copied_block_deals", os.path.join(REPAIR, "repair_copied_block_deals.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_only_copies_are_blanked_and_a_dry_run_writes_nothing(pg_conn, tmp_path):
    c = pg_conn
    c.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, block_deal_net_qty BIGINT, block_deal_value_cr REAL)")
    c.execute("CREATE TABLE stock_block_deal_daily (symbol TEXT, date TEXT, net_qty BIGINT, total_value_cr REAL)")
    c.execute("INSERT INTO stock_block_deal_daily VALUES ('AAA', '2026-12-01', 500, 12.5)")
    for sym, day in (("AAA", "2026-12-01"), ("AAA", "2026-12-02"), ("BBB", "2026-12-01"), ("AAA", "2026-12-30")):
        c.execute("INSERT INTO technical_signals VALUES (?, ?, 500, 12.5)", (sym, day))
    c.commit()
    kept = lambda: [tuple(map(str, r)) for r in c.execute(
        "SELECT symbol, date FROM technical_signals WHERE block_deal_net_qty IS NOT NULL AND block_deal_value_cr IS NOT NULL "
        "ORDER BY date, symbol").fetchall()]
    mod = _load()
    assert mod.main([], conn=c) == 0 and len(kept()) == 4
    dump = write_fake_dump(tmp_path, "technical_signals")
    assert mod.main(["--apply", "--dump-path", dump], conn=c) == 0
    assert kept() == [("AAA", "2026-12-01"), ("AAA", "2026-12-30")]
