"""AF-20261229-17: recompute the stored earnings surprise that feature_store showed before the result was public.

Run once, after a full run of earnings_surprise_fetcher.py. The nightly job rewrites the last 504 days only; this covers
the older rows, and only those that already hold a value.

    python scripts/repair/repair_feature_store_earnings_surprise.py                 # dry-run
    python scripts/repair/repair_feature_store_earnings_surprise.py --apply --dump-path <whole-database dump>
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from feature_engineering import FeatureEngineer  # noqa: E402

LAST = "2025-09-30"  # past the start of the nightly window; the overlap gets the same values
COLS = ["last_eps_surprise_pct", "last_beat_score"]


def plan(conn):
    old = pd.DataFrame([tuple(r) for r in conn.execute(
        f"SELECT symbol, date FROM feature_store WHERE timeframe = 'D' AND date <= '{LAST}' AND ("
        + " OR ".join(f"{c} IS NOT NULL" for c in COLS) + ") ORDER BY symbol, date").fetchall()], columns=["symbol", "date"])
    fe, rows = FeatureEngineer(), []
    for sym, g in old.groupby("symbol"):
        f = fe._merge_earnings_clock(pd.DataFrame(index=pd.DatetimeIndex(g["date"])), sym)[COLS]
        rows += [(sym, d.date().isoformat(), *(None if v != v else float(v) for v in r))
                 for d, r in zip(f.index, f.itertuples(index=False, name=None))]
    conn.execute("SET timescaledb.max_tuples_decompressed_per_dml_transaction = 0")  # these chunks are compressed
    conn.execute("DROP TABLE IF EXISTS fs_eps_fix")
    conn.execute("CREATE TEMP TABLE fs_eps_fix (symbol text, date date, "
                 + ", ".join(f"{c} double precision" for c in COLS) + ") ON COMMIT PRESERVE ROWS")
    conn.executemany("INSERT INTO fs_eps_fix VALUES (?, ?, ?, ?)", rows)
    conn.execute("ANALYZE fs_eps_fix")
    where = (f"f.symbol = s.symbol AND f.date = s.date AND s.timeframe = 'D' AND s.date <= '{LAST}' AND ("
             + " OR ".join(f"s.{c} IS DISTINCT FROM f.{c}" for c in COLS) + ")")
    return [Op("feature_store", "update", f"SELECT count(*) FROM feature_store s, fs_eps_fix f WHERE {where}",
               "UPDATE feature_store s SET " + ", ".join(f"{c} = f.{c}" for c in COLS)
               + f" FROM fs_eps_fix f WHERE {where}")], [f"{len(rows)} rows of {old.symbol.nunique()} stocks recomputed"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
