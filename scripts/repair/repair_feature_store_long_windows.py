"""AF-20261227-15: fill the price indicators the nightly rebuild blanked in feature_store before its present window.

Each night rewrote its first year without the bars a 200- or 252-session indicator needs. Rows inside the present
504-day window are corrected by the nightly job itself; this fills the older ones. Only blank values are filled.

    python scripts/repair/repair_feature_store_long_windows.py                 # dry-run
    python scripts/repair/repair_feature_store_long_windows.py --apply --dump-path <whole-database dump>
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from feature_engineering import WARM_UP_DAYS, FeatureEngineer  # noqa: E402

FIRST, LAST = "2025-04-01", "2025-08-31"
COLS = ["ret_1d", "ret_5d", "ret_15d", "ret_21d", "ret_63d", "ret_126d", "ret_252d", "ret_12m_ex1m",
        "sma20", "sma50", "sma200", "dist_sma20_pct", "dist_sma200_pct", "rsi_14", "rsi_28",
        "macd", "macd_signal", "macd_hist", "stoch_k", "stoch_d", "cci", "williams_r",
        "bb_upper", "bb_lower", "bb_width", "bb_pct", "hist_vol_21d", "hist_vol_63d",
        "volume_ratio_5d", "volume_ratio_20d", "obv_slope", "vwap", "vwap_dist_pct",
        "mtf_alignment_score"]


def plan(conn):
    start = (pd.Timestamp(FIRST) - pd.Timedelta(days=WARM_UP_DAYS)).date().isoformat()
    bars = pd.DataFrame([tuple(r) for r in conn.execute(
        "SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv WHERE date >= ? AND date <= ? "
        "AND COALESCE(is_suspect, 0) = 0 ORDER BY symbol, date", (start, LAST)).fetchall()],
        columns=["symbol", "date", "open", "high", "low", "close", "volume"])
    bars["date"] = pd.to_datetime(bars["date"])
    fe, rows = FeatureEngineer(), []
    for sym, g in bars.groupby("symbol"):
        g = g.drop(columns="symbol").set_index("date").astype(float)
        if len(g) < 60:
            continue
        f = fe._compute_ohlcv_features(g).loc[FIRST:, COLS]
        vals = f.astype(float).replace([float("inf"), float("-inf")], float("nan"))
        rows += [(sym, d.date().isoformat(), *(None if v != v else v for v in r))
                 for d, r in zip(vals.index, vals.itertuples(index=False, name=None))]
    conn.execute("SET timescaledb.max_tuples_decompressed_per_dml_transaction = 0")  # these chunks are compressed
    conn.execute("DROP TABLE IF EXISTS fs_long_fix")
    conn.execute("CREATE TEMP TABLE fs_long_fix (symbol text, date date, "
                 + ", ".join(f"{c} double precision" for c in COLS) + ") ON COMMIT PRESERVE ROWS")
    conn.executemany(f"INSERT INTO fs_long_fix VALUES ({', '.join('?' * (len(COLS) + 2))})", rows)
    conn.execute("ANALYZE fs_long_fix")
    where = (f"f.symbol = s.symbol AND f.date = s.date AND s.timeframe = 'D' AND s.date >= '{FIRST}' AND s.date <= '{LAST}' AND ("
             + " OR ".join(f"(s.{c} IS NULL AND f.{c} IS NOT NULL)" for c in COLS) + ")")
    return [Op("feature_store", "update", f"SELECT count(*) FROM feature_store s, fs_long_fix f WHERE {where}",
               "UPDATE feature_store s SET " + ", ".join(f"{c} = COALESCE(s.{c}, f.{c})" for c in COLS)
               + f" FROM fs_long_fix f WHERE {where}")], [f"{len(rows)} rows recomputed"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
