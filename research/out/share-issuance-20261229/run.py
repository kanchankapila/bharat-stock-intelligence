"""Runs docs/audits/2026-12-29-share-issuance-preregistration.md (AF-20261229-15), read-only.
    python run.py <price pickle of research/out/deep-history-20261221/run.py> [--coverage]   --coverage stops before any return is computed"""
import sys
import numpy as np, pandas as pd, psycopg2
sys.path.insert(0, "src/server")
from db_compat import database_url

con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=90000 -c default_transaction_read_only=on")
def sql(q):
    cur = con.cursor(); cur.execute(q); return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

# issue growth, by quarter end
k = sql("SELECT symbol, period_label, value::float8 AS cap FROM marketsmojo_financials_history WHERE line_item = 'Equity Capital' AND statement = 'standalone' AND value > 0")
k["q"] = pd.PeriodIndex(pd.to_datetime(k.period_label, format="%b%y"), freq="Q")
k = k.drop_duplicates(["symbol", "q"]); prev = k.assign(q=k.q + 4)[["symbol", "q", "cap"]].rename(columns={"cap": "cap0"}); k = k.merge(prev, on=["symbol", "q"])
b = sql("SELECT DISTINCT symbol, record_date, ratio_factor::float8 AS f FROM stock_corporate_action_history WHERE action_type = 'bonus' AND record_date >= '2011-01-01' AND ratio_factor > 0 AND ratio_factor < 1")
b["record_date"] = pd.to_datetime(b.record_date); b = b.drop_duplicates(["symbol", "record_date"])
adj = sql("SELECT symbol, ex_date, factor::float8 AS f FROM ohlcv_adjustment_factors WHERE factor > 0"); adj["ex_date"] = pd.to_datetime(adj.ex_date)
k["end"] = k.q.dt.end_time.dt.normalize(); k["start"] = (k.q - 4).dt.end_time.dt.normalize()
def between(t, col):
    m = k[["symbol", "q", "start", "end"]].merge(t, on="symbol"); return m[(m[col] > m.start) & (m[col] <= m.end)]
k = k.merge(between(b, "record_date").groupby(["symbol", "q"]).f.prod().rename("bf").reset_index(), on=["symbol", "q"], how="left")
k = k.merge(between(adj, "ex_date").groupby(["symbol", "q"]).size().rename("adjusted").reset_index(), on=["symbol", "q"], how="left")
k["g"] = k.cap / k.cap0 * k.bf.fillna(1) - 1
sizes = np.array([10, 20, 25, 100 / 3, 50, 200 / 3, 100, 200, 300, 400, 500, 900, 1000])
like = (np.abs(k.g.values[:, None] * 100 - sizes) <= .3).any(1) & (k.adjusted.fillna(0) > 0).values
print("company quarters", len(k), "| companies", k.symbol.nunique(), "| with a bonus", int(k.bf.notna().sum()), "| looks like an unrecorded bonus, dropped", int(like.sum()))
k = k[~like]; k["known"] = k.end + pd.Timedelta(days=60)

px = pd.read_pickle(sys.argv[1]); px["date"] = pd.to_datetime(px.date)
al = sql("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol")
al = al.drop_duplicates("old").set_index("old").cur; new = px.symbol.astype(str).map(al); print("price rows moved to a current symbol", int(new.notna().sum()))
px["alias"] = new.notna(); px["symbol"] = new.fillna(px.symbol.astype(str))
px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].sort_values("alias").drop_duplicates(["date", "symbol"])
P = lambda c: px.pivot(index="date", columns="symbol", values=c).astype("float32")
O, C, PC, V = P("open"), P("close"), P("pc"), P("val"); D = C.index; n = len(D)
F = adj.drop_duplicates(["symbol", "ex_date"]).pivot(index="ex_date", columns="symbol", values="f").reindex(index=D, columns=C.columns).values
o, c, pc = O.values, C.values, PC.values
with np.errstate(all="ignore"):
    better = np.abs(np.log(o / (pc * F))) < np.abs(np.log(o / pc)); pc = np.where(better, pc * F, pc); R = np.log(c / pc)
    L = pd.DataFrame(np.where(np.isnan(R), 0, R)).cumsum().values; Lprev = np.vstack([np.zeros(L.shape[1]), L[:-1]]); LO = np.log(o / pc) + Lprev
    seam = (R > np.log(1.6)) | (R < np.log(.6))
print("sessions", n, D[0].date(), D[-1].date(), "names", C.shape[1], "previous closes corrected", int(better.sum()), "one-day moves beyond the limit", int(seam.sum()))
EL = (V.rolling(20, min_periods=15).mean().values >= 5e7) & (c >= 15) & (np.cumsum(~np.isnan(R), axis=0) >= 60) & ~np.isnan(R)
V50 = V.rolling(20, min_periods=15).mean().values >= 5e8
m = D.to_period("M"); reb = [i for i in range(n - 1) if m[i] != m[i + 1]]; G = {}
kk = k.sort_values("known"); names = C.columns
for i in reb:
    t = kk[(kk.known <= D[i]) & (kk.known > D[i] - pd.Timedelta(days=200))].drop_duplicates("symbol", keep="last").set_index("symbol").g; G[i] = t.reindex(names).values
use = [(i, j) for i, j in zip(reb[:-1], reb[1:]) if pd.Timestamp("2013-06-01") <= D[i] <= pd.Timestamp("2026-10-31") and j + 1 < n]
cov = pd.DataFrame([(D[i].year, (EL[i]).sum(), (EL[i] & ~np.isnan(G[i])).sum(), (EL[i] & (G[i] >= .05)).sum(), (EL[i] & (G[i] <= -.005)).sum()) for i, _ in use], columns=["year", "eligible", "g_known", "issuers", "buybacks"])
print(cov.groupby("year").mean().round(0).astype(int).to_string())
if "--coverage" in sys.argv: sys.exit()

fin = set(sql("SELECT symbol FROM nse_stocks WHERE concat(sector, ' ', industry) ~* 'financ|bank|insur'").symbol); isfin = np.array([s in fin for s in names])
rng = np.random.default_rng(20261229); rows, last = [], {}
def turn(tag, w):
    old = last.get(tag, {}); last[tag] = w; return sum(abs(w.get(s, 0) - old.get(s, 0)) for s in set(w) | set(old))
for i, j in use:
    g = G[i]; leave = np.where(np.isnan(o[j + 1]), L[j], LO[j + 1]); r = np.expm1(leave - LO[i + 1])
    e = EL[i] & ~np.isnan(g) & ~np.isnan(o[i + 1]) & ~seam[i + 1:j + 2].any(0) & np.isfinite(r)
    if e.sum() < 10: print('no usable month', D[i].date()); continue
    lo, hi = np.percentile(r[e], [.5, 99.5]); r = np.clip(r, lo, hi) * 100; bm = r[e].mean(); row = dict(date=D[i], n=e.sum(), bm=bm)
    def grp(tag, sel, base=bm):
        ix = np.where(sel)[0]; row["n_" + tag] = len(ix); row[tag] = r[ix].mean() - base if len(ix) >= 10 else np.nan; return ix
    ix = grp("H1", e & (g >= .05)); grp("rand", np.isin(np.arange(len(g)), rng.choice(np.where(e)[0], len(ix), replace=False)))
    ib = grp("H2g", e & (g <= -.005)); row["H2"] = row["H2g"] - .25 * turn("H2", {s: 1 / len(ib) for s in ib}) if len(ib) >= 10 else np.nan
    grp("iss10", e & (g >= .10)); grp("iss20", e & (g >= .20))
    x = e & ~isfin; grp("nofin", x & (g >= .05), r[x].mean()); x = e & V50[i]; grp("rs50", x & (g >= .05), r[x].mean() if x.any() else np.nan)
    if i >= 252:
        mom = L[i - 21] - L[i - 252]; q = np.digitize(mom, np.percentile(mom[e], [100 / 3, 200 / 3])); d = []
        for z in range(3):
            a, b_ = e & (q == z) & (g >= .05), e & (q == z) & (np.abs(g) < .005)
            if a.sum() >= 3 and b_.sum() >= 3: d.append((r[a].mean() - r[b_].mean(), a.sum()))
        if d: row["mom"] = np.average([u for u, _ in d], weights=[w for _, w in d])
    rows.append(row)
z = pd.DataFrame(rows).set_index("date"); t = lambda s: s.mean() / s.std(ddof=1) * np.sqrt(len(s))
def show(name, s): s = s.dropna(); a, b_ = s[s.index < "2020"], s[s.index >= "2020"]; print(f"{name:42s} months {len(s):3d} {s.mean():+.2f}% (t {t(s):+.2f}) | to 2019 {a.mean():+.2f}% (t {t(a):+.2f}) | from 2020 {b_.mean():+.2f}% (t {t(b_):+.2f})")
print("mean names", int(z.n.mean()), "issuers", int(z.n_H1.mean()), "buybacks", round(z.n_H2g.mean(), 1), "| benchmark", round(z.bm.mean(), 2), "% a month")
show("H1 issuers minus benchmark, gross", z.H1); show("H2 buybacks minus benchmark, net", z.H2); show("random group", z.rand)
T = {"H1": -t(z.H1.dropna()), "H2": t(z.H2.dropna())}; ok = True
for h, bar in zip(sorted(T, key=T.get, reverse=True), (1.96, 1.645)):
    s = z[h].dropna() * (-1 if h == "H1" else 1); yr = (s.groupby(s.index.year).mean() > 0).mean(); ok = ok and T[h] >= bar
    p = ok and s[s.index < "2020"].mean() > 0 and s[s.index >= "2020"].mean() > 0 and yr >= .6 and abs(z["rand"].mean()) <= .15
    print(h, "LOW-DATA" if len(s) < 20 else "PASS" if p else "FAIL", f"(t {T[h]:+.2f}, bar {bar}; right sign in {yr:.0%} of years)")
print("descriptive:"); show("  H1 at 10%", z.iss10); show("  H1 at 20%", z.iss20); show("  H1 without financials", z.nofin); show("  H1 at Rs 50 crore", z.rs50)
show("  issuers minus non-issuers, same momentum", z.mom); show("  buybacks before costs", z.H2g); print((z.H1.groupby(z.index.year).mean()).round(2).to_dict())
