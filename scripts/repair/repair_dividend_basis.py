"""AF-20261221-10: put stock_ohlcv bars that Yahoo scaled for dividends back on the exchange price.

backfill_ohlcv.py and screener_ohlcv_backfill.py downloaded with auto_adjust=True until 2026-12-21, so their bars sit
below the exchange price by the dividends paid later, next to split-only bars. A bar is rescaled (OHLC only) when all hold:
  - its close is 0.1% to 15% BELOW the official close (nse_universe_history, EQ or BE);
  - its open is off by the SAME ratio (within 0.1%): scaling, not a wrong or part-day print;
  - no split, bonus or rights factor of ours is dated after it: nothing else explains the ratio;
  - dividends recorded after it are large enough to account for the gap, which rules out an adjusted rights issue
    (M&MFIN, MIRCELECTR) or an action missing from our factor table;
  - it is not quarantined (is_suspect = 0).
Rows already right do not match, so a second run changes nothing. Derived tables are not recomputed.

    python scripts/repair/repair_dividend_basis.py --rollback-csv backups/<name>.csv            # dry-run, writes the CSV
    ... --apply --dump-path <dump holding chunk data>
"""
from __future__ import annotations

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

START = "2025-05-12"
MATCH = """
    FROM (SELECT DISTINCT ON (symbol, date) symbol, date AS d, open AS ro, close AS rc
          FROM nse_universe_history WHERE series IN ('EQ', 'BE') AND open > 0 AND close > 0 AND date >= CAST(? AS date)
          ORDER BY symbol, date, CASE series WHEN 'EQ' THEN 0 ELSE 1 END) r
    WHERE r.symbol = o.symbol AND r.d = o.date::date AND o.date >= ? AND COALESCE(o.is_suspect, 0) = 0
      AND o.open > 0 AND o.close > 0
      AND o.close / r.rc - 1 BETWEEN -0.15 AND -0.001
      AND ABS((o.open / r.ro) / (o.close / r.rc) - 1) < 0.001
      AND NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors f WHERE f.symbol = o.symbol AND f.ex_date > o.date::date)
      AND 1 - o.close / r.rc <= 0.002 + 1.25 / r.rc * (
          SELECT SUM(a.amount) FROM (SELECT ex_date, MAX(amount) AS amount FROM corporate_actions
              WHERE symbol = o.symbol AND action_type LIKE 'DIVIDEND%%' AND amount > 0 AND ex_date > o.date::date GROUP BY ex_date) a)"""


def plan(conn, rollback_csv=None):
    rows = conn.execute("SELECT o.symbol, o.date, o.open, o.high, o.low, o.close, o.adjustment_basis, r.rc"
                        + MATCH.replace("FROM (", "FROM stock_ohlcv o, (", 1), (START, START)).fetchall()
    rows = [tuple(r) for r in rows]
    if rollback_csv:
        with open(rollback_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "date", "open", "high", "low", "close", "adjustment_basis", "official_close"])
            w.writerows(rows)
    dates = [str(r[1])[:10] for r in rows]
    notes = [f"{len(rows)} bars in {len({r[0] for r in rows})} symbols, {min(dates)}..{max(dates)}" if rows else "nothing to repair"]
    op = Op("stock_ohlcv dividend-scaled bars", "rescale",
            "SELECT COUNT(*)" + MATCH.replace("FROM (", "FROM stock_ohlcv o, (", 1),
            "UPDATE stock_ohlcv o SET open = o.open * r.rc / o.close, high = o.high * r.rc / o.close, "
            "low = o.low * r.rc / o.close, close = r.rc, adjustment_basis = 'split_only'" + MATCH, (START, START))
    return ([op] if rows else []), notes


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--rollback-csv", help="export every matched row first; required with --apply")
    args = ap.parse_args(argv)
    if args.apply and not args.rollback_csv:
        print("REFUSED: --apply requires --rollback-csv")
        return 2

    def _plan(c):
        if args.apply:  # most of these bars sit in compressed chunks; the default cap of 100,000 rows would abort the write
            c.execute("SET LOCAL timescaledb.max_tuples_decompressed_per_dml_transaction = 0")
        return plan(c, args.rollback_csv)
    return run(args, conn, _plan)


if __name__ == "__main__":
    raise SystemExit(main())
