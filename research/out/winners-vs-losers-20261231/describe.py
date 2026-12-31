"""Plain winner / rest figures for the owner page. Written after the result; describes facts already tested in output.txt and decides nothing.
    python describe.py <cache> <positions.pkl>"""
import sys

import numpy as np
import pandas as pd

from study import SINCE, UNTIL, load

p = load(sys.argv[1])
pos, _ = pd.read_pickle(sys.argv[2])
b = pos[(pos.opened >= SINCE) & (pos.opened < UNTIL) & (pos.state == "CLOSED") & pos.window_over & (pos.timeframe == "SWING")].copy()
b["win"] = b.reason == "TARGET"
print(f"{b.win.sum()} winners of {len(b)} ({b.win.mean() * 100:.1f}%), {b.opened.nunique()} days, {b[b.win].symbol.nunique()} different winning stocks")
r = b.groupby("symbol").win.agg(["sum", "count"])
print("stocks bought 3+ times:", (r["count"] >= 3).sum(), "| won every time:", ((r["count"] >= 3) & (r["sum"] == r["count"])).sum(), "| never won:", ((r["count"] >= 3) & (r["sum"] == 0)).sum())
d = b.groupby("opened").win.agg(["sum", "count"]).sort_values("sum", ascending=False)
print("winners from the best 5 days:", d["sum"].head(5).sum(), "| best 10 days:", d["sum"].head(10).sum(), "| share of all Buys on those 10:", round(d["count"].head(10).sum() / len(b) * 100), "%")
print("days with no winner:", (d["sum"] == 0).sum())
print("average net: winners %+.2f, rest %+.2f; rest that still ended above zero: %.1f%%" % (b[b.win].net_pct.mean(), b[~b.win].net_pct.mean(), (b[~b.win].net_pct > 0).mean() * 100))
b["target_away"], b["stop_away"], b["atr_pct"] = (b.target / b.entry - 1) * 100, (1 - b.stop / b.entry) * 100, b.atr * 100
b["t_atr"] = b.target_away / b.atr_pct
b["third"] = b.groupby("opened").t_atr.transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=False))
print("\ntarget distance in daily ranges, thirds of each day:\n", b.groupby("third").agg(target_away=("target_away", "median"), won=("win", "mean"), stopped=("reason", lambda x: (x == "STOP").mean()), net=("net_pct", "mean"), n=("win", "size")).round(3).to_string())
b["s"], b["i"] = b.symbol.map(p.SI), np.searchsorted(np.array(p.days), b.opened) - 1
k = b[b.s.notna()].astype({"s": int}).copy()
for f in p.feats:
    k[f] = np.asarray(p.F[f])[k.s, k.i]
print("\nmedian of winners, median of the rest, and share of each in the top half of its day")
for f in ["target_away", "stop_away", "atr_pct", "ret_1d", "ret_5d", "ret_60d", "volume_over_20d", "dist_high_250d", "delivery_pct", "log_traded_value", "opt_pcr_oi", "unified_score", "screener_stock_score", "fundamental_score"]:
    q = k[k[f].notna()]
    top = q.groupby("opened")[f].rank(pct=True) > .5
    print(f"  {f:<22}{q[q.win][f].median():9.3f}{q[~q.win][f].median():9.3f}   {top[q.win].mean() * 100:4.0f}% {top[~q.win].mean() * 100:4.0f}%   n {q.win.sum()} / {(~q.win).sum()}")
