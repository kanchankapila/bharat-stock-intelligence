"""Runs docs/audits/2027-01-02-sector-seasonality-preregistration.md. Read-only. From the repo root:
    python study.py build <shares.pkl> <cache.pkl>    monthly sector baskets, counts, checks against NSE sector indices (no seasonal figure)
    python study.py control <cache.pkl> [T1|T2]               fake calendars and planted effects (no seasonal figure)
    python study.py dry <cache.pkl>                   the full report on one fake calendar, to prove it runs (no seasonal figure)
    python study.py real <cache.pkl>                  the one look; refuses unless these rules and this script are committed on origin
shares.pkl comes from research/out/edge-diagnosis-20261228/share_cache.py; sessions after its last date are read from nse_universe_history."""
import pickle, re, subprocess, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, "src/server")
FIRST, MIN_YEARS, SIDE = "2016-01", 5, .25
MIN_NAMES = {"sector": 5, "industry": 3}
TESTS = {"T1": ("sector", lambda n: 3, 6), "T2": ("industry", lambda n: max(3, round(n / 5)), 10)}     # label, groups held, fewest candidates
FUND = re.compile(r"ETF|BEES|GOLD|SILV|LIQ|NIFTY|SENSEX|^MOM|ALPHA|LOWVOL|NEXT50|MON100")
INDEX = {"Information Technology": "NIFTYIT", "Healthcare": "NIFTYPHARMA", "Financials": "NIFTYFINANCE", "Real Estate": "NIFTYREALTY", "Materials": "BASMTR", "Consumer Staples": "NIFTYFMCG"}


def build(src, out):
    from db_compat import read_df
    x = pd.read_pickle(src)[["date", "symbol", "isin", "pc", "o", "h", "l", "c", "val"]]
    for c in ("date", "symbol", "isin"): x[c] = x[c].astype(object)
    b = read_df("SELECT date::text AS date, symbol, prev_close AS pc, open AS o, high AS h, low AS l, close AS c, turnover_lacs*1e5 AS val FROM nse_universe_history "
                f"WHERE series='EQ' AND close>0 AND date > '{x.date.max()}'")
    x = pd.concat([x, b], ignore_index=True).drop_duplicates(["date", "symbol"]); n = x.date.value_counts(); days = np.array(sorted(n[n > 600].index)); x = x[x.date.isin(set(days))]
    lab = read_df("SELECT symbol, isin, sector, industry FROM nse_stocks WHERE sector <> 'Unknown'")
    isin = x.dropna(subset=["isin"]).drop_duplicates("symbol", keep="last").set_index("symbol")["isin"]
    by_i, by_s = lab.dropna(subset=["isin"]).drop_duplicates("isin").set_index("isin"), lab.drop_duplicates("symbol").set_index("symbol")
    syms = np.array(sorted(x.symbol[x.val >= 5e7].unique()))
    label = {k: np.array([by_s[k].get(s) or by_i[k].get(isin.get(s)) for s in syms], object) for k in ("sector", "industry")}
    fund = np.array([label["sector"][i] is None and bool(FUND.search(s) or str(isin.get(s)).startswith("INF")) for i, s in enumerate(syms)])
    M = {c: x.pivot(index="date", columns="symbol", values=c).reindex(index=days, columns=syms).values.astype("float64") for c in ("pc", "o", "h", "l", "c", "val")}
    f = read_df("SELECT symbol, ex_date::text AS date, factor FROM ohlcv_adjustment_factors"); f["factor"] = f.factor.astype(float)
    f = f[(f.factor > 0) & f.symbol.isin(set(syms)) & f.date.isin(set(days))].groupby(["date", "symbol"]).factor.prod().unstack()
    F = f.reindex(index=days, columns=syms).fillna(1).values
    o, pc = np.where(M["o"] > 0, M["o"], np.nan), np.where(M["pc"] > 0, M["pc"], np.nan)
    near = (F != 1) & (np.abs(np.log(o / (pc * F))) < np.abs(np.log(o / pc))); pc = np.where(near, pc * F, pc)
    cut = (o / pc < .795) | (o / pc > 1.3); G = np.cumsum(np.where(cut, np.log(np.where(cut, o / pc, 1)), 0), axis=0); pc = np.where(cut, o, pc)     # an unexplained overnight move restarts the chain at the open
    r = np.log(M["c"] / pc); seen = np.maximum.accumulate(np.isfinite(r), axis=0)
    L = np.where(seen, np.cumsum(np.nan_to_num(r), axis=0), np.nan)                          # a share that stops trading keeps its last close
    LO = np.where(np.isfinite(o) & np.isfinite(r), L - np.log(M["c"] / o), np.nan)
    adt = pd.DataFrame(M["val"]).rolling(20, min_periods=15).median().values
    liq = (adt >= 5e7) & (M["c"] >= 15) & ~fund
    mon = np.array([d[:7] for d in days]); last = [i for i in range(len(days) - 1) if mon[i] != mon[i + 1]]
    months, hist, trade, member, cover = [], {"sector": [], "industry": []}, {"sector": [], "industry": []}, [], []; rawt = {"sector": [], "industry": []}
    for a, b_ in zip(last[:-1], last[1:]):
        el = liq[a]; lb = np.array([v is not None for v in label["sector"]]); cover.append((mon[b_], el.sum(), (el & lb).sum())); el = el & lb
        cc = np.expm1(L[b_] - L[a]); lo, hi = np.nanquantile(cc[el], [.01, .99]); cc = np.clip(cc, lo, hi)
        lock = (M["h"][a + 1] == M["l"][a + 1]) | ((o[a + 1] / pc[a + 1] >= 1.045) & (o[a + 1] >= M["h"][a + 1] * .9999))
        out_ = np.where(np.isfinite(LO[b_ + 1]), LO[b_ + 1], L[b_ + 1]); tr = np.where(el & ~lock, np.expm1(out_ - LO[a + 1]), np.nan); raw = (1 + tr) * np.exp(G[b_ + 1] - G[a + 1]) - 1
        months.append(mon[b_])
        for k in hist:
            g = pd.Series(np.where(el, label[k], None)); ok = g.notna().values
            H = pd.DataFrame({"g": g[ok], "cc": cc[ok], "tr": tr[ok], "raw": raw[ok]}).groupby("g").agg(raw=("raw", "mean"), cc=("cc", "mean"), n=("cc", "count"), tr=("tr", "mean"), m=("tr", "count")); H = H[(H.n >= MIN_NAMES[k]) & (H.m >= MIN_NAMES[k])]
            hist[k].append((H.cc - np.nanmean(cc[el])) * 100); trade[k].append(H.tr * 100); rawt[k].append(H.raw * 100)
        member.append((np.where(np.isfinite(tr))[0], tr[np.isfinite(tr)] * 100))
    D = {"months": months, "hist": {k: pd.DataFrame(v, index=months) for k, v in hist.items()}, "trade": {k: pd.DataFrame(v, index=months) for k, v in trade.items()}, "raw": {k: pd.DataFrame(v, index=months) for k, v in rawt.items()}, "member": member, "label": label, "days": (days[0], days[-1])}
    pickle.dump(D, open(out, "wb"))
    print("sessions", len(days), days[0], days[-1], "| shares", len(syms), "| months", months[0], months[-1], len(months), "| recorded splits used", int(near.sum()), "| chain restarted, liquid", int((cut & liq).sum()))
    c = pd.DataFrame(cover, columns=["m", "liquid", "labelled"]); print("liquid and labelled shares by year\n", c.groupby(c.m.str[:4])[["liquid", "labelled"]].median().astype(int).T.to_string())
    un = [i for i, s in enumerate(syms) if label["sector"][i] is None and not fund[i] and liq[:, i].any()]; live = np.isfinite(M["c"][-5:, un]).any(0)
    print("liquid shares without a label", len(un), "of", int((liq.any(0)).sum()), "| still trading in the last five sessions", int(live.sum()))
    for t, (k, hold, few) in TESTS.items():
        s = signal(D["hist"][k], np.array([int(m[5:]) for m in months])); q = s.notna() & D["trade"][k].notna(); w = q.sum(1); w = w[w.index >= FIRST]
        print(t, "candidates by year", w.groupby(w.index.str[:4]).median().astype(int).to_dict(), "| months below", few, ":", int((w < few).sum()))
    ix = read_df("SELECT name, date::text AS date, price FROM marketsmojo_index_history WHERE name IN (" + ",".join(f"'{v}'" for v in [*INDEX.values(), "NIFTY500"]) + ")"); ix["m"] = ix.date.str[:7]
    ix = ix.sort_values("date").groupby(["m", "name"]).price.last().unstack().astype(float).pct_change() * 100; D["nifty500"] = ix["NIFTY500"]; pickle.dump(D, open(out, "wb"))
    for s, v in INDEX.items():
        j = pd.concat([D["hist"]["sector"][s], ix[v] - ix["NIFTY500"]], axis=1).dropna(); print("basket against index", s, v, "months", len(j), "correlation of monthly excess", round(j.corr().iloc[0, 1], 2))


def signal(h, cal):
    """mean excess of the group in earlier months with the same calendar number, at least MIN_YEARS of them"""
    W = (cal[:, None] == cal[None, :]) & (np.arange(len(cal))[:, None] > np.arange(len(cal))[None, :]); ok = h.notna().values.astype(float); n = W @ ok
    return pd.DataFrame(np.where(n >= MIN_YEARS, W @ np.nan_to_num(h.values) / np.maximum(n, 1), np.nan), index=h.index, columns=h.columns)


def book(s, tr, hold, few, sign=1):
    """groups held each month and their mean return less the mean of all candidate groups"""
    ok = (s.notna() & tr.notna()).values; res, held = {}, {}
    for i, m in enumerate(s.index):
        c = np.where(ok[i])[0]
        if m < FIRST or len(c) < few: continue
        q = hold(len(c)); pick = c[np.argsort(-sign * s.values[i, c], kind="stable")[:q]]; res[m] = tr.values[i, pick].mean() - tr.values[i, c].mean(); held[m] = pick
    return pd.Series(res), held


def turnover(D, k, held):
    """share of the book bought plus sold each month, and the held groups' return less the average labelled share's"""
    prev, turn, avg, where, cols = {}, {}, {}, {m: i for i, m in enumerate(D["months"])}, D["hist"][k].columns
    for m, pick in held.items():
        mem, ret = D["member"][where[m]]; lb = D["label"][k][mem]; w = {}
        for p in pick:
            who = mem[lb == cols[p]]; w.update(dict.fromkeys(who.tolist(), 1 / len(pick) / len(who)))
        turn[m] = sum(abs(w.get(a, 0) - prev.get(a, 0)) for a in w.keys() | prev.keys()); prev = w; avg[m] = ret.mean()
    return pd.Series(turn), pd.Series(avg)


def fake(months, rng):
    """calendar numbers dealt at random within each calendar year"""
    y = pd.Series([m[:4] for m in months]); return y.groupby(y).transform(lambda v: rng.permutation(12)[:len(v)] + 1).values


def tt(v):
    v = v.dropna(); t = v.mean() / (v.std() / len(v) ** .5); return v.mean(), t, stats.t.sf(t, len(v) - 1)


def control(path, only=None):
    D = pickle.load(open(path, "rb")); rng = np.random.default_rng(20270102)
    for t, (k, hold, few) in TESTS.items():
        if only not in (None, t): continue
        h, tr = D["hist"][k], D["trade"][k]
        for sd in (0, .5, 1, 1.5, 2):
            g, ts, sds, nt, nn, tu = [], [], [], [], [], []
            for _ in range(200):
                cal = fake(D["months"], rng); e = rng.normal(0, sd, (13, h.shape[1]))[cal] if sd else 0; v, held = book(signal(h + e, cal), tr + e, hold, few); m, tv, _p = tt(v); turn = turnover(D, k, held)[0]; a_, b_, _p = tt(v - SIDE * turn); nn.append(a_); nt.append(b_); tu.append(turn.mean()); g.append(m); ts.append(tv); sds.append(v.std())
            n = len(v); need = (1.98 + .84) * np.mean(sds) / n ** .5; print(t, f"month effect {sd}% | gross {np.mean(g):+.2f}% t {np.mean(ts):+.2f}, t>=1.98 in {np.mean(np.array(ts) >= 1.98):.0%} | bought plus sold {np.mean(tu):.2f} | net {np.mean(nn):+.2f}% t {np.mean(nt):+.2f}, t>=1.98 in {np.mean(np.array(nt) >= 1.98):.0%}"
                            f" | months {n}, spread {np.mean(sds):.2f}%, smallest mean proved 4 times in 5: {need:.2f}% net, {need + SIDE * np.mean(tu):.2f}% gross")


def real(path, *_):
    pre, me = "docs/audits/2027-01-02-sector-seasonality-preregistration.md", "research/out/sector-seasonality-20270102/study.py"
    ref = sys.argv[3] if len(sys.argv) > 3 else "origin/claude/sector-seasonality-20270102"
    for p in (pre, me):
        if subprocess.run(["git", "show", f"{ref}:{p}"], capture_output=True).stdout.replace(b"\r", b"") != open(p, "rb").read().replace(b"\r", b""): sys.exit(f"{p} differs from {ref}: commit and push the rules first")
    D = pickle.load(open(path, "rb")); report(D, np.array([int(m[5:]) for m in D["months"]]))


def dry(path):
    D = pickle.load(open(path, "rb")); print("DRY RUN on a fake calendar: no figure below is a result"); report(D, fake(D["months"], np.random.default_rng(7)))


def report(D, cal):
    months, rng, R = D["months"], np.random.default_rng(20270103), {}
    for t, (k, hold, few) in TESTS.items():
        h, tr = D["hist"][k], D["trade"][k]; s = signal(h, cal); v, held = book(s, tr, hold, few)
        turn, avg = turnover(D, k, held); own = pd.Series({m: tr.loc[m].iloc[q].mean() for m, q in held.items()}); vs = own - avg; net = v - SIDE * turn; m, tv, p = tt(net); f = [book(signal(h, c), tr, hold, few)[0].mean() for c in (fake(months, rng) for _ in range(1000))]
        mid = net.index[len(net) // 2]; yr = net.groupby(net.index.str[:4]).mean(); half = net[net.index < mid].mean(), net[net.index >= mid].mean(); pf = (1 + sum(a >= v.mean() for a in f)) / 1001
        se = net.std() / len(net) ** .5; q = stats.t.ppf(.975, len(net) - 1)
        R[t] = dict(net=m, t=tv, p=p, half=half, yrs=(yr > 0).mean(), pf=pf, hi=m + q * se, vs=(vs - SIDE * turn).mean())
        print(f"\n{t} {k}: months {len(net)} {net.index[0]}..{net.index[-1]} | net {m:+.2f}% a month (t {tv:+.2f}, one-sided p {p:.3f}, 95% range {m - q * se:+.2f} to {m + q * se:+.2f}) | gross {v.mean():+.2f}% (t {tt(v)[1]:+.2f}) | turnover bought plus sold {turn.mean():.2f}")
        print(f"  halves {half[0]:+.2f} / {half[1]:+.2f} from {mid} | years above zero {(yr > 0).mean():.0%} {yr.round(2).to_dict()}")
        print(f"  fake calendars: gross mean {np.mean(f):+.2f}%, 95th percentile {np.quantile(f, .95):+.2f}%, share at or above the real one {pf:.3f}")
        bot = book(s, tr, hold, few, -1)[0]; jan = v[cal[[months.index(m) for m in v.index]] == 1]; rw = D["raw"][k]; rv = pd.Series({m: rw.loc[m].iloc[q].mean() - rw.loc[m][(s.loc[m].notna() & rw.loc[m].notna())].mean() for m, q in held.items()}); n5 = D["nifty500"].reindex(net.index).dropna()
        print(f"  reference: net at 0.15% a side {(v - .15 * turn).mean():+.2f}% | net against the average labelled share {(vs - SIDE * turn).mean():+.2f}% | lowest-ranked groups gross {bot.mean():+.2f}% (t {tt(bot)[1]:+.2f})")
        print(f"  own return after costs {(own - SIDE * turn).mean():+.2f}% a month, average labelled share before costs {avg.mean():+.2f}% | from {n5.index[0]}: own {(own - SIDE * turn)[n5.index].mean():+.2f}%, NIFTY 500 close to close {n5.mean():+.2f}%")
        print(f"  reference, dropped overnight moves counted as real: net {(rv - SIDE * turn).mean():+.2f}%")
        print(f"  reference, January only: gross {jan.mean():+.2f}% (t {tt(jan)[1]:+.2f}, {len(jan)} Januaries, {(jan > 0).sum()} above zero)")
    ps = sorted((r["p"], t) for t, r in R.items()); ok = {ps[0][1]: ps[0][0] <= .025}; ok[ps[1][1]] = ok[ps[0][1]] and ps[1][0] <= .05
    for t, r in R.items():
        win = ok[t] and min(r["half"]) > 0 and r["yrs"] >= .6 and r["pf"] <= .05 and r["vs"] > 0
        print(t, "VERDICT", "PASS" if win else "FAIL, loses after costs" if r["hi"] < 0 else "FAIL, not proven")
    print("\nJanuary history, for information only. Excess over the average labelled share, January 2011 to 2026, groups trading now")
    j = cal == 1
    for k in ("sector", "industry"):
        h = D["hist"][k]; a = h[j]; now = h.iloc[-1].notna(); a = a.loc[:, now & (a.notna().sum() >= MIN_YEARS)]; T = pd.DataFrame({"mean": a.mean(), "up": (a > 0).sum(), "years": a.notna().sum(), "t": a.mean() / (a.std() / a.notna().sum() ** .5)}).sort_values("mean", ascending=False)
        best = []
        for _ in range(500):
            z = h[fake(months, rng) == 1][a.columns]; best.append((z.mean().where(z.notna().sum() >= MIN_YEARS)).max())
        print(f"{k}: best group in a fake January {np.mean(best):+.2f}% on average, 95th percentile {np.quantile(best, .95):+.2f}%"); print((T if k == "sector" else pd.concat([T.head(6), T.tail(4)])).round(2).to_string())


if __name__ == "__main__":
    {"build": build, "control": control, "dry": dry, "real": real}[sys.argv[1]](*sys.argv[2:])
