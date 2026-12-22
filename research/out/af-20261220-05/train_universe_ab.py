"""AF-20261220-05: does training on stocks that were liquid at the time cost accuracy on liquid stocks, and how much
time does it save? Reads production, writes nothing to it.

Rule fixed before any result (2026-12-20):
  * split: the last 20% of signal dates are the holdout; training stops one label horizon (15 sessions) before it;
  * both arms use the same code, default parameters and holdout rows: those liquid in the 90 days before their month;
  * ensemble: adopt the liquid arm if its holdout AUC >= full arm - 0.005 (the repo's PROMOTION_MARGIN);
  * exit policy: adopt if both holdout MAEs <= full arm x 1.01;
  * the 90% interval from resampling whole dates is reported beside the verdict; it does not change the rule.
Amended 2026-12-20, before any metric was seen (exit arm only): the 150,000-row cap holds about 27 sessions, which
would leave about 7 to train on. So load up to 500,000 rows, hold out the last 29 sessions (20% of all sessions), and
train on the newest 150,000 rows up to the gap, as production does; the liquid arm filters that same window.

A pass means "no measured harm", not proof of equality: the holdout is about 25 sessions of overlapping labels.

    python research/out/af-20261220-05/train_universe_ab.py exit|ensemble
"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/server"))
import numpy as np
import pandas as pd

from datetime import timedelta

from core_universe import ENTER_CR, LOOKBACK_DAYS, MIN_SIZE
from db_compat import connect

_LIQUID_SQL = """
    SELECT symbol FROM nse_universe_history
     WHERE date >= CAST(? AS DATE) AND date < CAST(? AS DATE) AND series IN ('EQ', 'BE')
     GROUP BY symbol HAVING percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) / 100 >= ?
"""


def liquid_rows(df, conn=None, date_col: str = "signal_date"):
    """Training rows whose stock was liquid THEN: median turnover over the 90 days before the row's own month.

    Today's core list would be look-ahead: of 1,108 names liquid in August 2026 only 871 were core in December, and
    the ones that joined since did so by rising."""
    import pandas as pd
    month = pd.to_datetime(df[date_col]).dt.to_period("M")
    own = conn is None
    conn = connect() if own else conn
    try:
        keep = pd.Series(False, index=df.index)
        for m in sorted(month.unique()):
            start = m.start_time.date()
            liquid = {r[0] for r in conn.execute(_LIQUID_SQL, (start - timedelta(days=LOOKBACK_DAYS), start, ENTER_CR)).fetchall()}
            if len(liquid) < MIN_SIZE:
                raise RuntimeError(f"{len(liquid)} liquid stocks before {m}: turnover history is missing")
            keep |= (month == m) & df["symbol"].isin(liquid)
    finally:
        if own:
            conn.close()
    print(f"[core_universe] training on {int(keep.sum()):,} of {len(df):,} rows (liquid at the time)")
    return df[keep].reset_index(drop=True)

which = sys.argv[1]
t0 = time.time()
if which == "ensemble":
    import ml_ensemble as m
    raw = m.load_training_data(label="triple_barrier")
else:
    import exit_policy as e
    cap, e.MAX_TRAINING_ROWS = e.MAX_TRAINING_ROWS, 500_000
    raw = e.load_exit_training_data()
raw = raw.sort_values("signal_date").reset_index(drop=True)
load_s = time.time() - t0
raw["_row"] = np.arange(len(raw))
liquid = set(liquid_rows(raw)["_row"])
dates = sorted(pd.to_datetime(raw["signal_date"]).unique())
first_held = int(len(dates) * 0.8) if which == "ensemble" else len(dates) - 29
cut = dates[first_held]
train_end = dates[max(0, first_held - 15)]
d = pd.to_datetime(raw["signal_date"])
is_liq = raw["_row"].isin(liquid).to_numpy()
train, hold = (d <= train_end).to_numpy(), (d >= cut).to_numpy() & is_liq
if which == "exit":
    train[np.flatnonzero(train)[:-cap]] = False
out = {"model": which, "rows": len(raw), "liquid_rows": int(is_liq.sum()), "train_end": str(train_end)[:10],
       "holdout_from": str(cut)[:10], "holdout_rows": int(hold.sum()), "holdout_dates": int(d[hold].nunique()),
       "full_train_rows": int(train.sum()), "full_train_dates": int(d[train].nunique()),
       "load_seconds": round(load_s)}
print(json.dumps(out), flush=True)
raw = raw.drop(columns="_row")

if which == "ensemble":
    from sklearn.metrics import roc_auc_score
    X = m.build_features(raw)
    X, _ = m.drop_retired_source_features(raw, X)
    y = raw["outcome"].astype(int)
    hz = int(pd.to_numeric(raw["horizon_days"], errors="coerce").median() or 15)
else:
    from sklearn.ensemble import GradientBoostingRegressor
    X = e.build_features(raw)

pred = {}
for arm, mask in (("full", train), ("liquid", train & is_liq)):
    t = time.time()
    if which == "ensemble":
        model = m.train_ensemble(X[mask].reset_index(drop=True), y[mask].reset_index(drop=True),
                                 dates=raw.loc[mask, "signal_date"].reset_index(drop=True), horizon_days=hz)
        secs = time.time() - t
        pred[arm] = m.predict_proba_ensemble(model, X[hold])
        res = {"auc": float(roc_auc_score(y[hold], pred[arm]))}
    else:
        res, secs = {}, 0.0
        for k in ("mfe", "mae"):
            target = pd.to_numeric(raw[f"{k}_pct"], errors="coerce").fillna(0.0).to_numpy()
            t = time.time()
            g = GradientBoostingRegressor(n_estimators=300, max_depth=3, learning_rate=0.03, subsample=0.8, random_state=42)
            g.fit(X.values.astype(np.float32)[mask], target[mask])
            secs += time.time() - t
            pred[arm, k] = np.abs(target[hold] - g.predict(X.values.astype(np.float32)[hold]))
            res[f"{k}_mae"] = float(pred[arm, k].mean())
    out[arm] = {"train_rows": int(mask.sum()), "fit_seconds": round(secs), **res}
    print(arm, json.dumps(out[arm]), flush=True)

rng, groups = np.random.default_rng(0), [np.flatnonzero(d[hold].to_numpy() == x) for x in sorted(d[hold].unique())]
boot = []
for _ in range(300):
    idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
    if which == "ensemble":
        yy = y[hold].to_numpy()[idx]
        boot.append(roc_auc_score(yy, pred["liquid"][idx]) - roc_auc_score(yy, pred["full"][idx]))
    else:
        boot.append(max(pred["liquid", k][idx].mean() / pred["full", k][idx].mean() - 1 for k in ("mfe", "mae")))
out["liquid_minus_full_90pct"] = [round(float(q), 4) for q in np.percentile(boot, [5, 95])]
if which == "ensemble":
    out["adopt"] = out["liquid"]["auc"] >= out["full"]["auc"] - 0.005
else:
    out["adopt"] = all(out["liquid"][f"{k}_mae"] <= out["full"][f"{k}_mae"] * 1.01 for k in ("mfe", "mae"))
Path(__file__).with_name(f"result_{which}.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out), flush=True)
