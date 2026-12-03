import pandas as pd, numpy as np
b = pd.read_csv("before.csv"); a = pd.read_csv("after.csv")
d = b[["symbol", "adt", "timeframe", "cost", "size_mult"]].merge(a[["symbol", "cost", "size_mult"]], on="symbol", suffixes=("_b", "_a"))
d["dc_bps"] = (d.cost_a - d.cost_b) * 1e4; d["dsize"] = d.size_mult_a - d.size_mult_b
d["band"] = pd.cut(d.adt / 1e7, [-1, 1, 10, 50, 1e9], labels=["< Rs1cr", "Rs1-10cr", "Rs10-50cr", ">= Rs50cr"])
print(f"{len(d)} names in the latest ranker run")
g = d.groupby("band", observed=True).agg(n=("symbol", "size"), raised=("dc_bps", lambda x: int((x > 0.2).sum())),
      cost_before=("cost_b", lambda x: x.median() * 1e4), cost_after=("cost_a", lambda x: x.median() * 1e4),
      max_rise_bps=("dc_bps", "max"), size_before=("size_mult_b", "median"), size_after=("size_mult_a", "median"),
      max_size_cut=("dsize", "min"))
print(g.round(3).to_string())
print(f"names whose size multiplier moved by more than 0.5%: {int((d.dsize.abs() > 0.005).sum())}; "
      f"zeroed before/after: {int((d.size_mult_b == 0).sum())}/{int((d.size_mult_a == 0).sum())}; "
      f"DP-only change on delivery names (bps): {d[d.dc_bps.between(0.1, 0.2)].dc_bps.median():.3f}")
d.to_csv("before_after.csv", index=False)
