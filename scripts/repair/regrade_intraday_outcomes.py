"""Grade every stored intraday pick again on the current 15-minute bars. Dry run unless --apply.

Stored rows are only updated, never added or removed: a pick that cannot be graded now keeps its grade.
    backend-python/venv/Scripts/python.exe scripts/repair/regrade_intraday_outcomes.py --rollback before.csv [--apply]
"""
import argparse
import csv
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "server"))
import intraday_outcome_resolver as IR  # noqa: E402

TABLE = "intraday_recommendation_outcomes"
KEYS = ["symbol", "computed_at", "direction"]
VALS = ["entry_price", "target_1", "stop_loss", "day_high", "day_low", "day_close", "exit_price", "exit_reason",
        "pnl_pct", "outcome"]


class Capture:
    """The live connection, except that the resolver's INSERTs are kept in memory instead of written."""

    def __init__(self, conn):
        self.conn, self.rows = conn, {}

    def execute(self, sql, params=()):
        if sql.lstrip().upper().startswith("INSERT"):
            self.rows[tuple(params[:3])] = tuple(params[3:])
            return None
        return self.conn.execute(sql, params)


def plan(conn):
    """-> ({key: stored values}, {key: new values that differ}, number of stored rows that cannot be graded now)"""
    before = {tuple(r)[:3]: tuple(r)[3:] for r in
              conn.execute(f"SELECT {', '.join(KEYS + VALS)} FROM {TABLE}").fetchall()}
    cap = Capture(conn)
    for day, direction in sorted({k[1:] for k in before}):
        IR._resolve_direction(cap, day, direction)
    return before, {k: v for k, v in cap.rows.items() if k in before and v != before[k]}, len(before.keys() - cap.rows.keys())


def summary(rows):
    pnl = [r[8] for r in rows]
    return f"wins {100 * sum(r[9] == 'WIN' for r in rows) / len(rows):.2f}%, average {sum(pnl) / len(pnl):+.3f}%"


def main(argv=None, conn=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rollback", required=True, help="CSV that receives the stored values of every row to change")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if conn is None:
        from db_compat import connect
        conn = connect()
    before, upd, ungradable = plan(conn)
    print(f"stored {len(before)}, differ {len(upd)}, cannot be graded now (kept) {ungradable}")
    for d in ("LONG", "SHORT"):
        ks = [k for k in before if k[2] == d]
        if ks:
            print(f"  {d}: {summary([before[k] for k in ks])} -> {summary([upd.get(k, before[k]) for k in ks])}")
    print("  outcome changes:", dict(Counter((before[k][9], v[9]) for k, v in upd.items() if before[k][9] != v[9])))
    print("  by month:", dict(sorted(Counter(k[1][:7] for k in upd).items())))
    with open(a.rollback, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(KEYS + VALS)
        w.writerows([*k, *before[k]] for k in upd)
    if a.apply:
        n = sum(conn.execute(f"UPDATE {TABLE} SET {', '.join(v + ' = ?' for v in VALS)}, resolved_at = CURRENT_TIMESTAMP "
                             "WHERE symbol = ? AND computed_at = ? AND direction = ?", (*v, *k)).rowcount
                for k, v in upd.items())
        if n != len(upd):
            conn.rollback()
            raise SystemExit(f"updated {n} of {len(upd)}, rolled back")
        conn.commit()
        print(f"updated {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
