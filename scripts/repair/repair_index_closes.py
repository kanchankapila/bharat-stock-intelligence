"""AF-20261228-07: put right the wrong index closes in marketsmojo_index_history, from Upstox's public daily history.

MarketsMojo's history has traded value or another scale in the price field on a few days, whole weeks shifted by a day
(October and November 2017), and one index frozen since January 2026. On 2026-12-28 Upstox was right in all 98 disagreements
that could be checked against NSE's own daily file and all 42 checked against Yahoo; the stored close was wrong every time.

An index is touched only when its Upstox series equals ours on at least 95% of 50 or more common days, so a wrong pairing
cannot pass. A stored close more than 0.1% away takes Upstox's; a day we lack inside our own range is added; what clean_points
rejects and Upstox does not cover is deleted. Safe to run again: it also shows any new disagreement.

    python scripts/repair/repair_index_closes.py                 # dry-run
    python scripts/repair/repair_index_closes.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from datetime import date

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

from marketsmojo_index_fetcher import INDEX_NAMES, UPSTOX_KEYS, clean_points, fetch_upstox_history  # noqa: E402

T = "marketsmojo_index_history"


def upstox_closes() -> dict[int, dict[str, float]]:
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    return {i: {str(r["date"]): r["price"] for r in fetch_upstox_history(i, s) or []} for i in UPSTOX_KEYS}


def same_series(ours: dict[str, float], theirs: dict[str, float]) -> bool:
    """Equal on at least 95% of 50 or more common days."""
    common = [d for d in ours if d in theirs]
    return len(common) >= 50 and sum(abs(theirs[d] / ours[d] - 1) < 2e-4 for d in common) >= 0.95 * len(common)


def plan(conn, theirs=None):
    stored = defaultdict(dict)
    for i, d, p in conn.execute(f"SELECT index_id, CAST(date AS TEXT), price FROM {T} WHERE index_id < 400").fetchall():
        stored[i][d[:10]] = float(p)
    if theirs is None:
        theirs = upstox_closes()
    ops, notes = [], []
    for i, ours in sorted(stored.items()):
        ref = theirs.get(i, {})
        if not same_series(ours, ref):
            notes.append(f"no equal series, only impossible prices go: {INDEX_NAMES.get(i, i)}")
            ref = {}
        good = {str(r["date"]) for r in clean_points(i, [{"date": date.fromisoformat(d), "price": p} for d, p in ours.items()])}
        for d, p in sorted(ours.items()):
            where = "index_id = ? AND date = ? AND price = ?"
            if d in ref and abs(p / ref[d] - 1) > 1e-3:
                ops.append(Op("wrong close", "correct", f"SELECT count(*) FROM {T} WHERE {where}",
                              f"UPDATE {T} SET price = {ref[d]!r} WHERE {where}", (i, d, p)))
            elif d not in ref and d not in good:
                ops.append(Op("not a price, no other source", "delete", f"SELECT count(*) FROM {T} WHERE {where}",
                              f"DELETE FROM {T} WHERE {where}", (i, d, p)))
        new = [d for d in ref if min(ours) < d < max(ours) and d not in ours]
        if new:
            values = ", ".join(f"({i}, '{INDEX_NAMES[i]}', DATE '{d}', {ref[d]!r}, CURRENT_DATE)" for d in sorted(new))
            ops.append(Op("missing day", "add", f"SELECT {len(new)}",
                          f"INSERT INTO {T} (index_id, name, date, price, fetched_at) VALUES {values} ON CONFLICT (index_id, date) DO NOTHING"))
    return ops, notes


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
