"""R6: re-grade N2/N3 with src/server/signal_eval.py. Pre-registered in
docs/audits/2026-12-02-retest-preregistration.md. Read-only. Run from the repo root."""
import importlib.util
import math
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
px["dret"] = px.groupby("symbol").close.pct_change()
px["vol20"] = px.groupby("symbol").dret.transform(lambda x: x.rolling(20, min_periods=15).std())
px["log_adt"] = np.log(px.adt.where(px.adt > 0))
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

ic_check = se.daily_rank_ic(u, "dtrend", "r_h1").mean()
print(f"harness gate: N3 h1 mean IC {ic_check:+.4f} vs R5 +0.0195 -> {'PASS' if abs(ic_check - 0.0195) <= 0.0005 else 'FAIL'}")
if abs(ic_check - 0.0195) > 0.0005:
    sys.exit("harness gate failed; R6 not read")

for s in ("rel5", "dtrend"):
    u[f"{s}_n"] = se.neutralize(u, s, groups=["sector"], controls=["log_adt", "vol20"])

tests = []
for sig, name in (("rel5", "N2 sector-relative 5d"), ("dtrend", "N3 delivery trend")):
    for h, ret, step in ((1, "r_h1", 1), (5, "r_h5", 5)):
        ic = se.daily_rank_ic(u, sig, ret)
        s = se.ic_summary(ic, horizon=h)
        print(f"\n{name} h{h}: IC {s['mean_ic']:+.4f} t_NW {s['t_nw']:+.2f} (eff {s['eff_dates']:.0f}), "
              f"halves {s['half_1']:+.4f}/{s['half_2']:+.4f}, years {s['years_same_sign']}, "
              f"placebo {se.placebo_ic(u, sig, ret, seeds=3):+.4f}")
        for variant, col in (("raw", sig), ("neutral", f"{sig}_n")):
            ics = se.daily_rank_ic(u, col, ret).mean()
            side = "top" if ics > 0 else "bottom"
            b = se.turnover_book(u, col, ret, step=step, side=side, cost_rt=0.30)
            bs = se.book_summary(b)
            p = float(2 * norm.sf(abs(bs["t"]))) if bs["t"] == bs["t"] else 1.0
            tests.append((f"{name} h{h} {variant} {side}", bs, p))
            print(f"  book {variant:7s} {side:6s}: net excess {bs['net_excess']:+.3f}% (t {bs['t']:+.2f}), gross excess "
                  f"{bs['gross_excess']:+.3f}%, avg turnover {bs['avg_turnover']:.0%}, periods {bs['periods']}, years+ {bs['years_positive']}")

keep = se.holm([p for *_, p in tests])
print("\nHolm across the 8 book tests (pass = Holm AND net > 0 AND >= 2/3 years positive):")
for (label, bs, p), k in zip(tests, keep):
    yrs_pos = int(bs["years_positive"].split("/")[0])
    ok = k and bs["net_excess"] > 0 and yrs_pos >= 2
    print(f"  {label:40s} p {p:.4f} holm {'Y' if k else 'n'} -> {'PASS' if ok else 'FAIL'}")
