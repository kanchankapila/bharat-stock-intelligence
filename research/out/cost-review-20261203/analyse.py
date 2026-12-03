"""Cost review: live spreads/impact by tier vs the repo slippage model; does a fixed '>2% over Nifty in 5d' label pick volatility?"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server"))
import indian_market_costs as m
from db_compat import connect

rows = [json.loads(l) for l in open(HERE / "live_depth.jsonl", encoding="utf-8")]
d = pd.DataFrame(rows)
def impact(r, notional):
    """Buy `notional` rupees by walking the ask, sell by walking the bid; round trip vs mid, in bps. NaN if 5 levels run out."""
    mid = (r.bid_price_1 + r.ask_price_1) / 2
    out = 0.0
    for side in ("ask", "bid"):
        left, cost = notional, 0.0
        for i in range(1, 6):
            p, q = r[f"{side}_price_{i}"], r[f"{side}_qty_{i}"]
            if not (p and q) or p != p or q != q: break
            take = min(left, p * q); cost += take * abs(p - mid) / mid; left -= take
            if left <= 0: break
        if left > 0: return np.nan
        out += cost / notional
    return out * 1e4
d = d[d.bid_price_1.notna() & d.ask_price_1.notna()]
d["spread_bps"] = (d.ask_price_1 - d.bid_price_1) / ((d.ask_price_1 + d.bid_price_1) / 2) * 1e4
for n in (1e5, 1e6):
    d[f"rt_{int(n/1e5)}L"] = d.apply(lambda r: impact(r, n), axis=1)
order = ["F&O", "non-F&O ADT >= Rs50cr", "non-F&O Rs10-50cr", "non-F&O Rs1-10cr", "non-F&O < Rs1cr"]
print("LIVE BOOKS 14:46-14:50 IST, round trip vs mid (bps). NaN = top five levels too thin")
for t in order:
    g = d[d.tier == t]
    def med(c): return f"{g[c].median():6.1f}"
    def p90(c): return f"{g[c].quantile(0.9):6.1f}"
    print(f"{t:24s} n={len(g):3d} spread med {med('spread_bps')} p90 {p90('spread_bps')} | Rs1L rt med {med('rt_1L')} p90 {p90('rt_1L')} "
          f"thin {int(g.rt_1L.isna().sum())} | Rs10L rt med {med('rt_10L')} thin {int(g.rt_10L.isna().sum())} | ADT med {g.adt_cr.median():.1f}cr")
print("\nREPO MODEL round-trip slippage (bps) by its market-cap tier, 1% participation:")
for cap, name in ((50000, "largecap"), (8000, "midcap"), (2000, "smallcap"), (500, "microcap")):
    s = m.round_trip_cost_bps(trade_type="delivery", market_cap_cr=cap) - m.round_trip_cost_bps(trade_type="delivery", market_cap_cr=cap, include_slippage=False)
    print(f"  {name:9s} {s*1e4:5.1f}")
d.to_csv(HERE / "live_depth_scored.csv", index=False)

c = connect(); c.execute("SET default_transaction_read_only = on"); c.execute("SET statement_timeout = '120s'")
px = pd.DataFrame([dict(r) for r in c.execute(
    "SELECT symbol, date, close, volume FROM stock_ohlcv WHERE date >= '2024-11-01' AND COALESCE(is_suspect,0)=0").fetchall()])
px["date"] = pd.to_datetime(px.date); px[["close", "volume"]] = px[["close", "volume"]].astype(float)
C = px.pivot(index="date", columns="symbol", values="close")
V = px.pivot(index="date", columns="symbol", values="volume")
nifty = C["NIFTY50"]; C = C.drop(columns=[x for x in C if not x.isupper() or x.startswith("NIFTY")], errors="ignore")
sessions = C.index[C.notna().sum(axis=1) >= 1000]
C, V = C.loc[sessions], V.reindex(index=sessions, columns=C.columns)
ret = C.pct_change(fill_method=None)
vol20 = ret.rolling(20, min_periods=15).std()
adt = (C * V).rolling(20, min_periods=15).median() / 1e7
fwd = C.shift(-5) / C - 1
nfwd = nifty.reindex(sessions).shift(-5) / nifty.reindex(sessions) - 1
ex = fwd.sub(nfwd, axis=0)
dates = sessions[30:-5][::5]
recs = []
for dt in dates:
    ok = (adt.loc[dt] >= 10) & (C.loc[dt] >= 20) & vol20.loc[dt].notna() & ex.loc[dt].notna()
    if ok.sum() < 200: continue
    v = vol20.loc[dt][ok]; e = ex.loc[dt][ok]
    q = pd.qcut(v.rank(method="first"), 5, labels=False) + 1
    recs.append(pd.DataFrame({"q": q, "up": (e > 0.02).astype(float), "down": (e < -0.02).astype(float), "ex": e}))
r = pd.concat(recs)
print(f"\nLABEL TEST: '>2% over NIFTY in 5 sessions', ADT >= Rs10cr, price >= 20, {len(dates)} dates every 5 sessions "
      f"{dates.min().date()}..{dates.max().date()}, {len(r)} stock-dates")
t = r.groupby("q").agg(label_rate=("up", "mean"), down2_rate=("down", "mean"), mean_excess=("ex", "mean"), n=("up", "size"))
print(t.round(4).to_string())
print(f"share of all positive labels from the most volatile fifth: {r[r.q==5].up.sum()/r.up.sum():.1%}; least volatile fifth: {r[r.q==1].up.sum()/r.up.sum():.1%}")
