"""Test 1 of docs/audits/2026-12-27-retired-models-retest-preregistration.md (AF-20261227-23).

Reads production, writes only --out, and never registers or saves a model.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
from measure_all_membership_model import COST, GAP_DAYS, forward_returns, summary  # also sets sys.path

ARMS, FIRST_TEST, BLOCK = ("real", "shuffled"), "2026-08-03", 12


def grade(pred: pd.DataFrame, ret: pd.DataFrame) -> dict:
    per = {}
    for day, g in pred.merge(ret, on=["symbol", "date"]).groupby("date"):
        if len(g) < 100:
            continue
        per[day] = {k: v for a in ARMS for k, v in (
            (f"ic_{a}", g[a].corr(g["ret"], method="spearman")),
            (f"net_{a}", g.nlargest(len(g) // 10, a)["ret"].mean() - g["ret"].mean() - COST))}
    p = pd.DataFrame.from_dict(per, orient="index").sort_index()
    res = {k: summary(p[k]) for k in p.columns}
    ic, h = res["ic_real"], len(p) // 2
    res["halves"] = [round(float(p["ic_real"][:h].mean()), 4), round(float(p["ic_real"][h:].mean()), 4)]
    good = ic["mean"] >= 0.03 and ic["t"] >= 2 and min(res["halves"]) > 0 and abs(res["ic_shuffled"]["mean"]) < 0.03
    res["verdict"] = "LOW-DATA" if ic["independent"] < 20 else "PASS" if good else "FAIL"
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    out = ap.parse_args().out
    from lightgbm import LGBMRegressor

    import cs_ranker as C
    from db_compat import connect
    df = C.load_cs_training_data()
    X, day = C.build_features(df), df["signal_date"]
    y = {"real": df["cs_percentile"], "shuffled": df.groupby("signal_date")["cs_percentile"].transform(
        lambda s: np.random.default_rng(42).permutation(s.to_numpy()))}
    preds = []
    tested = sorted(d for d in day.unique() if d >= FIRST_TEST)
    for i in range(0, len(tested), BLOCK):
        a, b = tested[i], tested[min(i + BLOCK, len(tested)) - 1]
        test = (day >= a) & (day <= b)
        train = day < (dt.date.fromisoformat(a) - dt.timedelta(days=GAP_DAYS)).isoformat()
        got = df.loc[test, ["symbol"]].assign(date=day[test])
        for arm in ARMS:
            m = LGBMRegressor(objective="regression_l2", n_estimators=400, learning_rate=0.05, num_leaves=63,
                              min_child_samples=20, subsample=0.8, colsample_bytree=0.8, random_state=42, verbose=-1)
            m.fit(X[train], y[arm][train], sample_weight=C._date_balanced_weights(day[train]))
            got[arm] = m.predict(X[test])
        preds.append(got.groupby(["symbol", "date"], as_index=False)[list(ARMS)].mean())
        print(f"{a}..{b} trained on {int(train.sum())}", flush=True)
    res = grade(pd.concat(preds, ignore_index=True), forward_returns(connect()))
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
