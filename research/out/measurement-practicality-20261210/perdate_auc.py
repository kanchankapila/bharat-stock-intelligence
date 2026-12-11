"""AF-20261210-15: pooled vs per-date-averaged hit_AUC on every powered factor_edge reading.

Read-only (nothing persisted). Reuses factor_edge's own loaders, forward returns, median
centring and _metrics, so the pooled column must reproduce the harness; the per-date column
is the same label and score with roc_auc_score taken within each date, then averaged
(the panel spec's "per-date, then average").

Run from src/server:  ../../backend-python/venv/Scripts/python.exe \
    ../../research/out/measurement-practicality-20261210/perdate_auc.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
import factor_edge as fe  # noqa: E402
from db_compat import connect  # noqa: E402

# (table, date_col, entry, horizons, scores) -- the 28 readings with eff_dates >= 20 and
# symbols >= 50 in their latest factor_edge_history run (regime ALL), 2026-12-11.
SPECS = [
    ("deep_learning_predictions", "prediction_date", "close", [1], ["prob_up_15d", "prob_up_1d", "prob_up_5d"]),
    ("engine_composite_scores", "date", "close", [1, 5], ["composite"]),
    ("stock_futures_oi_history", "date", "close", [1], ["basis", "oi_change", "oi_pcr", "oi_pct_change", "rollover_pct"]),
    ("stock_futures_oi_history", "date", "open", [1], ["basis", "oi_change", "oi_pcr", "oi_pct_change", "rollover_pct"]),
    ("technical_signals", "date", "close", [1, 5], ["breakout_probability", "cs_score", "signal_score", "win_probability"]),
    ("technical_signals", "date", "open", [1, 5], ["win_probability"]),
    ("trendlyne_adv_tech_daily", "date", "open", [1], ["momentum_score"]),
    ("unified_recommendations", "generated_at", "open", [1],
     ["breakout_score", "confluence_score", "ml_score", "technical_score", "unified_score"]),
]
MIN_PER_DATE, MIN_N = 10, 100


def per_date_auc(d, score, N):
    d = d.dropna(subset=[score, f"fwd_{N}", f"xs_{N}"])
    aucs = []
    for _, g in d.groupby("date"):
        y = (g[f"xs_{N}"] > 0).astype(int)
        if len(g) >= MIN_PER_DATE and y.nunique() > 1 and g[score].nunique() > 3:
            aucs.append(roc_auc_score(y, g[score]))
    return float(np.mean(aucs)) if aucs else float("nan")


def main():
    con = connect()
    rows = []
    for table, date_col, entry, horizons, scores in SPECS:
        df = fe._load(con, table, "symbol", date_col, scores)
        lo = (df["date"].min() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
        oh = fe._forward_returns(con, lo, horizons, entry=entry)
        m = df.merge(oh[["symbol", "date"] + [f"fwd_{N}" for N in horizons]], on=["symbol", "date"])
        for N in horizons:
            m[f"xs_{N}"] = m.groupby("date")[f"fwd_{N}"].transform(lambda x: x - x.median())
        for s in scores:
            for N in horizons:
                res = fe._metrics(m, s, N, MIN_PER_DATE, MIN_N)
                if res is None:
                    continue
                mic, pooled, n, dates, syms = res
                pdauc = per_date_auc(m, s, N)
                rows.append(dict(table=table, entry=entry, score=s, h=N, ic=mic, pooled_auc=pooled,
                                 perdate_auc=pdauc, dates=dates, eff=fe._effective_dates(dates, N),
                                 syms=syms, verdict_pooled=fe._verdict(mic, pooled, dates, syms, N),
                                 verdict_perdate=fe._verdict(mic, pdauc, dates, syms, N)))
                print(f"{table:28} {entry:5} {s:22} h{N:<2} IC {mic:+.4f} pooled {pooled:.4f} "
                      f"per-date {pdauc:.4f} dates {dates} eff {rows[-1]['eff']:.1f} "
                      f"{rows[-1]['verdict_pooled']} -> {rows[-1]['verdict_perdate']}", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(Path(__file__).with_name("perdate_auc_result.csv"), index=False)
    changed = out[out.verdict_pooled != out.verdict_perdate]
    print(f"\n{len(out)} readings; verdicts changed: {len(changed)}")
    print(f"mean(per-date - pooled) AUC: {(out.perdate_auc - out.pooled_auc).mean():+.4f}")
    if len(changed):
        print(changed[["table", "entry", "score", "h", "ic", "pooled_auc", "perdate_auc",
                       "verdict_pooled", "verdict_perdate"]].to_string(index=False))


if __name__ == "__main__":
    main()
