"""Slippage as the ranker computes it (Rs10L notional vs 20-day turnover, ATR/price as vol, no market cap)
against the live books captured at 14:46-14:50. One-way bps. Read-only."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server"))
import indian_market_costs as m
from db_compat import connect
d = pd.read_csv(HERE / "live_depth_scored.csv")
c = connect(); c.execute("SET default_transaction_read_only = on")
syms = tuple(d.symbol)
px = pd.DataFrame([dict(r) for r in c.execute(
    f"SELECT symbol, date, high, low, close, volume FROM stock_ohlcv WHERE symbol IN ({','.join('?'*len(syms))}) "
    "AND date >= CURRENT_DATE - 45 AND COALESCE(is_suspect,0)=0 ORDER BY symbol, date", syms).fetchall()])
for k in ("high", "low", "close", "volume"): px[k] = px[k].astype(float)
px["date"] = pd.to_datetime(px.date)
def inputs(g):
    g = g.sort_values("date")
    adt = (g.close * g.volume)[g.date >= pd.Timestamp.today().normalize() - pd.Timedelta(days=20)].mean()
    tr = pd.concat([g.high - g.low, (g.high - g.close.shift()).abs(), (g.low - g.close.shift()).abs()], axis=1).max(axis=1)
    return pd.Series({"adt_avg": adt, "vol_pct": tr.tail(14).mean() / g.close.iloc[-1] * 100})
inp = px.groupby("symbol").apply(inputs, include_groups=False)
d = d.join(inp, on="symbol")
d["model_1w"] = [m.estimate_slippage_bps(m.participation_from_adt(a, 1e6), None, v) * 1e4 for a, v in zip(d.adt_avg, d.vol_pct)]
d["half_spread"] = d.spread_bps / 2
d["live_1L_1w"] = d.rt_1L / 2
d["live_10L_1w"] = d.rt_10L / 2
order = ["F&O", "non-F&O ADT >= Rs50cr", "non-F&O Rs10-50cr", "non-F&O Rs1-10cr", "non-F&O < Rs1cr"]
print("one-way bps, medians (live columns only over names whose top 5 levels could fill)")
for t in order:
    g = d[d.tier == t]
    below = (g.model_1w < g.half_spread).mean()
    print(f"{t:24s} model {g.model_1w.median():6.1f} | half-spread {g.half_spread.median():6.1f} (p75 {g.half_spread.quantile(.75):5.1f}) "
          f"| live Rs1L {g.live_1L_1w.median():6.1f} | live Rs10L {g.live_10L_1w.median():6.1f} | model below half-spread {below:.0%}")
d.to_csv(HERE / "model_vs_live.csv", index=False)
