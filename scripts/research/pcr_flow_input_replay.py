"""Paired replay for AF-20261208-13 / AF-20261206-01. Read-only. Rules: docs/audits/2026-12-23-pcr-flow-input-repair-preregistration.md"""
import os, pickle, sys, time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "6"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "server"))
from db_compat import read_df
from ml_ensemble import build_features, full_feature_train_sql
from signal_eval import daily_rank_ic, newey_west_t, nw_lags

ARMS = ("base", "pcr", "flow", "both")
RAW = ["pcr_oi", "pcr_vol", "fii_10d_net", "dii_3d_net"]
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)


def corrected(df, arm, flow):
    d = df.copy(deep=False)
    if arm in ("pcr", "both"):
        fake = (df.pcr_oi == 1) & (df.pcr_vol == 1)
        d["pcr_oi"] = df.chain_pcr.where(df.chain_pcr.notna(), df.pcr_oi.mask(fake))
        d["pcr_vol"] = df.pcr_vol.mask(fake)
    if arm in ("flow", "both"):
        for c in ("fii_10d_net", "dii_3d_net"):
            d[c] = df[c].where(df[c].isna(), df.ts_date.map(flow[c]))
    return d


def load():
    f = read_df("SELECT date, fii_net, dii_net FROM fii_dii_flow ORDER BY date")
    f["date"] = pd.to_datetime(f.date)
    days = pd.date_range("2026-05-01", "2026-12-31")
    flow = {c: {d: f.loc[f.date < d, s].tail(n).sum() for d in days} for c, s, n in
            (("fii_10d_net", "fii_net", 10), ("dii_3d_net", "dii_net", 3))}
    cols, joins = full_feature_train_sql("so", "signal_date")
    dates = read_df("SELECT DISTINCT signal_date::text d FROM signal_outcomes WHERE horizon_days=1 AND signal_source='technical' "
                    "AND outcome<>'PENDING' AND signal_date>='2026-05-18' ORDER BY 1").d.tolist()
    if len(sys.argv) > 2: dates = dates[-int(sys.argv[2]):]
    for i in range(0, len(dates), 10):
        p = OUT / f"part{i:03d}.pkl"
        if p.exists(): continue
        t = time.time(); a, b = dates[i], dates[min(i + 9, len(dates) - 1)]
        df = read_df(f"""SELECT so.symbol, so.signal_date, so.horizon_days, ts.signal_score, ts.signals_json, se.vol_rank,
              se.tb_label, se.mfe_pct mfe1, se.mae_pct mae1, s5.mfe_pct mfe5, s5.mae_pct mae5,
              ts.date AS ts_date, ts.signal_type AS ts_type, o.pcr AS chain_pcr, bar.close*bar.volume AS traded, {cols}
            FROM signal_outcomes so
            JOIN signal_excursions se ON se.symbol=so.symbol AND se.signal_date=so.signal_date AND se.horizon_days=1
            LEFT JOIN signal_excursions s5 ON s5.symbol=so.symbol AND s5.signal_date=so.signal_date AND s5.horizon_days=5
            {joins}
            LEFT JOIN LATERAL (SELECT pcr FROM stock_options_oi x WHERE x.symbol=so.symbol AND x.date=ts.date AND x.pcr IS NOT NULL
                               ORDER BY x.expiry LIMIT 1) o ON true
            LEFT JOIN stock_ohlcv bar ON bar.symbol=so.symbol AND bar.date=so.signal_date
            WHERE so.horizon_days=1 AND so.signal_source='technical' AND so.outcome<>'PENDING' AND se.tb_label IS NOT NULL
              AND so.signal_date BETWEEN '{a}' AND '{b}'""")
        df = df.loc[:, ~df.columns.duplicated()].drop_duplicates(["symbol", "signal_date"]).reset_index(drop=True)
        df["ts_date"] = pd.to_datetime(df.ts_date)
        for c in RAW + ["chain_pcr"]: df[c] = pd.to_numeric(df[c], errors="coerce")
        X = {arm: build_features(corrected(df, arm, flow)).astype("float32") for arm in ARMS}
        diff = {arm: X[arm][[c for c in X["base"] if not np.array_equal(X["base"][c], X[arm][c], equal_nan=True)]] for arm in ARMS[1:]}
        keep = ["symbol", "signal_date", "tb_label", "mfe1", "mae1", "mfe5", "mae5", "ts_type", "traded", "chain_pcr"]
        pickle.dump((df[keep], X["base"], diff), open(p, "wb"))
        print(f"[load] {a}..{b} rows={len(df)} feats={X['base'].shape[1]} {time.time()-t:.0f}s changed:",
              {k: list(v) for k, v in diff.items()}, flush=True)


if __name__ == "__main__":
    load()
