"""Runs docs/audits/2026-12-29-ipo-lockin-and-combination-preregistration.md (AF-20261229-18), read-only.
    python run.py <price pickle of research/out/deep-history-20261221/run.py> [--coverage]   --coverage stops before any return is computed"""
import sys
import numpy as np, pandas as pd, psycopg2
sys.path.insert(0, "src/server")
from db_compat import database_url

con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=90000 -c default_transaction_read_only=on")
def sql(q):
    cur = con.cursor(); cur.execute(q); return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

# prices: the same preparation as research/out/share-issuance-20261229/run.py
adj = sql("SELECT symbol, ex_date, factor::float8 AS f FROM ohlcv_adjustment_factors WHERE factor > 0"); adj["ex_date"] = pd.to_datetime(adj.ex_date)
px = pd.read_pickle(sys.argv[1]); px["date"] = pd.to_datetime(px.date)
al = sql("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol")
al = al.drop_duplicates("old").set_index("old").cur; new = px.symbol.astype(str).map(al)
px["alias"] = new.notna(); px["symbol"] = new.fillna(px.symbol.astype(str))
px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].sort_values("alias").drop_duplicates(["date", "symbol"])
P = lambda c: px.pivot(index="date", columns="symbol", values=c).astype("float32")
O, C, PC, V = P("open"), P("close"), P("pc"), P("val"); D = C.index; n = len(D); names = C.columns; col = {s: i for i, s in enumerate(names)}
F = adj.drop_duplicates(["symbol", "ex_date"]).pivot(index="ex_date", columns="symbol", values="f").reindex(index=D, columns=names).values
o, c, pc = O.values, C.values, PC.values
with np.errstate(all="ignore"):
    better = np.abs(np.log(o / (pc * F))) < np.abs(np.log(o / pc)); pc = np.where(better, pc * F, pc); R = np.log(c / pc)
    L = pd.DataFrame(np.where(np.isnan(R), 0, R)).cumsum().values; LO = np.log(o / pc) + np.vstack([np.zeros(L.shape[1]), L[:-1]])
    seam = (R > np.log(1.6)) | (R < np.log(.6))
adv = V.rolling(20, min_periods=15).mean().values; EL = (adv >= 5e7) & (c >= 15) & (np.cumsum(~np.isnan(R), axis=0) >= 60) & ~np.isnan(R)
def ret(a, b, ok):   # open of session a to open of session b, percent; NaN where not tradable or a break in the price series
    r = np.expm1(np.where(np.isnan(o[b]), L[b - 1], LO[b]) - LO[a]) * 100
    return np.where(ok & ~np.isnan(o[a]) & ~seam[a:b + 1].any(0) & np.isfinite(r), r, np.nan)

# new listings
ld = sql("SELECT symbol, listing_date FROM nse_stocks WHERE listing_date >= '2011-01-01'"); ld["listing_date"] = pd.to_datetime(ld.listing_date)
first = px.groupby("symbol").date.min(); ld["first"] = ld.symbol.map(first); ld = ld[(ld["first"] - ld.listing_date).dt.days.abs() <= 7]
v = V.values; ev = []
for s, d0 in zip(ld.symbol, ld["first"]):
    j = col[s]; i0 = D.get_loc(d0)
    for tag, days in (("H1", 23), ("H2", 83)):
        if tag == "H2" and d0 < pd.Timestamp("2022-04-15"): continue
        a = D.searchsorted(d0 + pd.Timedelta(days=days))
        if a + 29 >= n: continue
        w = v[i0:a, j]; w = w[~np.isnan(w)]
        if len(w) >= 10 and w.mean() >= 5e7 and c[a - 1, j] >= 15: ev.append((tag, s, j, a, w.mean() >= 5e8))
ev = pd.DataFrame(ev, columns=["tag", "symbol", "j", "a", "big"]); ev["year"] = D[ev.a].year

# profit growth, by the date it is taken as known
q = sql("SELECT symbol, period_label, line_item, value::float8 AS v FROM marketsmojo_financials_history WHERE statement = 'standalone' AND line_item IN ('Net Profit', 'Total Operating income')")
q["q"] = pd.PeriodIndex(pd.to_datetime(q.period_label, format="%b%y"), freq="Q"); q = q.pivot_table(index=["symbol", "q"], columns="line_item", values="v", aggfunc="first").reset_index()
q.columns = ["symbol", "q", "np", "sales"]; q = q.merge(q.assign(q=q.q + 4).rename(columns={"np": "np0", "sales": "sales0"}), on=["symbol", "q"]); q = q[q.sales0 > 0]
q["g"] = (q.np - q.np0) / q.sales0; q["known"] = q.q.dt.end_time.dt.normalize() + pd.Timedelta(days=60); q = q.dropna(subset=["g"]).sort_values("known")
m = D.to_period("M"); reb = [i for i in range(n - 1) if m[i] != m[i + 1]]
use = [(i, k) for i, k in zip(reb[:-1], reb[1:]) if pd.Timestamp("2013-05-31") <= D[i] and k + 1 < n]; S = {}
for i, _ in use:
    g = q[(q.known <= D[i]) & (q.known > D[i] - pd.Timedelta(days=200))].drop_duplicates("symbol", keep="last").set_index("symbol").g.reindex(names).values
    with np.errstate(all="ignore"): x = dict(momentum=L[i - 21] - L[i - 252], growth=g, lowvol=-np.nanstd(R[i - 125:i + 1], axis=0, ddof=1))
    e = EL[i] & (np.cumsum(~np.isnan(R[i - 252:i + 1]), axis=0)[-1] >= 240) & np.all([np.isfinite(z) for z in x.values()], axis=0)
    k = {t: pd.Series(np.where(e, z, np.nan)).rank(pct=True).values for t, z in x.items()}; k["all three"] = np.mean([k[t] for t in x], axis=0); S[i] = (e, {t: pd.Series(z).rank(pct=True).values for t, z in k.items()})
print("sessions", n, D[0].date(), D[-1].date(), "| listings matched", len(ld), "| events by year"); print(ev.groupby(["tag", "year"]).size().unstack(0).fillna(0).astype(int).T.to_string())
print("stocks a month with all three parts:", pd.Series({D[i].year: S[i][0].sum() for i, _ in use}).to_dict())
if "--coverage" in sys.argv: sys.exit()

t = lambda s: s.mean() / s.std(ddof=1) * np.sqrt(len(s))
def show(name, s, cut="2020"):
    a, b = s[s.index < cut], s[s.index >= cut]; print(f"{name:40s} months {len(s):3d} {s.mean():+.2f}% (t {t(s):+.2f}) | first part {a.mean():+.2f}% (t {t(a):+.2f}) | second {b.mean():+.2f}% (t {t(b):+.2f}) | right sign in years: + {(s.groupby(s.index.year).mean() > 0).mean():.0%}")
def event(x, start, length, cost=0.0):
    out = []
    for j, a in zip(x.j, x.a):
        a, b = a + start, a + start + length; ok = EL[a - 1].copy(); mean = np.nanmean(ret(a, b, ok)); ok[j] = True; r = ret(a, b, ok)[j]; out.append((D[a].to_period("M").to_timestamp(), r - mean - cost))
    z = pd.DataFrame(out, columns=["m", "r"]).dropna(); lo, hi = np.percentile(z.r, [.5, 99.5]); z["r"] = z.r.clip(lo, hi); g = z.groupby("m").r; print("   events", len(z), "median", round(z.r.median(), 2)); return g.mean()[g.size() >= 3]
h1, h2 = ev[ev.tag == "H1"], ev[ev.tag == "H2"]; Z = {"H1": event(h1, 0, 8), "H2": event(h2, 0, 8), "H3": event(h1, 8, 20, .5)}
def book(tag):
    held, w0, out = set(), {}, []
    for i, k in use:
        e, r_ = S[i]; rk = r_[tag]; r = ret(i + 1, k + 1, e); f = np.isfinite(r); bm = r[f].mean()
        held = {j for j in range(len(rk)) if e[j] and f[j] and (rk[j] > .8 or (j in held and rk[j] > .6))}
        w = {j: 1 / len(held) for j in held}; trade = sum(abs(w.get(j, 0) - w0.get(j, 0)) for j in set(w) | set(w0)); w0 = w
        out.append((D[i], np.mean([r[j] for j in held]) - .25 * trade, bm, len(held), trade / 2))
    return pd.DataFrame(out, columns=["date", "net", "bm", "n", "turnover"]).set_index("date")
B = {tag: book(tag) for tag in ("all three", "momentum", "growth", "lowvol")}; Z["H4"] = B["all three"].net - B["all three"].bm
sign = dict(H1=-1, H2=-1, H3=1, H4=1); T = {h: t(z) * sign[h] for h, z in Z.items()}; ok = True; best = max(B[x].net.mean() for x in ("momentum", "growth", "lowvol"))
for h, bar in zip(sorted(T, key=T.get, reverse=True), (2.50, 2.39, 2.24, 1.96)):
    z = Z[h]; cut = "2024-06" if h == "H2" else "2020"; show(h, z, cut); s = z * sign[h]; ok = ok and T[h] >= bar
    p = ok and s[s.index < cut].mean() > 0 and s[s.index >= cut].mean() > 0 and (s.groupby(s.index.year).mean() > 0).mean() >= .6 and (h != "H4" or B["all three"].net.mean() > best)
    print("  ", h, "LOW-DATA" if len(z) < 20 else "PASS" if p else "FAIL", f"(t in the expected direction {T[h]:+.2f}, bar {bar})")
print("descriptive:"); show("H1 at Rs 50 crore", event(h1[h1.big], 0, 8))
def line(name, s): g = (1 + s / 100).cumprod(); print(f"{name:40s} {(g.iloc[-1] ** (12 / len(s)) - 1) * 100:+.1f}% a year, worst fall {(g / g.cummax() - 1).min() * 100:.0f}%, months up {(s > 0).mean():.0%}")
line("average eligible stock, before costs", B["all three"].bm)
for tag, b in B.items(): line(tag + ", net", b.net); show("   less the average", b.net - b.bm); print("    stocks", int(b.n.mean()), "changed a month", f"{b.turnover.mean():.0%}")
print((Z["H4"].groupby(Z["H4"].index.year).mean()).round(2).to_dict())
