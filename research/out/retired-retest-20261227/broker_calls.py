"""Test 4 of docs/audits/2026-12-27-retired-models-retest-preregistration.md. Read-only."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "src/server")
from db_compat import read_df
H = 20
px = read_df("SELECT symbol, date::date::text AS date, open, close, volume FROM stock_ohlcv WHERE date >= '2026-02-15' "
             "AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0")
cal = sorted(px.groupby("date").symbol.nunique().loc[lambda s: s > 1000].index)
O, C, V = (px[px.date.isin(cal)].pivot_table(index="date", columns="symbol", values=v, aggfunc="last").astype(float).reindex(cal) for v in ("open", "close", "volume"))
adt = (C * V / 1e7).rolling(20, min_periods=15).mean().shift(1)
ret = ((C.shift(-(H - 1)) / O - 1) * 100).where(adt >= 5)   # entry open of day t, close 20 sessions in
ret = ret.where(ret.abs() < 100)
exc = ret.sub(ret.mean(axis=1), axis=0)
c = read_df("SELECT DISTINCT scid, target, entry_date FROM mc_broker_reco WHERE recommend_flag='BUY'")
m = read_df("SELECT symbol, mcsymbol FROM nse_stocks WHERE mcsymbol IS NOT NULL")
m = m[~m.mcsymbol.duplicated(keep=False)]
n0 = len(c)
c = c.merge(m, left_on="scid", right_on="mcsymbol"); n1 = len(c)
idx = np.searchsorted(cal, c.entry_date.str[:10].values, side="right")
c = c[idx < len(cal)].assign(day=[cal[i] for i in idx[idx < len(cal)]])
c["x"] = [exc.at[d, s] if s in exc.columns else np.nan for d, s in zip(c.day, c.symbol)]
g = c.dropna(subset=["x"])
wk = g.groupby(pd.to_datetime(g.day).dt.to_period("W")).x.mean()
def t(x, L=4):
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    v = e @ e / n + 2 * sum((1 - k / (L + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, min(L, n - 1) + 1))
    return round(float(x.mean() / np.sqrt(v / n)), 2)
h = len(wk) // 2
sess = len([d for d in cal if g.day.min() <= d <= g.day.max()])
r = dict(calls=n0, matched=n1, graded=len(g), weeks=len(wk), independent=round(sess / H, 1), gross_weekly=round(wk.mean(), 2), t_gross=t(wk),
         net_weekly=round(wk.mean() - .5, 2), t_net=t(wk - .5), halves_gross=[round(wk[:h].mean(), 2), round(wk[h:].mean(), 2)],
         per_call_gross=round(g.x.mean(), 2), median_call=round(g.x.median(), 2), first=g.day.min(), last=g.day.max())
Path("research/out/retired-retest-20261227/broker_calls.json").write_text(json.dumps(r, indent=1)); print(json.dumps(r))
