"""After the registered result, labelled exploratory: is the learned score more than recent return and volatility?"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import measure as m  # noqa: E402
from signal_eval import neutralize  # noqa: E402

sessions, raw, exc = m.panel()
s = m.with_ret(m.learned(m.events(sessions), exc[5], sessions), exc, sessions)
px = m.read_df("SELECT symbol, date::text AS date, close FROM stock_ohlcv WHERE date >= '2026-02-15' AND COALESCE(is_suspect,0)=0 AND close>0")
c = px.pivot_table(index="date", columns="symbol", values="close").reindex(sessions)
feats = {"r1": c.pct_change(1, fill_method=None), "r5": c.pct_change(5, fill_method=None),
         "r21": c.pct_change(21, fill_method=None), "vol21": c.pct_change(fill_method=None).rolling(21).std()}
for k, f in feats.items():
    s = s.merge(m.long(s[["t", "symbol"]], f, sessions, k), on=["t", "symbol"], how="left")
s = s.dropna(subset=["r21", "vol21"])
out = {"mean_daily_rank_corr": {k: round(s.groupby("t")[["score", k]].corr(method="spearman").iloc[0::2, 1].mean(), 3) for k in feats}}
for name, ctl in {"none": None, "returns": ["r1", "r5", "r21"], "vol": ["vol21"], "returns+vol": list(feats)}.items():
    s["n"] = s["score"] if ctl is None else neutralize(s, "score", controls=ctl)
    out[f"ic5_after_{name}"] = {k: v for k, v in m.ic(s, "n", "e5", 5)[0].items() if k in ("mean_ic", "t_nw", "p_cal", "half_1", "half_2")}
s["rev"] = -s["r5"]
s["lowvol"] = -s["vol21"]
for k in ("rev", "lowvol"):
    out[f"ic5_{k}_same_rows"] = {a: v for a, v in m.ic(s, k, "e5", 5)[0].items() if a in ("mean_ic", "t_nw", "p_cal")}
Path(__file__).with_name("diagnostic.json").write_text(json.dumps(out, indent=1), encoding="utf8")
print(json.dumps(out, indent=1))
