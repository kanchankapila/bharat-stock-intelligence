"""R7: combined (-rel5, +dtrend) score, books A (rebuild) and B (30% buffer). Pre-registered in
docs/audits/2026-12-02-retest-preregistration.md. Read-only. Run from the repo root."""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.join("src", "server"))
import signal_eval as se  # noqa: E402

spec = importlib.util.spec_from_file_location("r5", "research/out/retest-20261202/r5_new_tests.py")
r5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r5)

px = r5.panel()
w = px[px.date >= "2024-01-01"].merge(r5.q("SELECT symbol, sector FROM nse_stocks WHERE sector IS NOT NULL"),
                                      on="symbol", how="left")
e = w[w.elig & w.ret5.notna() & w.sector.notna()]
cnt = e.groupby(["date", "sector"]).symbol.transform("count")
med = e.groupby(["date", "sector"]).ret5.transform("median")
w.loc[e.index[cnt >= 5], "rel5"] = (e.ret5 - med)[cnt >= 5] * 100
dv = r5.q("SELECT symbol, date, deliv_pct FROM nse_universe_history WHERE date >= '2023-11-01' AND deliv_pct IS NOT NULL")
dv["date"] = pd.to_datetime(dv.date)
dv = dv.drop_duplicates(["symbol", "date"]).sort_values(["symbol", "date"])
g = dv.groupby("symbol").deliv_pct
dv["dtrend"] = g.transform(lambda x: x.rolling(5, min_periods=5).mean()) - g.transform(lambda x: x.rolling(20, min_periods=20).mean())
w = w.merge(dv[["symbol", "date", "dtrend"]], on=["symbol", "date"], how="left")
u = w[w.elig].copy()

gate = se.daily_rank_ic(u, "rel5", "r_h5").mean()
print(f"harness gate: rel5 h5 mean IC {gate:+.4f} vs R6 -0.0286 -> {'PASS' if abs(gate - -0.0286) <= 0.0005 else 'FAIL'}")
if abs(gate - -0.0286) > 0.0005:
    sys.exit("harness gate failed; R7 not read")

u["neg_rel5"] = -u["rel5"]
both = u.dropna(subset=["neg_rel5", "dtrend"]).copy()
both["rk_a"] = both.groupby("date").neg_rel5.rank(pct=True)
both["rk_b"] = both.groupby("date").dtrend.rank(pct=True)
both["combo"] = (both.rk_a + both.rk_b) / 2
rc = both.groupby("date").apply(lambda x: x.rk_a.corr(x.rk_b)).mean()
print(f"mean daily rank correlation of the two components: {rc:+.3f}; rows {len(both):,}, dates {both.date.nunique()}")

ic = se.daily_rank_ic(both, "combo", "r_h5")
s = se.ic_summary(ic, horizon=5)
print(f"combined h5: IC {s['mean_ic']:+.4f} t_NW {s['t_nw']:+.2f} halves {s['half_1']:+.4f}/{s['half_2']:+.4f} "
      f"years {s['years_same_sign']} placebo {se.placebo_ic(both, 'combo', 'r_h5', seeds=3):+.4f}")
for name, col in (("rel5 alone", "rk_a"), ("dtrend alone", "rk_b")):
    si = se.ic_summary(se.daily_rank_ic(both, col, "r_h5"), horizon=5)
    print(f"  {name} on the same rows: IC {si['mean_ic']:+.4f} t_NW {si['t_nw']:+.2f}")

tests = []
for label, hq in (("A rebuild", None), ("B buffer30", 0.30)):
    b = se.turnover_book(both, "combo", "r_h5", step=5, side="top", cost_rt=0.30, hold_q=hq)
    bs = se.book_summary(b)
    p = float(2 * norm.sf(abs(bs["t"]))) if bs["t"] == bs["t"] else 1.0
    tests.append((label, bs, p))
    print(f"book {label}: net excess {bs['net_excess']:+.3f}% (t {bs['t']:+.2f}) gross {bs['gross_excess']:+.3f}% "
          f"turnover {bs['avg_turnover']:.0%} periods {bs['periods']} years+ {bs['years_positive']}")
keep = se.holm([p for *_, p in tests])
print("Holm over 2 books (pass = Holm AND net > 0 AND >= 2/3 years positive):")
for (label, bs, p), k in zip(tests, keep):
    ok = k and bs["net_excess"] > 0 and int(bs["years_positive"].split("/")[0]) >= 2
    print(f"  {label}: p {p:.4f} holm {'Y' if k else 'n'} -> {'PASS' if ok else 'FAIL'}")
