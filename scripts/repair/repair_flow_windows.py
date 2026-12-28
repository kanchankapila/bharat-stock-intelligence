"""AF-20261206-01: give technical_signals one fund-flow value per date, from a flow table without false days.

fii_dii_flow: 2026-09-23 was stored as zeros before the vendor had its figures, and three rows hold a domestic figure
under a date with day and month swapped (2026-08-09, a Sunday, repeats 2026-09-08). They take a slot in every sum.

technical_signals: fii_3d_net, fii_10d_net and dii_3d_net become the sum of the sessions before the row's date
(backfill_technical_features._flow_nets, the rule of all three writers), from 2026-10-05 only. Earlier rows are left
alone: until 2026-09-16 the flow table holds the TradeBrains (NSDL) series, while those rows were written from NSE's,
so "correcting" them to today's table would replace one series with another.

    python scripts/repair/repair_flow_windows.py                 # dry-run
    python scripts/repair/repair_flow_windows.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

from backfill_technical_features import _flow_nets  # noqa: E402

SINCE = "2026-10-05"  # first date whose ten earlier sessions all come from NSE's series
# InvestSights, read 2026-12-28; its 2026-09-22 row equals the NSE row stored here.
ZERO_DAY = {"2026-09-23": (13580.4, 11962.95, 1617.45, 14404.9, 12063.44, 2341.46)}
SWAPPED = {"2026-01-04": "2026-04-01", "2026-06-07": "2026-07-06", "2026-08-09": "2026-09-08"}

_IS_ZERO = "date = ? AND fii_buy = 0 AND fii_sell = 0 AND fii_net = 0"
_IS_SWAPPED = ("f.date = ? AND f.fii_net IS NULL AND EXISTS (SELECT 1 FROM fii_dii_flow r WHERE r.date = ? AND r.dii_net = f.dii_net) "
               "AND NOT EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.date = f.date AND COALESCE(o.is_suspect, 0) = 0)")
_OFF = " OR ".join(f"{c} IS NULL OR ABS({c} - CAST(? AS DOUBLE PRECISION)) > 0.01" for c in ("fii_3d_net", "fii_10d_net", "dii_3d_net"))


def plan(conn):
    ops, flows = [], {str(r[0])[:10]: (r[1], r[2]) for r in conn.execute(
        "SELECT CAST(date AS TEXT), fii_net, dii_net FROM fii_dii_flow").fetchall()}
    for d, v in ZERO_DAY.items():
        if flows.get(d) == (0, 0):
            flows[d] = (v[2], v[5])
        ops.append(Op("flow day stored as zeros", "update", f"SELECT count(*) FROM fii_dii_flow WHERE {_IS_ZERO}",
                      f"UPDATE fii_dii_flow SET (fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net) = {v} WHERE {_IS_ZERO}", (d,)))
    for d, real in SWAPPED.items():
        flows.pop(d, None)
        ops.append(Op("flow day with a swapped date", "delete", f"SELECT count(*) FROM fii_dii_flow f WHERE {_IS_SWAPPED}",
                      f"DELETE FROM fii_dii_flow f WHERE {_IS_SWAPPED}", (d, real)))
    skipped = []
    for (d,) in conn.execute("SELECT DISTINCT CAST(date AS TEXT) FROM technical_signals WHERE date >= ? ORDER BY 1", (SINCE,)).fetchall():
        d = d[:10]
        want = _flow_nets(flows, d)
        if None in want:
            skipped.append(d)
            continue
        ops.append(Op(f"signal rows {d[:7]}", "update", f"SELECT count(*) FROM technical_signals WHERE date = ? AND ({_OFF})",
                      f"UPDATE technical_signals SET fii_3d_net = {want[0]!r}, fii_10d_net = {want[1]!r}, dii_3d_net = {want[2]!r} "
                      f"WHERE date = ? AND ({_OFF})", (d, *want)))
    return ops, [f"left alone, a flow figure is missing: {', '.join(skipped)}"] if skipped else []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
