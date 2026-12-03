"""R1/R2: regime label vs run-time inputs, and persistence. Pre-registered:
docs/audits/2026-12-03-unblocked-measurements-preregistration.md. Read-only (no _label_day call, which writes)."""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join("src", "server"))
import regime_detector as rd  # noqa: E402
from db_compat import read_df  # noqa: E402

with open(rd.HMM_PATH, "rb") as f:
    b = pickle.load(f)
model, scaler, labels = b["model"], b["scaler"], b["state_labels"]


def decode(df):
    st = model.predict(scaler.transform(df.fillna(0)))
    return labels.get(int(st[-1]), "SIDEWAYS")


rows = read_df("SELECT date::text AS date, regime, backfilled, features_json, computed_at::text AS computed_at "
               "FROM market_regimes WHERE date >= '2026-01-01' ORDER BY date", ())
print(f"2026 market_regimes rows {len(rows)}; backfilled=false {int((rows.backfilled == False).sum())}; "  # noqa: E712
      f"with features_json {int(rows.features_json.notna().sum())}")

out = []
for r in rows.itertuples():
    df = rd._load_hmm_features(lookback_days=120, as_of_date=r.date)
    if df.empty or df.index[-1].strftime("%Y-%m-%d") != r.date:
        out.append(dict(date=r.date, stored=r.regime, live=(r.backfilled is False or r.backfilled == 0),
                        final=None, runtime=None, ad_gap=np.nan, vix_gap=np.nan))
        continue
    final = decode(df)
    runtime, ad_gap, vix_gap = None, np.nan, np.nan
    if r.features_json:
        fj = json.loads(r.features_json)
        df2 = df.copy()
        for c in df2.columns:
            if c in fj and fj[c] is not None:
                df2.iloc[-1, df2.columns.get_loc(c)] = fj[c]
        runtime = decode(df2)
        if fj.get("advance_decline_ratio") is not None:
            ad_gap = float(df.advance_decline_ratio.iloc[-1]) - fj["advance_decline_ratio"]
        if fj.get("nifty_vix") is not None:
            vix_gap = float(df.nifty_vix.iloc[-1]) - fj["nifty_vix"]
    out.append(dict(date=r.date, stored=r.regime, live=not bool(r.backfilled), final=final, runtime=runtime,
                    ad_gap=ad_gap, vix_gap=vix_gap))

o = pd.DataFrame(out)
o.to_csv("research/out/unblocked-20261203/regime_replay.csv", index=False)
live = o[o.live & o.runtime.notna() & o.final.notna()]
n = len(live)
flip = int((live.final != live.runtime).sum())
print(f"\n===== R1: same live model, last-day inputs final vs as-run =====")
print(f"live dates with both labels: {n}; relabel when last-day inputs are final: {flip} ({flip / max(n, 1):.1%})")
print(f"verdict: {'run-time inputs change labels materially (>= 10%)' if n and flip / n >= 0.10 else 'input finality is not what drives the flips (< 10%)'}")
print(f"A/D gap final - as-run: |gap| > 0.05 on {int((live.ad_gap.abs() > 0.05).sum())} of {int(live.ad_gap.notna().sum())}; "
      f"median |gap| {live.ad_gap.abs().median():.4f}; max |gap| {live.ad_gap.abs().max():.4f}")
print(f"VIX gap final - as-run: |gap| > 0.5 on {int((live.vix_gap.abs() > 0.5).sum())} of {int(live.vix_gap.notna().sum())}; "
      f"median |gap| {live.vix_gap.abs().median():.4f}")
if flip:
    print(live[live.final != live.runtime][["date", "stored", "runtime", "final", "ad_gap", "vix_gap"]].to_string(index=False))
both = o[o.final.notna()]
print(f"\n(descriptive, confounded by the 10-25 pickle swap) replayed final label == stored label: "
      f"{int((both.final == both.stored).sum())} of {len(both)}; on/after 2026-10-26: "
      f"{int(((both.final == both.stored) & (both.date >= '2026-10-26')).sum())} of {int((both.date >= '2026-10-26').sum())}")


def episodes(s):
    s = list(s)
    lens, cur = [], 1
    for a, b2 in zip(s, s[1:]):
        if a == b2:
            cur += 1
        else:
            lens.append(cur)
            cur = 1
    lens.append(cur)
    return lens


def persist(s, k):
    s = list(s)
    outl, cur = [s[0]], s[0]
    for i in range(1, len(s)):
        if s[i] != cur and i - k + 1 >= 0 and all(x == s[i] for x in s[i - k + 1:i + 1]):
            cur = s[i]
        outl.append(cur)
    return outl


print("\n===== R2: persistence (descriptive) =====")
for name, ser in (("stored", o.stored), ("final-input replay", o.final.dropna())):
    ser = list(ser)
    e = episodes(ser)
    print(f"{name}: {len(ser)} dates, {len(e)} episodes, <= 2 sessions: {sum(1 for x in e if x <= 2)}, "
          f"median length {np.median(e):.0f}")
    for k in (2, 3):
        p = persist(ser, k)
        ch = sum(1 for a, b2 in zip(ser, p) if a != b2)
        ep = episodes(p)
        print(f"   k={k}: dates changed {ch} ({ch / len(ser):.1%}), episodes {len(ep)}, <= 2 sessions {sum(1 for x in ep if x <= 2)}")
