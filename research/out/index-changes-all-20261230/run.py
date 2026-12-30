"""Second index-change test; rules and results in docs/audits/2026-12-30-other-indices-and-all-data-results.md. Read-only. From the repo root:
    python run.py <events_all.pkl> <px.pkl> <shares.pkl> <first test's run.py> [--coverage | --placebo [planted %]]
--coverage: counts and balance only. --placebo: random stocks in place of the real ones through the whole path."""
import re, sys, glob, os, warnings; warnings.filterwarnings("ignore")
A = sys.argv; SH = A[3]
src = open(A[4], encoding="utf8").read(); sys.argv = A[:3]
exec(src[:src.index("# events: one row")])   # prices, traded value, eligibility, bands: as in the first test
from sklearn.ensemble import HistGradientBoostingRegressor
COV, PLACEBO = "--coverage" in A, "--placebo" in A; PLANT = float(A[-1]) if PLACEBO and A[-1] != "--placebo" else 0.0; DRAWS = 100   # after the exec: the first test's code sets these names too
def sql(q): return pd.read_sql(q, con)
mean_of = lambda M: np.nansum(np.where(EL, M, 0), 1) / np.maximum((EL & np.isfinite(M)).sum(1), 1)
back = lambda k: L - np.vstack([np.full((k, L.shape[1]), np.nan), L[:-k]])
day = np.expm1(R); prior = np.vstack([np.zeros((1, EL.shape[1]), bool), EL[:-1]]); mkt = np.nansum(np.where(prior, day, 0), 1) / np.maximum((prior & np.isfinite(day)).sum(1), 1)
sec = sql("SELECT symbol, sector FROM nse_stocks WHERE sector <> 'Unknown'").set_index("symbol").sector.reindex(names); sid = pd.factorize(sec)[0]
def by_sector(M, m): return np.array([np.nanmean(M[m & (sid == k)]) if k >= 0 and (m & (sid == k)).sum() >= 10 else np.nan for k in range(sid.max() + 1)] + [np.nan])[sid]

# events
BROAD = r"NIFTY (50|NEXT 50|100|200|500|MIDCAP (50|100|150)|SMALLCAP (50|100|250))"
DROP = r"SME|REIT|SHARIAH|AHIMSA|ESG|RENAMED|NO CHANGE|INDICESCOM|TOTAL MARKET$|MICROCAP|MIDSMALLCAP 400$|LARGEMIDCAP|SMALLCAP 500$|NEXT 100|NIFTY 1000|FPI 150|EQUAL WEIGHT|LIQUID|LIX|SELECT$|GROUP|WAVES"
STRAT = r"ALPHA|BETA|VOLATILITY|QUALITY|VALUE|NV20|NI15|MOMENTUM|DIVIDEND|GROWTH (SECTORS|50)|MULTIFACTOR"
ev = pd.read_pickle(A[1]); ev = ev[ev.sym.isin(col)].copy(); fam = lambda i: "broad" if re.fullmatch(BROAD, i) else "drop" if re.search(DROP, i) else "strategy" if re.search(STRAT, i) else "sector"
ev["fam"] = ev["index"].map(fam); ev = ev[ev.fam != "drop"]; big = {"NIFTY 50", "NIFTY 100", "NIFTY NEXT 50"}; rows = []
for (ann, sym), z in ev.groupby(["ann", "sym"]):
    b = z[z.fam == "broad"]; i, x = set(b["index"][b.side == "in"]), set(b["index"][b.side == "out"])
    if len(b): rows.append((ann, b.effective.min(), sym, "broad in" if "NIFTY 50" in i or (i & big and not x & big) or ("NIFTY 500" in i and not x & big) else "broad other", len(i))); continue
    for f, y in z.groupby("fam"):
        if y.side.nunique() == 1: rows.append((ann, y.effective.min(), sym, f + " " + y.side.iloc[0], len(y)))
g = pd.DataFrame(rows, columns="ann effective sym grp count".split()); g["d"] = D.searchsorted(pd.to_datetime(g.ann), side="right") - 1; g["b"] = D.searchsorted(pd.to_datetime(g.effective)); g["a"] = g.d + 1; g["j"] = g.sym.map(col); g["len"] = g.b - g.a; g["month"] = g.ann.str[:7]
def why(r): return "effective after the last price" if r.b >= n else "under 2 sessions" if r.len < 2 else "removal under 5 sessions' notice" if r.grp.endswith("out") and r.len < 5 else "thin or new" if not EL[r.d, r.j] else "no trade or locked at entry" if np.isnan(o[r.a, r.j]) or (shut_up[r.a, r.j] and not r.grp.endswith("out")) else "graded"
g["why"] = [why(r) for r in g.itertuples()]; E = g[g.why == "graded"].reset_index(drop=True)
busy = {}
for r in g.itertuples(): busy.setdefault(r.j, []).append(r.d)
quiet = lambda j, d: not any(d - 15 < e <= d for e in busy.get(j, ()))

# matching: 5-, 126- and 252-session return, volatility, traded value
feat, B252 = {}, 252
def features(d):
    if d not in feat:
        X = np.column_stack([L[d] - L[max(d - k, 0)] for k in (5, 126, B252)] + [vol[d], np.log(np.where(adv[d] > 0, adv[d], np.nan))]); ok = EL[d] & np.isfinite(X).all(1); q = np.nanpercentile(X[ok], [1, 99], axis=0); X = np.clip(X, q[0], q[1])
        feat[d] = ((X - X[ok].mean(0)) / X[ok].std(0), ok, np.array([ok[j] and quiet(j, d) for j in range(len(ok))]))
    return feat[d]
def controls(d, a, j, usable): X, ok, calm = features(d); m = calm & usable & ~shut_up[a] & ~np.isnan(o[a]); m[j] = False; w = np.where(m)[0]; return w[np.argsort(((X[w] - X[j]) ** 2).sum(1))[:20]]
s0 = src.index("def ret(a, b"); exec(src[s0:src.index("cache = {}")])   # open of session a to the close of session b - 1, as in the first test
cache, avg = {}, {}
def window(a, b):
    if (a, b) not in cache: cache[(a, b)] = ret(a, b)
    return cache[(a, b)]
def grade(T, matched=True):
    out = []
    for r in T.itertuples():
        y = window(r.a, r.b); z = np.clip(y, -40, 60); k = (r.d, r.a, r.b)
        if np.isnan(y[r.j]): continue
        if k not in avg: m = EL[r.d] & np.isfinite(y) & ~shut_up[r.a]; avg[k] = (z[m].mean(), by_sector(z, m))
        mt = np.nan
        if matched:
            if not features(r.d)[1][r.j]: continue
            w = controls(r.d, r.a, r.j, np.isfinite(y))
            if len(w) < 20: continue
            mt = z[w].mean()
        out.append((r.Index, r.month, r.d, r.j, z[r.j], mt, avg[k][0], avg[k][1][r.j], adv[r.d, r.j]))
    return pd.DataFrame(out, columns="i month d j own match univ sector adv".split())
t = lambda s: s.mean() / s.std(ddof=1) * np.sqrt(len(s))
def by_month(z, v, least=3): q = v.groupby(z.month); return q.mean()[q.size() >= least]
def show(name, s, cut="2019"): a, b = s[s.index < cut], s[s.index >= cut]; print(f"  {name:58s} months {len(s):3d} {s.mean():+.2f}% (t {t(s) if len(s) > 2 else np.nan:+.2f}) | before {cut} {a.mean():+.2f}% ({len(a)}) | from {cut} {b.mean():+.2f}% ({len(b)})")

# a strong stock on a weak day: up 3% or more while the average eligible stock falls 1% or more; next open, 5 sessions
def strong(cond): dd, jj = np.where(cond & (day >= .03) & EL & prior); k = (dd >= 60) & (dd + 6 < n); T = pd.DataFrame(dict(d=dd[k], j=jj[k])); T["a"], T["b"] = T.d + 1, T.d + 6; T = T[~np.isnan(o[T.a, T.j]) & ~shut_up[T.a, T.j]]; T["month"] = D[T.d].strftime("%Y-%m"); return T.reset_index(drop=True)
W = strong((mkt <= -.01)[:, None])
print("sessions", n, D[0].date(), D[-1].date()); print(g.groupby(["grp", "why"]).size().unstack(fill_value=0).to_string())
months = E.groupby(["grp", "month"]).size(); months = months[months >= 3].reset_index(); print("months with 3 or more events, by first year of period:"); print(months.assign(p=pd.cut(months.month.str[:4].astype(int), [2009, 2014, 2018, 2020, 2023, 2026], labels=["2010-14", "2015-18", "2019-20", "2021-23", "2024-26"])).groupby(["grp", "p"], observed=False).size().unstack().to_string())
print("strong stock on a weak day: days", W.d.nunique(), "events", len(W), "months with 3 or more", int((W.groupby("month").size() >= 3).sum()), "| sector label on", f"{(sid[W.j] >= 0).mean():.0%} of these, {np.mean(sid[E.j] >= 0):.0%} of index events")
IDX = {"N1": ("strategy in", 1, "2021"), "N2": ("sector in", 1, "2010"), "N3": ("strategy out", -1, "2021")}
bal = {}
for h, (grp, _, y0) in IDX.items():
    B = []
    for r in E[(E.grp == grp) & (E.month >= y0)].itertuples():
        X, ok, _ = features(r.d)
        if ok[r.j]: w = controls(r.d, r.a, r.j, np.ones(len(ok), bool)); B.append(X[r.j] - X[w].mean(0)) if len(w) == 20 else None
    bal[h] = np.array(B).mean(0); print(f"balance {h} {grp}, {len(B)} events: gap in sd, 5d {bal[h][0]:+.2f} 126d {bal[h][1]:+.2f} 252d {bal[h][2]:+.2f} volatility {bal[h][3]:+.2f} traded value {bal[h][4]:+.2f}")

# inputs for the all-data model, all known at the close of the announcement day
P5 = E[E.grp.isin(["broad in", "strategy in", "sector in"])].reset_index(drop=True); d_, j_ = P5.d.values, P5.j.values; I = {}
at = lambda M: M[d_, j_]; CA = np.exp(L); roll = lambda M, k, f: getattr(pd.DataFrame(M).rolling(k, min_periods=int(k * .7)), f)().values
for k in (1, 5, 20, 60, 126, 252): Bk = back(k); I[f"return {k}d"] = at(Bk); I[f"against market {k}d"] = at(Bk) - mean_of(Bk)[d_]; (k in (5, 20, 60)) and I.update({f"against sector {k}d": at(Bk) - np.array([by_sector(Bk[d], EL[d])[j] for d, j in zip(d_, j_)]), f"sector {k}d": np.array([by_sector(Bk[d], EL[d])[j] for d, j in zip(d_, j_)]), f"market {k}d": mean_of(Bk)[d_]})
for k in (20, 60, 250): I[f"distance to {k}d high (resistance)"] = at(np.log(CA / roll(CA, k, "max"))); I[f"distance to {k}d low (support)"] = at(np.log(CA / roll(CA, k, "min")))
for k in (50, 200): z = np.log(CA / roll(CA, k, "mean")); I[f"against {k}d average"] = at(z); I[f"share of stocks above {k}d average"] = mean_of(np.where(np.isfinite(z), z > 0, np.nan))[d_]
I["volatility"] = at(vol); I["market volatility"] = mean_of(vol)[d_]; I["traded value"] = np.log(at(adv)); I["traded value 5d over 60d"] = at(roll(V.values, 5, "mean") / roll(V.values, 60, "mean")); I["day range position"] = at((c - lo) / np.where(hi > lo, hi - lo, np.nan)); I["gap"] = at(o / pc - 1)
s = pd.read_pickle(SH)[["date", "symbol", "dp"]].dropna(); s["symbol"] = s.symbol.astype(str); s["symbol"] = s.symbol.map(ren).fillna(s.symbol); s["date"] = pd.to_datetime(s.date.astype(str)); s = s[s.symbol.isin(col)]; DP = np.full(L.shape, np.nan); k = D.get_indexer(s.date); DP[k[k >= 0], s.symbol.map(col).values[k >= 0]] = s.dp.values[k >= 0]
for f in glob.glob("C:/Users/amitk/nse-bhav-archive/mto/*.dat"):   # delivery to 2020
    i = D.get_indexer([pd.Timestamp(os.path.basename(f)[:10])])[0]
    for w in (l.strip().split(",") for l in open(f, encoding="utf8")) if i >= 0 else ():
        if len(w) >= 7 and w[0] == "20" and w[3].strip() == "EQ":
            q = col.get(ren.get(w[2].strip(), w[2].strip())); DP[i, q] = float(w[6]) if q is not None else DP[i, 0]
I["delivery share 5d"] = at(roll(DP, 5, "mean")); I["delivery 5d over 60d"] = at(roll(DP, 5, "mean") - roll(DP, 60, "mean"))
q = sql("SELECT symbol, period_label, line_item, value::float8 AS v FROM marketsmojo_financials_history WHERE statement = 'standalone' AND line_item IN ('Net Profit', 'Total Operating income')")   # quarterly, taken as known 60 days after the quarter
q["q"] = pd.PeriodIndex(pd.to_datetime(q.period_label, format="%b%y", errors="coerce"), freq="Q"); q = q.dropna(subset=["q"]).pivot_table(index=["symbol", "q"], columns="line_item", values="v", aggfunc="first").reset_index(); q.columns = ["symbol", "q", "np", "sales"]
for back_, tag in ((4, "4"), (1, "1")): q = q.merge(q[["symbol", "q", "np", "sales"]].assign(q=q.q + back_).rename(columns={"np": "np" + tag, "sales": "s" + tag}), on=["symbol", "q"], how="left")
q["known"] = q.q.dt.end_time.dt.normalize() + pd.Timedelta(days=60); q = q[q.sales > 0]; q["profit growth on sales"] = (q.np - q.np4) / q.s4.where(q.s4 > 0); q["sales growth"] = q.sales / q.s4.where(q.s4 > 0) - 1; q["margin"] = q.np / q.sales; q["margin change on last quarter"] = q.margin - q.np1 / q.s1.where(q.s1 > 0)
FN = ["profit growth on sales", "sales growth", "margin", "margin change on last quarter"]; q["symbol"] = q.symbol.map(lambda x: ren.get(x, x)); z = pd.DataFrame({"known": D[d_], "symbol": P5.sym, "i": range(len(P5))}).sort_values("known"); z = pd.merge_asof(z, q[["known", "symbol"] + FN].sort_values("known"), on="known", by="symbol", tolerance=pd.Timedelta(days=200)).sort_values("i")
for k in FN: I[k] = z[k].clip(-5, 5).values
r_ = sql("SELECT symbol, broadcast_ts::date AS date FROM nse_results_filings WHERE broadcast_ts IS NOT NULL").drop_duplicates(); r_["symbol"] = r_.symbol.map(lambda x: ren.get(x, x)); r_["date"] = pd.to_datetime(r_.date); r_["res"] = r_.date; z = pd.merge_asof(pd.DataFrame({"date": D[d_], "symbol": P5.sym, "i": range(len(P5))}).sort_values("date"), r_.sort_values("date"), on="date", by="symbol").sort_values("i"); I["days since results"] = np.minimum((z.date - z.res).dt.days.values, 120)
def asof(s): s = s.dropna().sort_index(); k = np.searchsorted(s.index.values, D[d_].values, "left") - 1; return np.where(k >= 0, s.values[np.maximum(k, 0)], np.nan)   # the last value dated before the announcement day
m = sql("SELECT indicator_name, date, value::float8 AS v FROM macro_indicators"); m["date"] = pd.to_datetime(m.date); m = m.pivot_table(index="date", columns="indicator_name", values="v")
for k in ("SP500", "CRUDE", "DXY", "GOLD"): x = m[k].dropna(); I[k + " 5d"] = asof(x.pct_change(5)); I[k + " 20d"] = asof(x.pct_change(20))
I["US 10-year yield 20d"] = asof(m.US10Y.dropna().diff(20)); I["India VIX"] = asof(m.INDIAVIX); I["India VIX 5d"] = asof(m.INDIAVIX.dropna().pct_change(5))
f = sql("SELECT date, fii_net::float8, dii_net::float8 FROM fii_dii_flow"); f["date"] = pd.to_datetime(f.date); f = f.set_index("date").sort_index()
for k in f: I[k + " 20d"] = asof(f[k].rolling(20, min_periods=12).sum())
I["sessions held"] = P5.len.values; I["indices joined"] = P5["count"].values
for k in ("broad in", "strategy in"): I[k] = (P5.grp == k).values * 1.0
X5 = pd.DataFrame(I).replace([np.inf, -np.inf], np.nan); print("all-data model:", len(P5), "additions,", X5.shape[1], "inputs; share present by input group:", {k: f"{X5[k].notna().mean():.0%}" for k in ("return 252d", "against sector 20d", "delivery share 5d", "profit growth on sales", "days since results", "SP500 20d", "India VIX", "fii_net 20d")})
if COV: sys.exit()

rng = np.random.default_rng(20261231); res = {}
def shuffle(T, matched=True): T = T.copy(); T["j"] = [rng.choice(np.where((features(d)[2] if matched else EL[d]) & ~np.isnan(o[a]) & ~shut_up[a])[0]) for d, a in zip(T.d, T.a)]; return T
def verdict(h, s, sign, cut, draws, wins, extra=True, p=None):
    p = min(1.0, 2 * stats.t.sf(t(s) * sign, len(s) - 1)) if p is None else p; a, b = s[s.index < cut].mean() * sign, s[s.index >= cut].mean() * sign; dr = np.array([x.mean() for x in draws]); beat = np.mean(dr * sign >= s.mean() * sign)
    print(f"  random, same dates, {len(dr)} draws, same cost: average {dr.mean():+.2f}%, 95% between {np.percentile(dr, 2.5):+.2f}% and {np.percentile(dr, 97.5):+.2f}%; {beat:.0%} do at least as well | {wins:.0%} of events go the expected way after costs")
    res[h] = dict(p=p, n=len(s), ok=bool(a > 0 and b > 0 and beat <= .025 and wins >= .5 and extra), small=stats.t.ppf(1 - .05 / 16, len(s) - 1) * s.std(ddof=1) / len(s) ** .5)
if PLACEBO: print(f"\n*** PLACEBO: random stocks, planted {PLANT:+.1f}%, no real result below ***"); E = shuffle(E); W = shuffle(W, False); X5 = X5.sample(frac=1, random_state=1).reset_index(drop=True)
later = {}
for h, (grp, sign, y0) in IDX.items():
    T = E[E.grp == grp]; allz = grade(T); allz["own"] += PLANT * sign; z = allz[allz.month >= y0].reset_index(drop=True); cost = .5 if sign > 0 else 0; cut = "2024" if y0 == "2021" else "2019"; v = z.own - z.match; s = by_month(z, v) - cost
    print(f"\n{h} {grp}, from {max(y0, '2010-10')}: {len(z)} events; middle event {v.median():+.2f}% before costs"); show(f"against matched stocks, after {cost:.2f}%", s, cut)
    if cost: show("against matched stocks, after 0.30%", s + .2, cut)
    u = by_month(z, z.own - z.univ) - cost; show("against the average stock, same cost", u, cut); show("against its own sector, same cost", by_month(z.dropna(subset=["sector"]).reset_index(drop=True), (z.own - z.sector).dropna().reset_index(drop=True)) - cost, cut); show("own return, same cost", by_month(z, z.own) - cost, cut)
    dr = []
    for _ in range(DRAWS): w = grade(shuffle(T[T.month >= y0])); dr.append(by_month(w, w.own - w.match) - cost)
    verdict(h, s, sign, cut, dr, (v * sign > cost).mean(), u.mean() * sign > 0 and np.abs(bal[h]).max() <= .2); later[h] = allz
z = grade(W, False); z["own"] += PLANT; v = z.own - z.univ; s = by_month(z, v) - .5; print(f"\nN4 up 3% or more on a day the average stock falls 1% or more, next open, 5 sessions: {len(z)} events; middle event {v.median():+.2f}% before costs"); show("against the average stock, after 0.50%", s); show("against the average stock, after 0.30%", s + .2); show("own return, after 0.50%", by_month(z, z.own) - .5)
dr = []
for _ in range(DRAWS): w = grade(shuffle(W, False), False); dr.append(by_month(w, w.own - w.univ) - .5)
verdict("N4", s, 1, "2019", dr, (v > .5).mean())
T = P5.assign(j=shuffle(P5).j) if PLACEBO else P5; z = grade(T, False); z["own"] += PLANT * (X5["return 20d"].values[z.i] > X5["return 20d"].median()) * 2; y = (z.own - z.univ).values; X = X5.values[z.i]; yr = z.month.str[:4].astype(int).values; b_ = T.b.values[z.i]; pred = np.full(len(z), np.nan)
for Y in range(2016, 2027):
    tr, te = b_ < D.searchsorted(pd.Timestamp(f"{Y}-01-01")), yr == Y
    if te.any(): pred[te] = np.mean([HistGradientBoostingRegressor(max_iter=80, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=40, l2_regularization=10, max_features=.5, random_state=k).fit(X[tr], np.clip(y[tr], -25, 25)).predict(X[te]) for k in range(5)], axis=0)
z["pred"], z["y"] = pred, y; z = z.dropna(subset=["pred"]); z = z[z.groupby("d").pred.transform("size") >= 6].reset_index(drop=True); top = lambda c: z[c].groupby(z.d).rank(pct=True, ascending=False) <= 1 / 3; k = top("pred"); s = by_month(z[k], z.y[k]) - .5; base = by_month(z, z.y).reindex(s.index) - .5; gain = s - base
print(f"\nN5 best third of all additions by the all-data model, 2016 on: {int(k.sum())} picks of {len(z)}"); show("picks against the average stock, after 0.50%", s, "2022"); show("picks, after 0.30%", s + .2, "2022"); show("all additions on the same dates, after 0.50%", base, "2022"); show("picks minus all additions", gain, "2022"); show("own return of the picks, after 0.50%", by_month(z[k], z.own[k]) - .5, "2022")
dr = []
for _ in range(DRAWS): z["rnd"] = rng.random(len(z)); q = top("rnd"); dr.append(by_month(z[q], z.y[q]) - .5)
pp = lambda s: min(1.0, 2 * stats.t.sf(t(s), len(s) - 1)); verdict("N5", s, 1, "2022", dr, (z.y[k] > .5).mean(), gain[gain.index < "2022"].mean() > 0 and gain[gain.index >= "2022"].mean() > 0, max(pp(s), pp(gain)))
print("\nVERDICT (Holm, two-sided 5%, counted as eight tests: three in the first run and these five)"); alive = True
for i, h in enumerate(sorted(res, key=lambda h: res[h]["p"])):
    r = res[h]; bar = .05 / (8 - i); alive = alive and r["p"] <= bar; print(f"  {h} {'LOW-DATA' if r['n'] < 20 else 'PASS' if alive and r['ok'] else 'FAIL'}  p {r['p']:.4f} against {bar:.4f}; the other conditions hold: {r['ok']}; smallest effect this sample could prove {r['small']:.2f}%")

print("\nDESCRIPTIVE, no verdict, all before costs")
for h in ("N1", "N3"): z = later[h]; z = z[z.month < "2021"].reset_index(drop=True); show(f"{h} before funds followed these indices (2010 to 2020)", by_month(z, z.own - z.match), "2016")
z = grade(E[E.grp == "sector out"]); show("leaves a sector or theme index", by_month(z, z.own - z.match))
Z = strong((mkt > -.01)[:, None]); Z = Z[Z.d.isin(np.unique(Z.d)[::5])].reset_index(drop=True); Z = shuffle(Z, False) if PLACEBO else Z; z = grade(Z, False); show("up 3% or more on other days (every fifth day)", by_month(z, z.own - z.univ))
ds = np.array([by_sector(day[i], prior[i]) for i in range(n)]); Z = strong(ds <= -.01); Z = shuffle(Z, False) if PLACEBO else Z; z = grade(Z, False).dropna(subset=["sector"]).reset_index(drop=True); show(f"up 3% or more while its own sector falls 1% ({len(z)})", by_month(z, z.own - z.sector))
