"""How small an edge could a monthly or quarterly long-only test prove on 2013-2026, names of Rs 5 crore a day or more? Read-only (AF-20261230-26).
    python run.py <price pickle of research/out/deep-history-20261221/run.py>
Uses random books and three factors already graded in AF-20261229-18 (similar construction: here returns are clipped, a year of history is needed and funds
are left out). No untested idea is graded here."""
import glob, io, os, sys, zipfile
import numpy as np, pandas as pd, psycopg2
from scipy import stats
sys.path.insert(0, "src/server")
from db_compat import database_url
con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=60000 -c default_transaction_read_only=on")
def sql(q):
    cur = con.cursor(); cur.execute(q); return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

# prices: same preparation as research/out/edge-tests-20261229/run.py
adj = sql("SELECT symbol, ex_date, factor::float8 AS f FROM ohlcv_adjustment_factors WHERE factor > 0"); adj["ex_date"] = pd.to_datetime(adj.ex_date)
px = pd.read_pickle(sys.argv[1]); px["date"] = pd.to_datetime(px.date)
al = sql("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol")
al = al.drop_duplicates("old").set_index("old").cur; new = px.symbol.astype(str).map(al)
first = {}   # ISIN of every symbol, from one exchange file a month
for f in sorted(glob.glob("C:/Users/amitk/nse-bhav-archive/20*.zip")): first.setdefault(os.path.basename(f)[:7], f)
isin = {}
for f in first.values():
    z = zipfile.ZipFile(f); t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); t.columns = t.columns.str.strip(); a, b = ("SYMBOL", "ISIN") if "SYMBOL" in t else ("TckrSymb", "ISIN")
    if b in t: isin.update(zip(t[a].astype(str).str.strip(), t[b].astype(str).str.strip()))
# the archive's ISINs stop in 2020: a later symbol with none and not in our stock list is a newer fund, except these companies (list read by hand with --names)
OLD_NAMES = set("ACLGATI ACRYSIL AHL AMIORG BARBEQUE DIL GLS HEUBACHIND IWEL MFL SATINDLTD UDAICEMENT ZOMATO".split()); known = set(sql("SELECT symbol FROM nse_stocks").symbol) | set(isin) | OLD_NAMES
funds = {s for s, i in isin.items() if i.startswith("INF")} | (set(px.symbol.astype(str)) - known); px = px[~px.symbol.astype(str).isin(funds)]; new = new.reindex(px.index)
print("months with an ISIN file", len(first), "| funds left out", len(funds))
px["alias"] = new.notna(); px["symbol"] = new.fillna(px.symbol.astype(str))
px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].sort_values("alias").drop_duplicates(["date", "symbol"])
P = lambda c: px.pivot(index="date", columns="symbol", values=c).astype("float32")
O, C, PC, V = P("open"), P("close"), P("pc"), P("val"); D = C.index; n = len(D); names = C.columns
F = adj.drop_duplicates(["symbol", "ex_date"]).pivot(index="ex_date", columns="symbol", values="f").reindex(index=D, columns=names).values
o, c, pc = O.values, C.values, PC.values
with np.errstate(all="ignore"):
    better = np.abs(np.log(o / (pc * F))) < np.abs(np.log(o / pc)); pc = np.where(better, pc * F, pc); R = np.log(c / pc)
    L = pd.DataFrame(np.where(np.isnan(R), 0, R)).cumsum().values; LO = np.log(o / pc) + np.vstack([np.zeros(L.shape[1]), L[:-1]])
    seam = (R > np.log(1.6)) | (R < np.log(.6))
adv = V.rolling(20, min_periods=15).mean().values; EL = (adv >= 5e7) & (c >= 15) & (np.cumsum(~np.isnan(R), axis=0) >= 252) & ~np.isnan(R)
def ret(a, b, ok):
    r = np.expm1(np.where(np.isnan(o[b]), L[b - 1], LO[b]) - LO[a]) * 100
    return np.where(ok & ~np.isnan(o[a]) & ~seam[a:b + 1].any(0) & np.isfinite(r), r, np.nan)
m = D.to_period("M"); reb = [i for i in range(n - 1) if m[i] != m[i + 1] and D[i] >= pd.Timestamp("2013-05-31")]

ns = sql("SELECT symbol, core_universe, coalesce(mcsymbol, '') <> '' AS has_mc FROM nse_stocks"); listed, served, mc = set(ns.symbol), set(ns[ns.core_universe].symbol), set(ns[ns.has_mc].symbol)
ever = {names[j] for i in reb for j in np.where(EL[i])[0]}
print("sessions", n, D[0].date(), D[-1].date(), "| eligible names a month by year", pd.Series([EL[i].sum() for i in reb], index=[D[i].year for i in reb]).groupby(level=0).mean().round().astype(int).to_dict())
print("names eligible at least once since 2013-06:", len(ever), "| not in today's stock list:", len(ever - listed), "| in today's served list:", len(ever & served), "| listed and with a MoneyControl code:", len(ever & mc))
today = set(sql("SELECT isin FROM nse_stocks WHERE isin IS NOT NULL")["isin"]); away = ever - listed
same = {s for s in away if isin.get(s) in today}; nokey = {s for s in away if s not in isin}; listed |= same
print("of the names not in today's list:", len(same), "are an old symbol of a listed company,", len(nokey), "have no ISIN,", len(away - same - nokey), "are companies merged away, failed or under a code we cannot match")
if "--names" in sys.argv: print("no ISIN:", sorted(nokey)); print("gone:", sorted(away - same - nokey)); sys.exit()
gone = pd.Series([np.mean([names[j] not in listed for j in np.where(EL[i])[0]]) for i in reb], index=[D[i].year for i in reb]).groupby(level=0).mean()
print("share of eligible names not in today's list, % by year:", (gone * 100).round().astype(int).to_dict())

# profit growth, known 60 days after the quarter ends (as in AF-20261229-18)
q = sql("SELECT symbol, period_label, line_item, value::float8 AS v FROM marketsmojo_financials_history WHERE statement = 'standalone' AND line_item IN ('Net Profit', 'Total Operating income')")
q["q"] = pd.PeriodIndex(pd.to_datetime(q.period_label, format="%b%y"), freq="Q"); q = q.pivot_table(index=["symbol", "q"], columns="line_item", values="v", aggfunc="first").reset_index()
q.columns = ["symbol", "q", "np", "sales"]; q = q.merge(q.assign(q=q.q + 4).rename(columns={"np": "np0", "sales": "sales0"}), on=["symbol", "q"]); q = q[q.sales0 > 0]
q["g"] = (q.np - q.np0) / q.sales0; q["known"] = q.q.dt.end_time.dt.normalize() + pd.Timedelta(days=60); q = q.dropna(subset=["g"]).sort_values("known")
def score(tag, i, rnd):
    if tag == "momentum": x = L[i - 21] - L[i - 252]
    elif tag == "lowvol": x = -np.nanstd(R[i - 125:i + 1], axis=0, ddof=1)
    elif tag == "growth": x = q[(q.known <= D[i]) & (q.known > D[i] - pd.Timedelta(days=200))].drop_duplicates("symbol", keep="last").set_index("symbol").g.reindex(names).values
    else: x = rnd
    return pd.Series(np.where(EL[i] & np.isfinite(x), x, np.nan)).rank(pct=True).values
def book(tag, step, seed=0, cost=.25):
    """Top fifth, kept while in the top two fifths, equal weights, next open; excess over the equal-weight eligible average, net of cost."""
    rng = np.random.default_rng(seed); s = rng.normal(size=len(names)); held, w0, out = set(), {}, []; pts = reb[::step]
    for i, k in zip(pts[:-1], pts[1:]):
        if k + 1 >= n: break
        s = np.sqrt(.8 ** (step / 12)) * s + np.sqrt(1 - .8 ** (step / 12)) * rng.normal(size=len(names))   # slow score, like a yearly statement
        rk = score(tag, i, s); r = ret(i + 1, k + 1, EL[i]); f = np.isfinite(r) & np.isfinite(rk)
        if f.sum() < 25: continue
        lo, hi = np.percentile(r[f], [.5, 99.5]); r = np.clip(r, lo, hi)
        held = {j for j in np.where(f)[0] if rk[j] > .8 or (j in held and rk[j] > .6)}
        w = {j: 1 / len(held) for j in held}; tr = sum(abs(w.get(j, 0) - w0.get(j, 0)) for j in set(w) | set(w0)); w0 = w
        out.append((D[i], np.mean([r[j] for j in held]) - r[f].mean() - cost * tr, tr / 2, f.sum()))
    z = pd.DataFrame(out, columns=["d", "x", "tr", "names"]).set_index("d"); return z
def need(sd, N, bar_p, power=.8):   # smallest true mean found with this power; bar_p one-sided
    crit = stats.t.ppf(1 - bar_p, N - 1); g = np.linspace(0, 12, 2401); pw = stats.nct.sf(crit, N - 1, g); return g[np.argmax(pw >= power)] * sd / np.sqrt(N)
def chance(mu, sd, N, bar_p): return stats.nct.sf(stats.t.ppf(1 - bar_p, N - 1), N - 1, mu / sd * np.sqrt(N))
def years(mu_year, sd): return ((1.645 + .84) * sd / (mu_year / 12)) ** 2 / 12   # forward monthly test, one-sided 5%, found 8 times in 10
P196, P3 = stats.norm.sf(1.96), stats.norm.sf(3.0)
print("\nprovable edge = smallest true excess a year found 8 times in 10; chance = odds that a true +2% / +4% a year is found")
for step, lab in ((1, "monthly"), (3, "quarterly"), (12, "yearly")):
    sims = [book("random", step, seed, cost=0) for seed in range(20 if step == 1 else 40)]
    ts = [s.x.mean() / s.x.std(ddof=1) * np.sqrt(len(s)) for s in sims]
    print(f"\n{lab}: random books, mean excess {np.mean([s.x.mean() for s in sims]):+.3f}% a period, spread of their t {np.std(ts):.2f} (should be near 0 and 1)")
    rows = [("random (the floor)", np.mean([s.x.std(ddof=1) for s in sims]), len(sims[0]), np.mean([s.tr.mean() for s in sims]))]
    for tag in ("growth", "momentum", "lowvol"):
        b = book(tag, step); rows.append((tag, b.x.std(ddof=1), len(b), b.tr.mean()))
        if step == 1: b21 = b[b.index >= "2021-01-01"]; rows.append((tag + ", from 2021 only", b21.x.std(ddof=1), len(b21), b21.tr.mean()))
    for tag, sd, N, tr in rows:
        y = 12 / step; print(f"  {tag:26s} periods {N:3d} noise {sd:5.2f}% a period, turnover {tr:4.0%} | provable at t 1.96: {need(sd, N, P196) * y:5.1f}% a year, at t 3: {need(sd, N, P3) * y:5.1f}%"
              f" | chance at t 1.96: {chance(2 / y, sd, N, P196):4.0%} / {chance(4 / y, sd, N, P196):4.0%}, at t 3: {chance(2 / y, sd, N, P3):4.0%} / {chance(4 / y, sd, N, P3):4.0%}")
    if step == 1:
        g = book("growth", 1); early, late = g[g.index < "2021"], g[g.index >= "2021"]; lo = late.x.std(ddof=1)
        print(f"  growth noise to 2020 {early.x.std(ddof=1):.2f}% with {early.names.mean():.0f} names a month, from 2021 {lo:.2f}% with {late.names.mean():.0f}; names by year", g.names.groupby(g.index.year).mean().round().astype(int).to_dict())
        print(f"  162 months at the 2021+ noise of growth: provable at t 1.96 {need(lo, 162, P196) * 12:.1f}% a year, at t 3 {need(lo, 162, P3) * 12:.1f}%; chance for +2% / +4% at t 1.96 {chance(2 / 12, lo, 162, P196):.0%} / {chance(4 / 12, lo, 162, P196):.0%}, at t 3 {chance(2 / 12, lo, 162, P3):.0%} / {chance(4 / 12, lo, 162, P3):.0%}")
        for lab2, sd, N in (("full-period noise", rows[1][1], rows[1][2]), ("2021+ noise, 162 months", lo, 162)):
            mix = [.6 * b + .3 * chance(2 / 12, sd, N, b) + .1 * chance(4 / 12, sd, N, b) for b in (P196, P3)]; print(f"  overall chance of a pass if 60% no gain, 30% +2%, 10% +4% ({lab2}): t 1.96 {mix[0]:.0%}, t 3 {mix[1]:.1%}")
        for lab2, sd in (("a random list", rows[0][1]), ("growth, full period", rows[1][1]), ("growth, from 2021", lo)): print(f"  a forward check of a true +2% / +4% / +6% a year, noise of {lab2}: {years(2, sd):.0f} / {years(4, sd):.0f} / {years(6, sd):.0f} years")
