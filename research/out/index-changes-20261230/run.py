"""Runs docs/audits/2026-12-30-index-changes-preregistration.md, read-only. From the repo root:
    python run.py <events.pkl> <px.pkl> [--coverage | --placebo [planted %]]
--coverage prints counts and the matching balance and computes no return after an announcement. --placebo runs everything on random
stocks in place of the real ones, with an optional planted gain, so the code can be tried without seeing a result."""
import sys
import numpy as np, pandas as pd, psycopg2
from scipy import stats
sys.path.insert(0, "src/server")
from db_compat import database_url

COV, PLACEBO = "--coverage" in sys.argv, "--placebo" in sys.argv; PLANT = float(sys.argv[-1]) if PLACEBO and sys.argv[-1] != "--placebo" else 0.0; DRAWS = 100
con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=90000 -c default_transaction_read_only=on")
cur = con.cursor(); cur.execute("SELECT symbol, ex_date, factor::float8 FROM ohlcv_adjustment_factors WHERE factor > 0")
adj = pd.DataFrame(cur.fetchall(), columns=["symbol", "ex_date", "f"]); adj["ex_date"] = pd.to_datetime(adj.ex_date)

# prices: one column per company, renames joined, previous close corrected for splits and bonuses
px = pd.read_pickle(sys.argv[2]); px["date"] = pd.to_datetime(px.date); ren = pd.read_pickle(sys.argv[1] + ".renames")
new = px.symbol.map(ren); px["alias"] = new.notna(); px["symbol"] = new.fillna(px.symbol)
px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].sort_values("alias").drop_duplicates(["date", "symbol"])
adj["symbol"] = adj.symbol.map(lambda s: ren.get(s, s))
P = lambda c: px.pivot(index="date", columns="symbol", values=c).astype("float32")
O, C, PC, H, Lw, V = (P(c) for c in ("open", "close", "pc", "high", "low", "val")); D, names = C.index, C.columns; n = len(D); col = {s: i for i, s in enumerate(names)}
F = adj.drop_duplicates(["symbol", "ex_date"]).pivot(index="ex_date", columns="symbol", values="f").reindex(index=D, columns=names).values
o, c, pc, hi, lo = O.values, C.values, PC.values, H.values, Lw.values
with np.errstate(all="ignore"):
    better = np.abs(np.log(o / (pc * F))) < np.abs(np.log(o / pc)); pc = np.where(better, pc * F, pc); R = np.log(c / pc)
    L = pd.DataFrame(np.where(np.isnan(R), 0, R)).cumsum().values; LO = np.log(o / pc) + np.vstack([np.zeros(L.shape[1]), L[:-1]])
    seam = (R > np.log(1.6)) | (R < np.log(.6)); gap = o / pc - 1
    near = lambda x: np.any([np.abs(x - b) < .004 for b in (.05, .10, .20)], axis=0)
    shut_up = ((hi == lo) & (gap > .015)) | ((o == hi) & near(gap)); shut_dn = ((hi == lo) & (gap < -.015)) | ((o == lo) & near(-gap)); end_dn = (c == lo) & near(1 - c / pc)
seen = np.cumsum(~np.isnan(R), axis=0); adv = V.rolling(20, min_periods=15).median().values
EL = (adv >= 5e7) & (c >= 15) & (seen >= 60) & ~np.isnan(R)
vol = pd.DataFrame(R).rolling(20, min_periods=15).std().values

# events: one row per announcement date and stock, put in at most one addition and one removal group
ev = pd.read_pickle(sys.argv[1]); ev = ev[ev.sym.isin(col)]
g = ev.groupby(["ann", "effective", "sym"]).apply(lambda z: pd.Series({"ins": frozenset(z["index"][z.side == "in"]), "outs": frozenset(z["index"][z.side == "out"])}), include_groups=False).reset_index()
big = {"NIFTY 50", "NIFTY 100", "NIFTY NEXT 50"}
def group(r):
    i, x = r.ins, r.outs
    if "NIFTY 50" in i or (i & big and not x & big): return "A1"
    if "NIFTY 50" in x or x & big: return "R1"
    if "NIFTY 500" in i: return "A2"
    if "NIFTY 500" in x: return "R2"
    return "other"
g["grp"] = g.apply(group, axis=1); g["d"] = D.searchsorted(pd.to_datetime(g.ann), side="right") - 1; g["b"] = D.searchsorted(pd.to_datetime(g.effective))
g["a"] = g.d + 1; g["j"] = g.sym.map(col); g["len"] = g.b - g.a; g["month"] = g.ann.str[:7]
twice = g.sort_values("d").groupby(["grp", "sym"]); g["again"] = g.d < twice.b.shift(); print("same stock and group again inside an open window, dropped:", g[g.again.fillna(False).astype(bool)].groupby("grp").size().to_dict())
g = g[~g.again.fillna(False).astype(bool)]; why = {}; rows = []
for r in g.itertuples():
    k = "graded"
    if r.b >= n: k = "effective date after the last price"
    elif r.len < 2: k = "under 2 sessions to trade"
    elif r.grp in ("R1", "R2") and r.len < 10: k = "removal at short notice (merger, suspension)"
    elif not EL[r.d, r.j]: k = "under Rs 5 crore, under Rs 15, or under 60 sessions of history"
    elif np.isnan(o[r.a, r.j]): k = "did not trade on the entry day"
    elif r.grp[0] == "A" and shut_up[r.a, r.j]: k = "locked at the upper band"
    why[(r.grp, k)] = why.get((r.grp, k), 0) + 1
    if k == "graded": rows.append(r)
E = pd.DataFrame(rows)
print("sessions", n, D[0].date(), D[-1].date(), "| releases with a broad-index change", ev.file.nunique(), "| stock-events", len(g))
print(pd.Series(why).unstack(0).fillna(0).astype(int).to_string())
months = E.groupby(["grp", "month"]).size(); print("months with 3 or more events:", months[months >= 3].groupby("grp").size().to_dict(), "| of them to 2018:", months[(months >= 3) & (months.index.get_level_values(1) < "2019")].groupby("grp").size().to_dict(), "| holding sessions, median", E.groupby("grp").len.median().to_dict())
print(E.assign(y=E.month.str[:4]).groupby(["grp", "y"]).size().unstack(0).fillna(0).astype(int).T.to_string())
busy = {}
for r in g.itertuples(): busy.setdefault(r.j, []).append(r.d)
def quiet(j, d): return not any(d - 40 < e <= d for e in busy.get(j, ()))   # no index change of its own announced in the last 40 sessions
feat = {}
def features(d):
    if d not in feat:
        X = np.column_stack([L[d] - L[d - 5], L[d] - L[max(d - 126, 0)], vol[d], np.log(np.where(adv[d] > 0, adv[d], np.nan))]); ok = EL[d] & np.isfinite(X).all(1)
        q = np.nanpercentile(X[ok], [1, 99], axis=0); raw = X; X = np.clip(X, q[0], q[1]); calm = np.array([ok[j] and quiet(j, d) for j in range(len(ok))]); feat[d] = ((X - X[ok].mean(0)) / X[ok].std(0), ok, calm, raw)
    return feat[d]
def controls(d, a, j, usable):
    X, ok, calm, _ = features(d); m = calm & usable & ~shut_up[a] & ~np.isnan(o[a]); m[j] = False; w = np.where(m)[0]; dist = ((X[w] - X[j]) ** 2).sum(1); return w[np.argsort(dist)[:20]]
if COV:
    B = []
    for r in E[E.grp != "other"].itertuples():
        X, ok, _, raw = features(r.d)
        if ok[r.j]: m = controls(r.d, r.a, r.j, np.ones(len(ok), bool)); B.append((r.grp, *raw[r.j], *raw[m].mean(0), *(X[r.j] - X[m].mean(0))))
    B = pd.DataFrame(B, columns=["grp"] + [k + s for s in ("", " match", " gap in sd") for k in ("5d", "126d", "vol", "log value")]); print("balance, means"); print(B.groupby("grp").mean().T.round(3).to_string())
    print(E.groupby("grp").head(2)[["grp", "ann", "effective", "sym"]].assign(entry=lambda z: [D[E.a[i]].date() for i in z.index], exit=lambda z: [D[E.b[i] - 1].date() for i in z.index]).to_string()); sys.exit()

def ret(a, b, at_open=False):   # percent from the open of session a to the close of session b - 1, when index funds trade; a sale locked at the lower band waits for the next free open; a stock that stopped trading leaves at its last close
    e = b if at_open else b - 1; x = np.where(np.isnan(o[b]), L[b - 1], LO[b]) if at_open else L[e].copy()
    for j in np.where(shut_dn[e] if at_open else end_dn[e])[0]:
        k = e + 1
        while k < min(e + 10, n - 1) and (np.isnan(o[k, j]) or shut_dn[k, j]): k += 1
        x[j] = LO[k, j] if k < n and not np.isnan(o[k, j]) else L[min(k, n - 1), j]
    r = np.expm1(x - LO[a]) * 100; r[np.isnan(o[a]) | seam[a:e + 1].any(0)] = np.nan; return r
cache = {}
def grade(T, plant=0.0, at_open=False):
    out = []
    for r in T.itertuples():
        key = (r.a, r.b, at_open)
        if key not in cache: cache[key] = ret(*key)
        y = cache[key]; ok = features(r.d)[1]; z = np.clip(y, -40, 60)
        if not ok[r.j] or np.isnan(y[r.j]): continue
        m = controls(r.d, r.a, r.j, np.isfinite(y))
        if len(m) < 20: continue
        if (r.d, key) not in mean: mean[(r.d, key)] = z[ok & np.isfinite(y) & ~shut_up[r.a]].mean()
        out.append((r.month, r.ann, r.sym, z[r.j] + plant, z[m].mean(), mean[(r.d, key)], y[r.j] + plant - y[m].mean(), adv[r.d, r.j], r.len))
    return pd.DataFrame(out, columns="month ann sym own match univ rawdiff adv len".split())
mean = {}
t = lambda s: s.mean() / s.std(ddof=1) * np.sqrt(len(s))
def by_month(z, v, least=3): q = v.groupby(z.month); return q.mean()[q.size() >= least]
def show(name, s): a, b = s[s.index < "2019"], s[s.index >= "2019"]; print(f"  {name:44s} months {len(s):3d} {s.mean():+.2f}% (t {t(s):+.2f}) | to 2018 {a.mean():+.2f}% ({len(a)}) | from 2019 {b.mean():+.2f}% ({len(b)})")

rng = np.random.default_rng(20261230); res, Z = {}, {}; TEST = ("A1", "A2", "R1")
def shuffle(T):   # the same dates and windows, a random eligible stock without a recent index change
    T = T.copy(); T["j"] = [rng.choice(np.where(features(d)[2] & ~np.isnan(o[a]) & ~shut_up[a])[0]) for d, a in zip(T.d, T.a)]; return T
if PLACEBO: print(f"\n*** PLACEBO: random stocks, planted {PLANT:+.1f}%, no real result below ***"); E = shuffle(E)
for h in TEST + ("R2",):
    T = E[E.grp == h]; z = Z[h] = grade(T, PLANT); s = by_month(z, z.own - z.match); cost = .5 if h[0] == "A" else 0; s = s - cost; sign = 1 if h[0] == "A" else -1
    ctl = []
    for _ in range(DRAWS if h in TEST else 0): w = grade(shuffle(T)); ctl.append(by_month(w, w.own - w.match))
    u = by_month(z, z.own - z.univ) - cost; lo_, hi_ = s[s.index < "2019"], s[s.index >= "2019"]
    print(f"\n{h}: {len(z)} events graded of {len(T)}; middle event {(z.own - z.match).median():+.2f}% before costs, {((z.own - z.match) * sign > cost).mean():.0%} go the expected way")
    show("against matched stocks" + (", net of 0.50%" if cost else ", before costs"), s)
    if cost: show("against matched stocks, net of 0.30%", s + .2)
    show("against the average eligible stock, same cost", u); show("the stock's own return, same cost", by_month(z, z.own) - cost); show("returns not clipped, same cost", by_month(z, z.rawdiff) - cost)
    if h in TEST:
        cm = np.array([x.mean() for x in ctl]); ct = np.array([t(x) for x in ctl]); beat = np.mean(cm * sign >= (s + cost).mean() * sign)
        print(f"  random stocks, same dates, {DRAWS} draws           average {cm.mean():+.2f}%, 95% between {np.percentile(cm, 2.5):+.2f}% and {np.percentile(cm, 97.5):+.2f}%, |t| above 2 in {np.mean(np.abs(ct) > 2):.0%}; {beat:.0%} of draws do at least as well")
        res[h] = dict(p=min(1.0, stats.t.sf(t(s) * sign, len(s) - 1) * 2), n=len(s), ok=beat <= .025 and lo_.mean() * sign > 0 and hi_.mean() * sign > 0 and u.mean() * sign > 0, ctl=abs(cm.mean()), smallest=stats.t.ppf(1 - .05 / 6, len(s) - 1) * s.std(ddof=1) / len(s) ** .5)
print("\nVERDICT (Holm over three, two-sided 5%)"); alive = True
for k, h in enumerate(sorted(res, key=lambda h: res[h]["p"])):
    d = res[h]; bar = .05 / (3 - k); alive = alive and d["p"] <= bar
    print(f"  {h} {'LOW-DATA' if d['n'] < 20 else 'VOID (random control)' if d['ctl'] > .40 else 'PASS' if alive and d['ok'] else 'FAIL'}  p in the expected direction {d['p']:.4f} against {bar:.4f}; both halves, the average stock and the random draws agree: {d['ok']}; smallest effect this sample could prove {d['smallest']:.2f}%")

print("\nDESCRIPTIVE, no verdict")
for h, z in Z.items():
    v = z.own - z.match; show(h + " Rs 25 crore and over", by_month(z[z.adv >= 2.5e8], v[z.adv >= 2.5e8])); half = z.assign(month=z.month.str[:4] + np.where(z.month.str[5:] < "07", "-01", "-07")); show(h + " every event, by half-year, before costs", by_month(half, v, 1)); show(h + " without Feb to Jun 2020", by_month(z[(z.month < "2020-02") | (z.month > "2020-06")], v))
    print("    by year", v.groupby(z.month.str[:4]).mean().round(1).to_dict())
for h in Z: z = grade(E[E.grp == h], PLANT, True); show(h + " sold at the open of the effective date", by_month(z, z.own - z.match))
for h in Z:   # after the effective date
    T = E[(E.grp == h) & (E.b + 20 < n)].copy(); T["d"], T["a"], T["b"] = T.b - 1, T.b, T.b + 20; z = grade(T); show(h + " next 20 sessions after the effective date", by_month(z, z.own - z.match))
for name, i, x in (("up into Nifty 200", "NIFTY 200", "nothing"), ("out of Nifty 200", "nothing", "NIFTY 200"), ("smallcap to midcap", "NIFTY MIDCAP", "NIFTY SMALLCAP"), ("midcap to smallcap", "NIFTY SMALLCAP", "NIFTY MIDCAP")):
    has = lambda q, w: q.map(lambda s: any(k.startswith(w) for k in s)) if w != "nothing" else True; m = (E.grp == "other") & has(E.ins, i) & has(E.outs, x); z = grade(E[m])
    if len(z) > 10: show(f"{name} ({len(z)})", by_month(z, z.own - z.match))
