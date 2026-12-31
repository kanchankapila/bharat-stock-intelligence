"""Futures, options and combined-data tests. Rules: docs/audits/2026-12-31-fno-and-combinations-preregistration.md. Read-only.

    python load.py <cache>                              copies the database inputs to the cache folder
    python study.py <cache> <shares.pkl> panel          split-adjusted price panel (no signal, no result)
    python study.py <cache> <shares.pkl> check [a|b|c]  every test on SHUFFLED returns (a, b), then with a planted effect (c); no real result can be printed
    python study.py <cache> <shares.pkl> run            the one real run
shares.pkl comes from research/out/edge-diagnosis-20261228/share_cache.py (every NSE share 2010-2026, dead companies included). Run from the repository root.
"""
import re
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, "src/server")
from signal_eval import calibrated_nw, holm  # noqa: E402

warnings.filterwarnings("ignore")
C, SHARES, MODE = sys.argv[1:4] if len(sys.argv) > 3 else ("", "", "import")
COST = 0.0050
FUND = re.compile(r"ETF|BEES|GOLD|SILV|LIQ|NIFTY|SENSEX|ADD$|CASE$|^MOM|ALPHA|LOWVOL|NEXT50|MON100|FANG|BSE500|SML250|NIFBAN|BANKNIF|^SMALLCAP$|^MOCAPITAL$|^MODEFENCE$|^MOREALTY$|^ENERGY$")
COMPANIES = {"MOMSBELIEF", "SHANTIGOLD", "SKYGOLD"}


def f4(a):
    return np.asarray(a, "float32")


def roll(a, n, f="mean", mp=None):
    return f4(getattr(pd.DataFrame(a.T).rolling(n, min_periods=mp or int(n * .75)), f)().values.T)


def lag(a, n=1):
    o = np.full_like(a, np.nan)
    o[:, n:] = a[:, :-n]
    return o


def lead(a, n):
    o = np.full_like(a, np.nan)
    o[:, :-n] = a[:, n:]
    return o


def pct(a, ok):
    """rank within the date, 0-1, over the names in `ok`"""
    return f4(pd.DataFrame(np.where(ok, a, np.nan)).rank(pct=True).values)


# ------------------------------------------------------------------ price panel (same chain as hold-20-sessions-20261231/build.py)
def panel():
    x = pd.read_pickle(SHARES)
    n = x.date.value_counts()
    days = np.array(sorted(n[n > 600].index.astype(str)))
    fund = set(x.symbol[x["isin"].astype(str).str.startswith("INF")].astype(str))
    known = set(x.symbol[x["isin"].astype(str).str.startswith(("INE", "IN9"))].astype(str)) | COMPANIES
    fund |= {s for s in x.symbol.cat.categories if FUND.search(s) and s not in known}
    big = x[x.val >= 5e7].groupby("symbol", observed=True).size()
    syms = np.array(sorted(s for s in big[big >= 8].index.astype(str) if s not in fund))
    SI, DI = {s: i for i, s in enumerate(syms)}, {d: i for i, d in enumerate(days)}
    a, b = (np.array([m.get(str(v), -1) for v in c.cat.categories])[c.cat.codes] for c, m in ((x.symbol, SI), (x.date, DI)))
    k = (a >= 0) & (b >= 0)
    a, b, M = a[k], b[k], {}
    for c in ("pc", "o", "h", "l", "c", "v", "val", "n", "dp"):
        M[c] = np.full((len(syms), len(days)), np.nan, "float32")
        M[c][a, b] = x[c].values[k]
    del x
    adt = roll(M["val"], 20, "median", 15)
    sh = adt.shape
    f = pd.read_csv(C + "/factors.csv")
    f = f[(f.factor > 0) & f.symbol.isin(SI) & f.date.isin(DI)].groupby(["symbol", "date"], as_index=False).factor.prod()
    F1 = np.ones(sh, "float32")
    F1[f.symbol.map(SI), f.date.map(DI)] = f.factor
    o, pc = np.where(M["o"] > 0, M["o"], np.nan), np.where(M["pc"] > 0, M["pc"], np.nan)
    near = (F1 != 1) & (np.abs(np.log(o / (pc * F1))) < np.abs(np.log(o / pc)))
    p2 = np.where(near, pc * F1, pc)
    cut = (o / p2 < .795) | (o / p2 > 1.3)
    p2 = np.where(cut, o, p2)
    lr = np.log(np.where(M["c"] > 0, M["c"], np.nan) / p2)
    K = np.exp(np.cumsum(np.nan_to_num(lr.astype("float64")), axis=1)) / M["c"]
    Cl, O, Hi, Lo, V = (f4(v) for v in (M["c"] * K, M["o"] * K, M["h"] * K, M["l"] * K, M["v"] / K))
    bad = ~((O > 0) & (Hi > 0) & (Lo > 0))
    O[bad] = Hi[bad] = Lo[bad] = np.nan
    liq = (adt >= 5e7) & (M["c"] >= 15)
    print("shares", sh[0], "sessions", sh[1], days[0], days[-1], "| recorded splits used", int(near.sum()), "| chain restarted", int(cut.sum()), "of which liquid", int((cut & liq).sum()))
    np.savez(C + "/panel.npz", syms=syms, days=days, Cl=Cl, O=O, Hi=Hi, Lo=Lo, V=V, adt=adt, liq=liq, adj=near | cut, dp=M["dp"], tk=f4(M["val"] / M["n"]), n=M["n"], pc=f4(p2 * K))


# ------------------------------------------------------------------ futures and options
def matched(f, n):
    """change over n sessions of the stock's own F&O calendar in open interest, over contracts present on both days (a roll nets out)"""
    d = f[["symbol", "d"]].drop_duplicates().sort_values(["symbol", "d"])
    d["prev"] = d.groupby("symbol").d.shift(n)
    m = f.merge(d, on=["symbol", "d"]).merge(f[["symbol", "d", "e", "oi"]].rename(columns={"d": "prev", "oi": "oi0"}), on=["symbol", "prev", "e"])
    g = m.groupby(["symbol", "d"])[["oi", "oi0"]].sum().reset_index()
    return g[g.oi0 > 0].assign(chg=lambda t: t.oi / t.oi0 - 1)[["symbol", "d", "chg"]]


def opt_change(o, col, n):
    """change over n sessions in an option reading of ONE expiry; both days liquid, 5 or more days left at the end"""
    o = o[(o.illiquid == "f") & o[col].notna()]
    d = o[["symbol", "d", "e", "dte", col]].sort_values(["symbol", "e", "d"])
    g = d.groupby(["symbol", "e"])
    ok = (d.dte >= 5) & (g.cumcount() >= n)
    return d.assign(chg=(d[col] - g[col].shift(n)).where(ok))[["symbol", "d", "chg"]].dropna()


def ols_resid(y, X):
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    out = np.full(len(y), np.nan)
    if ok.sum() > X.shape[1] + 10:
        A = np.column_stack([np.ones(ok.sum()), X[ok]])
        out[ok] = y[ok] - A @ np.linalg.lstsq(A, y[ok], rcond=None)[0]
    return out


def resid_by_date(a, ctl, ok, cols):
    """ranks within the date, minus what the controls' ranks explain"""
    out, m = np.full(a.shape, np.nan, "float32"), ok & np.isfinite(a) & np.logical_and.reduce([np.isfinite(c) for c in ctl])
    for t in cols:
        k = np.where(m[:, t])[0]
        if len(k) >= 50:
            r = lambda v: pd.Series(v[k, t]).rank(pct=True).values
            out[k, t] = ols_resid(r(a), np.column_stack([r(c) for c in ctl]))
    return out


def spearman(a, y, ok, cols, mn=50):
    r = {}
    for t in cols:
        k = np.where(ok[:, t] & np.isfinite(a[:, t]) & np.isfinite(y[:, t]))[0]
        if len(k) >= mn:
            r[t] = pd.Series(a[k, t]).rank().corr(pd.Series(y[k, t]).rank())
    return pd.Series(r, dtype=float)


def top_book(score, y, ok, cols, q=.2, mn=50):
    """best q held from one listed date to the next; 0.50% on the share of the list that is new. Returns gross excess, net excess, own net"""
    prev, r = set(), {}
    for t in cols:
        k = np.where(ok[:, t] & np.isfinite(score[:, t]) & np.isfinite(y[:, t]))[0]
        if len(k) < mn:
            prev = set()
            continue
        b = k[np.argsort(-score[k, t], kind="stable")[:max(1, int(len(k) * q))]]
        c = COST * (len(set(b) - prev) / len(b))
        g, u = y[b, t].mean(), y[k, t].mean()
        r[t], prev = (g - u, g - u - c, g - c, len(b)), set(b)
    return pd.DataFrame(r, index=["gross", "net", "own", "n"]).T


def flag_book(flag, y, ok, cols, mn):
    """hold every flagged name; the same cost rule"""
    prev, r = set(), {}
    for t in cols:
        k = np.where(ok[:, t] & np.isfinite(y[:, t]))[0]
        b = k[flag[k, t]]
        if len(b) < mn:
            prev = set()
            continue
        c = COST * (len(set(b) - prev) / len(b))
        g, u = y[b, t].mean(), y[k, t].mean()
        r[t], prev = (g - u, g - u - c, g - c, len(b)), set(b)
    return pd.DataFrame(r, index=["gross", "net", "own", "n"]).T


def shift_p(x, y):
    """share of circular shifts (60+ sessions) of the signal whose mean product is as large"""
    n = len(x)
    s = np.array([np.mean(np.roll(x, k) * y) for k in range(60, n - 60)])
    return (1 + (np.abs(s) >= abs(np.mean(x * y))).sum()) / (len(s) + 1)


def fit_year(a):
    from sklearn.ensemble import HistGradientBoostingRegressor as G
    xtr, ytr, xte = a
    return G(max_iter=120, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400, l2_regularization=10, random_state=0).fit(xtr, ytr).predict(xte)


class Study:
    def __init__(self):
        z = np.load(C + "/panel.npz", allow_pickle=True)
        self.syms, self.days = z["syms"].astype(str), z["days"].astype(str)
        for c in ("Cl", "O", "Hi", "Lo", "V", "adt", "liq", "adj", "dp", "tk", "n", "pc"):
            setattr(self, c, z[c])
        self.S, self.D = self.Cl.shape
        self.SI, self.DI = {s: i for i, s in enumerate(self.syms)}, {d: i for i, d in enumerate(self.days)}
        P = lag(self.Cl)
        r1 = self.Cl / P - 1
        r1[np.abs(r1) > .35] = np.nan
        self.r1, self.v20 = r1, roll(r1, 20, "std")
        self.ret = lambda k: np.where(np.abs(self.Cl / lag(self.Cl, k) - 1) > 5, np.nan, self.Cl / lag(self.Cl, k) - 1)
        nO, nH, nL = lead(self.O, 1), lead(self.Hi, 1), lead(self.Lo, 1)
        locked = (nH == nL) | ((nO / self.Cl - 1 >= .045) & (nO >= nH * .9999))
        self.buy = self.liq & np.isfinite(nO) & ~locked          # tradeable, and could be bought at the next open
        self.t0 = int(np.searchsorted(self.days, "2021-01-01"))
        self.last = f4(pd.DataFrame(self.Cl.T).ffill(limit=21).values.T)
        self.load_fno()
        self.signals()

    def place(self, df, col):
        a = np.full((self.S, self.D), np.nan, "float32")
        i, j = df.symbol.map(self.SI), df.d.map(self.DI)
        k = i.notna() & j.notna()
        a[i[k].astype(int), j[k].astype(int)] = df[col][k]
        return a

    def load_fno(self):
        f, o = pd.read_csv(C + "/fut.csv"), pd.read_csv(C + "/opt.csv")
        self.fi, self.oi_ = f[f.instrument != "STK"].copy(), o[o.instrument == "OPTIDX"].copy()
        f, o = f[f.instrument == "STK"].copy(), o[o.instrument == "OPTSTK"].copy()
        lost = sorted(set(f.symbol) - set(self.syms))
        print("F&O names", f.symbol.nunique(), "| not found in the price panel", len(lost), lost)
        near, nxt = f[f.rk == 1], f[f.rk == 2]
        self.fo = np.isfinite(self.place(near, "close"))                   # had a futures contract that day
        x = f.groupby(["symbol", "d"], as_index=False)[["oi", "vol"]].sum()
        self.carry = self.place(nxt, "close") / self.place(near, "close") - 1
        self.fvol = self.place(x, "vol")
        o1, o2 = self.place(near, "oi"), self.place(nxt, "oi")
        self.share = o2 / (o1 + o2)
        self.oi1, self.oi5 = self.place(matched(f, 1), "chg"), self.place(matched(f, 5), "chg")
        a5 = roll(f4(self.adj), 5, "max", 1) > 0
        self.oi1[(np.abs(self.oi1) > 1) | self.adj] = np.nan
        self.oi5[(np.abs(self.oi5) > 3) | a5] = np.nan
        o["skew"] = o.iv_call_105 - o.iv_put_95
        good = o[(o.illiquid == "f") & (o.dte >= 3)]
        self.iv, self.sk, self.pcr, self.pcv = (self.place(good, c) for c in ("atm_iv", "skew", "pcr_oi", "pcr_vol"))
        self.div1, self.div5 = (self.place(opt_change(o, "atm_iv", n), "chg") for n in (1, 5))
        self.dsk1, self.dsk5 = (self.place(opt_change(o, "skew", n), "chg") for n in (1, 5))
        self.dpc1, self.dpc5 = (self.place(opt_change(o, "pcr_oi", n), "chg") for n in (1, 5))
        # last session before each monthly expiry
        e = near.groupby("d").e.agg(lambda s: s.mode().iloc[0])
        nx = dict(zip(self.days[:-1], self.days[1:]))
        self.eve = [self.DI[d] for d, x_ in e.items() if d in self.DI and nx.get(d) is not None and nx[d] == x_]
        # results: first session whose close can hold the reaction
        r = pd.read_csv(C + "/res.csv")
        t = pd.to_datetime(r.ts)
        j = np.searchsorted(self.days, (t + pd.to_timedelta(np.where(t.dt.hour * 60 + t.dt.minute >= 930, 1, 0), "D")).dt.strftime("%Y-%m-%d"))
        self.rs = np.zeros((self.S, self.D), "float32")
        for s, q in zip(r.symbol, j):
            if s in self.SI and q < self.D:
                self.rs[self.SI[s], q] = 1

    def signals(self):
        c, rng = self.Cl, self.Hi / self.Lo - 1
        self.rng5 = roll(rng, 5)
        sm = {n: roll(c, n, "mean", n) for n in (50, 150, 200)}
        hi, lo = roll(self.Hi, 250, "max", 240), roll(self.Lo, 250, "min", 240)
        # relative strength: 40% last 63 sessions, 20% each earlier quarter (the usual public formula)
        rs = .4 * self.ret(63) + .2 * self.ret(126) + .2 * self.ret(189) + .2 * self.ret(250)
        self.rsr = pct(rs, self.liq)
        self.trend = (c > sm[150]) & (c > sm[200]) & (sm[150] > sm[200]) & (sm[200] > lag(sm[200], 21)) & (sm[50] > sm[150]) & (c > sm[50]) & (c >= 1.3 * lo) & (c >= .75 * hi) & (self.rsr >= .7)
        self.trend_ok = self.liq & np.isfinite(sm[200]) & np.isfinite(lag(sm[200], 21)) & np.isfinite(hi) & np.isfinite(rs)
        self.recipe = (self.r1 >= .01) & (self.oi1 >= .03) & (self.dp > lag(roll(self.dp, 20))) & (c > sm[50]) & (c > sm[200])
        self.recipe_ok = self.fo & np.isfinite(self.oi1) & np.isfinite(sm[200]) & np.isfinite(self.dp)
        self.upvol = roll(np.where(self.r1 > 0, self.V, 0), 50) > roll(np.where(self.r1 < 0, self.V, 0), 50)
        # profit growth on the year before, public at the legal deadline (45 days, 60 after a March quarter); consolidated if the company has it
        p = pd.read_csv(C + "/pat.csv")
        p["q"] = pd.PeriodIndex(p.p, freq="Q").astype("int64")
        has_c = set(p.symbol[p.basis == "C"])
        p = p[(p.basis == "C") | ~p.symbol.isin(has_c)]
        p = p.merge(p[["symbol", "basis", "q", "pat"]].assign(q=lambda t: t.q + 4).rename(columns={"pat": "old"}), on=["symbol", "basis", "q"])
        due = pd.to_datetime(p.p) + pd.to_timedelta(np.where(p.p.str[5:7] == "03", 60, 45), "D")
        p["j"] = np.searchsorted(self.days, due.dt.strftime("%Y-%m-%d"))
        self.growth = np.full((self.S, self.D), np.nan, "float32")
        for s, j, a, b in p.sort_values("j")[["symbol", "j", "pat", "old"]].itertuples(index=False):
            if s in self.SI and j < self.D and b > 0:
                self.growth[self.SI[s], j:j + 95] = a / b - 1
        m = np.nanmean(np.where(self.liq, self.r1, np.nan), axis=0)
        ix = np.cumprod(1 + np.nan_to_num(m))
        self.up = ix > pd.Series(ix).rolling(200, min_periods=200).mean().values

    # -------------------------------------------------------------- outcomes. In check mode they are shuffled HERE, before any signal sees them
    def outcome(self, h, ok):
        """bought at the next open, sold at the close h sessions after the signal; a share that stops trading is valued at its last close"""
        y = lead(self.last, h) / lead(self.O, 1) - 1
        y[~np.isfinite(y) | ~(ok & self.buy)] = np.nan
        y[np.abs(y) > 3] = np.nan
        if self.shuffle:
            for t in range(self.D):
                k = np.where(np.isfinite(y[:, t]))[0]
                y[k, t] = y[self.rng.permutation(k), t]
        return y

    def plant(self, y, a, size):
        if self.effect:
            y += self.effect * size * np.nan_to_num(pct(a, np.isfinite(y)) - .5)
        return y

    def verdict(self, nm, x, h, want, pays=None, extra_p=None):
        x = x.dropna()
        yr = pd.Series([self.days[int(t)][:4] for t in x.index], index=x.index)
        c, by, half = calibrated_nw(x, h), x.groupby(yr).mean(), len(x) // 2
        p = max(c["p_cal"], extra_p or 0)
        r = dict(test=nm, dates=len(x), independent=round(len(x) / h), mean=c["mean"], t=c["t_nw"], p=p, half1=x.iloc[:half].mean(), half2=x.iloc[half:].mean(),
                 years=f"{int((np.sign(by) == want).sum())}/{len(by)}", least=3.6 * abs(c["mean"] / c["t_nw"]) if c["t_nw"] else np.nan)
        r["steady"] = np.sign(c["mean"]) == want and np.sign(r["half1"]) == want and np.sign(r["half2"]) == want and (np.sign(by) == want).mean() >= .6
        if pays is not None and len(pays):
            q = calibrated_nw(pays.net, 1)
            r.update(net=q["mean"], net_t=q["t_nw"], net_p=q["p_cal"], own=pays.own.mean(), held=round(pays.n.mean()) if "n" in pays else 1)
            r["pays"] = q["mean"] > 0 and q["p_cal"] < .05 and pays.own.mean() > 0
        self.R.append(r)

    def model(self, y5, ok):
        """same trees with and without the futures and options inputs, refitted each January on earlier years"""
        c, cols = self.Cl, range(self.t0 + 5, self.D - 6)
        P, rng, dp, V = lag(c), self.Hi / self.Lo - 1, self.dp, self.V
        base = {"ret_1d": self.r1, **{f"ret_{k}d": self.ret(k) for k in (5, 20, 60, 120, 250)}, "mom_12_1": lag(c, 20) / lag(c, 250) - 1}
        for k in (20, 250):
            base[f"high_{k}"], base[f"low_{k}"] = c / roll(self.Hi, k, "max") - 1, c / roll(self.Lo, k, "min") - 1
        base.update(vol20=self.v20, range_5_20=self.rng5 / roll(rng, 20), range_1_20=rng / roll(rng, 20), vol_20=V / lag(roll(V, 20)), vol_5_60=roll(V, 5) / roll(V, 60),
                    in_range=(c - self.Lo) / (self.Hi - self.Lo), gap=self.O / P - 1, day=c / self.O - 1, max_day=roll(self.r1, 20, "max"), up10=roll(f4(self.r1 > 0), 10), size=np.log(self.adt),
                    dlv=dp, dlv_20=dp - lag(roll(dp, 20)), dlv_5_60=roll(dp, 5) - roll(dp, 60), ticket=self.tk / lag(roll(self.tk, 20)), trades=self.n / lag(roll(self.n, 20)))
        fno = dict(oi1=self.oi1, oi5=self.oi5, carry=self.carry, fvol=self.fvol / lag(roll(self.fvol, 20)), buildup=np.sign(self.r1) * self.oi1, share=self.share, iv=self.iv, iv_rv=self.iv / self.v20,
                   skew=self.sk, dskew=self.dsk5, div=self.div5, pcr=self.pcr, dpcr=self.dpc5, pcv=self.pcv)
        self.sizes = (len(base), len(fno))
        rows = np.array([(s, t) for t in cols for s in np.where(ok[:, t] & np.isfinite(y5[:, t]))[0]])
        s, t = rows.T
        xs = np.column_stack([pct(np.where(np.isfinite(a), a, np.nan), ok)[s, t] for a in (*base.values(), *fno.values())])
        y = y5[s, t]
        ex = y - pd.Series(y).groupby(t).transform("mean").values
        jobs, where = [], []
        for Y in range(2022, 2027):
            a = int(np.searchsorted(self.days, f"{Y}-01-01"))
            tr, te = t < a - 6, np.array([d[:4] == str(Y) for d in self.days])[t]
            lo_, hi_ = np.quantile(ex[tr], [.01, .99])
            for n in (len(base), xs.shape[1]):
                jobs.append((xs[tr][:, :n], np.clip(ex[tr], lo_, hi_), xs[te][:, :n]))
                where.append((te, n))
        out = {len(base): np.full(y5.shape, np.nan, "float32"), xs.shape[1]: np.full(y5.shape, np.nan, "float32")}
        with ProcessPoolExecutor(3) as pool:
            for (te, n), q in zip(where, pool.map(fit_year, jobs)):
                out[n][s[te], t[te]] = q
        return out[len(base)], out[xs.shape[1]]

    def go(self, shuffle, effect=0., seed=0, only=None):
        self.shuffle, self.effect, self.rng, self.R, D = shuffle, effect, np.random.default_rng(20261231 + seed), [], self.D
        fo, col5 = self.fo & self.liq, range(self.t0 + 21, D - 5)
        y5 = self.outcome(5, fo)
        busy = roll(self.rs, 6, "max", 1) > 0
        W = lambda k: only is None or k in only
        if W("S1"):
            sig = resid_by_date(self.dsk5, [self.r1, self.ret(5), self.v20], fo & ~busy, col5)
            y = self.plant(y5.copy(), sig, .01)
            ok = fo & np.isfinite(sig)
            self.verdict("S1 options turn bullish", spearman(sig, y, ok, col5), 5, 1, top_book(sig, y, ok, list(col5)[::5]))
        if W("S2"):
            sh, sig, y10 = {t: self.share[:, t] for t in self.eve}, np.full(self.Cl.shape, np.nan, "float32"), self.outcome(10, fo)
            for k in range(3, len(self.eve)):
                t = self.eve[k]
                sig[:, t] = (sh[t] - np.mean([sh[q] for q in self.eve[k - 3:k]], axis=0)) * np.sign(self.ret(20)[:, t])
            cols = [t for t in self.eve[3:] if t < D - 10]
            y = self.plant(y10, sig, .03)
            self.verdict("S2 rollover with the trend", spearman(sig, y, fo, cols), 1, 1, top_book(sig, y, fo, cols))
        if W("S3"):
            y = self.plant(y5.copy(), self.pcr, .03)
            a, b = self.model(y, fo)
            cols = [t for t in list(col5)[::5] if np.isfinite(b[:, t]).any()]
            ia, ib = spearman(a, y, fo, cols), spearman(b, y, fo, cols)
            self.verdict("S3 F&O inputs added to a model", ib - ia, 1, 1, top_book(b, y, fo, cols))
            self.note = f"S3 inputs {self.sizes[0]} price, volume and delivery + {self.sizes[1]} futures and options | rank IC without {ia.mean():+.4f}, with {ib.mean():+.4f} | net book without them {top_book(a, y, fo, cols).net.mean():+.3%}"
        if W("S4"):
            ok = self.recipe_ok & self.liq
            y = y5 + (effect * .01) * self.recipe if effect else y5
            self.verdict("S4 popular long build-up recipe", flag_book(self.recipe, y, ok, col5, 3).gross, 5, 1, flag_book(self.recipe, y, ok, list(col5)[::5], 3))
        if W("M1"):
            m = np.abs(y5 - np.nanmedian(y5, axis=0))
            sig = resid_by_date(self.iv, [self.v20, self.rng5, roll(self.r1, 60, "std")], fo, col5)
            self.verdict("M1 option price tells the size of the move", spearman(sig, self.plant(m, sig, .01), fo, col5), 5, 1)
        for nm, first, ok, flag in (("C1 trend template", "2012-01-01", self.trend_ok, self.trend),
                                    ("C2 growth leaders (CAN SLIM)", "2016-06-01", self.trend_ok & np.isfinite(self.growth), self.trend & (self.growth >= .25) & self.upvol & self.up[None, :])):
            if W(nm[:2]):
                cols = list(range(int(np.searchsorted(self.days, first)), D - 21, 20))
                y = self.outcome(20, ok)
                b = flag_book(flag, y + (effect * .02) * flag, ok, cols, 5)
                self.verdict(nm, b.gross, 1, 1, b)
                if not shuffle:
                    k = pct(lag(self.Cl, 20) / lag(self.Cl, 250) - 1, ok) >= .7
                    self.ref = getattr(self, "ref", "") + f"\n{nm}: plain 12-1 momentum, best 30%, same dates: net {flag_book(k, y, ok, list(b.index.astype(int)), 5).net.mean():+.3%}; periods held {len(b)} of {len(cols)}"
        if W("I1") or W("I2"):
            self.index_tests(W)
        return pd.DataFrame(self.R)

    def index_frame(self):
        n = pd.read_csv(C + "/nifty.csv").set_index("d").reindex(self.days[self.t0 - 25:])
        n["vix"] = pd.read_csv(C + "/vix.csv").drop_duplicates("d").set_index("d").vix
        for s in ("NIFTY", "BANKNIFTY"):
            f = self.fi[self.fi.symbol == s]
            m = f[["d", "e", "close"]].sort_values("d")
            m["prev"] = m.groupby("e").close.shift(1)
            near = m.merge(f[f.rk == 1][["d", "e"]], on=["d", "e"]).set_index("d")
            n[s + "_f"], n[s + "_x"] = near.close / near.prev - 1, f[(f.rk == 1)].assign(x=lambda t: t.e == t.d).set_index("d").x
            n[s + "_oi"] = matched(f, 1).set_index("d").chg
            o = self.oi_[self.oi_.symbol == s]
            for c, q in (("iv", "atm_iv"), ("pcr", "pcr_oi")):
                n[f"{s}_{c}"] = opt_change(o.assign(dte=o.dte + 3), q, 1).set_index("d").chg      # weekly contracts: 2 or more days left
        return n

    def index_tests(self, W):
        n = self.index_frame()
        o = n.open.values
        day = np.append(o[1:] / o[:-1] - 1, np.nan)                # open of session t to open of t+1
        if self.shuffle:
            k = np.where(np.isfinite(day))[0]
            day[k] = day[self.rng.permutation(k)]
        r, r5 = n.close.pct_change().values, n.close.pct_change(5).values
        base = self.t0 - 25

        def test(nm, sig, h, want):
            s = pd.Series(sig)
            s = (s - s.mean()) / s.std()
            d = day + (self.effect * .25 * np.nanstd(day) / h ** .5) * s.shift(1).rolling(h, min_periods=1).sum().fillna(0).values if self.effect else day
            cum = np.concatenate([[0], np.cumsum(np.log1p(np.nan_to_num(d)))])
            y = np.full(len(d), np.nan)
            for t in range(len(d) - h - 1):
                if np.isfinite(d[t + 1:t + 1 + h]).all():
                    y[t] = np.exp(cum[t + 1 + h] - cum[t + 1]) - 1
            ok = np.isfinite(s.values) & np.isfinite(y)
            sv, yv = s.values[ok], y[ok] - y[ok].mean()
            pos = np.sign(sv)
            step = np.arange(0, ok.sum(), h)
            dpos = np.abs(np.diff(pos[step], prepend=0))
            pays = pd.DataFrame({"net": (pos[step] - pos.mean()) * y[ok][step] - dpos * .00072, "own": pos[step] * y[ok][step] - dpos * .00072}, index=np.where(ok)[0][step] + base)
            self.verdict(nm, pd.Series(sv * yv / yv.std(), index=np.where(ok)[0] + base), h, want, pays, shift_p(sv, yv))

        if W("I1"):
            x = n.NIFTY_x.fillna(False).astype(bool)
            sig = np.where(x | x.shift(1, fill_value=False), np.nan, np.sign(r) * n.NIFTY_oi)
            test("I1 Nifty futures build-up", ols_resid(sig, np.column_stack([r, r5])), 1, 1)
        if W("I2"):
            rv = pd.Series(r).rolling(20).std().values * 250 ** .5 * 100
            test("I2 Nifty fear premium (VIX above real)", n.vix.values - rv, 20, 1)

    # -------------------------------------------------------------- what moves together: described, not judged. Real run only
    def describe(self):
        P, D = lag(self.Cl), self.D
        when = {"5 days before": lag(self.ret(5), 1), "same day": self.r1, "overnight gap": lead(self.O, 1) / self.Cl - 1, "next day, open to close": lead(self.Cl, 1) / lead(self.O, 1) - 1,
                "next open to day 5": lead(self.Cl, 5) / lead(self.O, 1) - 1, "size of same-day move": np.abs(self.r1)}
        what = {"futures open interest, change": self.oi1, "futures premium next/near, change": self.carry - lag(self.carry), "option fear (ATM IV), change": self.div1,
                "calls dearer than puts, change": self.dsk1, "put/call open interest, change": self.dpc1}
        ok, cols = self.fo & self.liq, range(self.t0 + 5, D - 6)
        t = pd.DataFrame({b: {a: spearman(x, y, ok, cols).mean() for a, x in what.items()} for b, y in when.items()})
        print("\nSTOCKS: average daily rank correlation of each change with the share's return\n" + t.round(3).to_string())
        q = {}
        for nm, m in (("price up, OI up (long build-up)", (self.r1 > 0) & (self.oi1 > 0)), ("price down, OI up (short build-up)", (self.r1 < 0) & (self.oi1 > 0)),
                      ("price up, OI down (short covering)", (self.r1 > 0) & (self.oi1 < 0)), ("price down, OI down (long unwinding)", (self.r1 < 0) & (self.oi1 < 0))):
            m = m & ok
            q[nm] = {"share of days": m[:, self.t0:].sum() / (ok & np.isfinite(self.oi1) & np.isfinite(self.r1))[:, self.t0:].sum(), "same-day move": np.nanmean(self.r1[m])}
        print("\n" + pd.DataFrame(q).T.round(4).to_string())
        n = self.index_frame()
        for s in ("NIFTY", "BANKNIFTY"):
            f = n[s + "_f"]
            w = {"5 days before": f.rolling(5).sum().shift(1), "same day": f, "next day": f.shift(-1), "next 5 days": f.rolling(5).sum().shift(-5), "size of same-day move": f.abs()}
            a = {"futures open interest, change": n[s + "_oi"], "option fear (ATM IV), change": n[s + "_iv"], "put/call open interest, change": n[s + "_pcr"], "India VIX, % change": n.vix.pct_change(),
                 "build-up (OI change x direction)": n[s + "_oi"] * np.sign(f)}
            print(f"\n{s} (near future, close to close): correlation over {f.notna().sum()} sessions\n" + pd.DataFrame({b: {k: v.corr(y, method='spearman') for k, v in a.items()} for b, y in w.items()}).round(3).to_string())
            print("  a correlation beyond about +-%.3f differs from zero" % (2 / f.notna().sum() ** .5))


def show(r, money=True):
    r = r.copy()
    r["counted"] = holm(r.p.fillna(1).tolist())
    r["verdict"] = np.where(r.counted & r.steady, np.where(r.get("pays", False) == True, "PASS", np.where(r.net.isna(), "PASS (size only)", "ORDERS, DOES NOT PAY")), "FAIL")  # noqa: E712
    f = r[["test", "dates", "independent", "mean", "t", "p", "half1", "half2", "years", "least", "net", "net_t", "net_p", "own", "held", "verdict"]]
    print(f.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    return r


def main():
    pd.set_option("display.width", 260)
    if MODE == "panel":
        return panel()
    s = Study()
    if MODE == "check":
        ok = s.trend_ok
        print("names a day: F&O", round((s.fo & s.liq)[:, s.t0:].sum(0).mean()), "| change in call-put gap known", round((np.isfinite(s.dsk5) & s.fo)[:, s.t0:].sum(0).mean()), "| recipe matches", round((s.recipe & s.recipe_ok & s.liq)[:, s.t0:].sum(0).mean(), 1),
              "| trend template", round((s.trend & ok)[:, 400:].sum(0).mean()), "of", round(ok[:, 400:].sum(0).mean()), "| profit growth known since 2016", round((ok & np.isfinite(s.growth))[:, 1400:].sum(0).mean()), "| expiry eves", len(s.eve))
        n = s.index_frame()
        print("same-day correlation of NIFTY with India VIX", round(n.close.pct_change().corr(n.vix.pct_change()), 2), "| with its own future", round(n.close.pct_change().corr(n.NIFTY_f), 3))
        part = sys.argv[4] if len(sys.argv) > 4 else "abc"            # the three parts can run side by side
        if "a" in part:
            print("\nSHUFFLED returns: nothing may pass")
            show(s.go(True))
        if "b" in part:
            print("\nSHUFFLED returns, 6 more seeds, all tests but the model: number passing the count of 8")
            c = [show_quiet(s.go(True, seed=k, only={"S1", "S2", "S4", "M1", "C1", "C2", "I1", "I2"})) for k in range(1, 7)]
            print(c)
        if "c" in part:
            print("\nSHUFFLED returns with a PLANTED effect: every test must find it")
            show(s.go(True, 1.))
    elif MODE == "run":
        r = show(s.go(False))
        print("\n" + s.note + s.ref)
        r.to_csv(C + "/result.csv", index=False)
        s.describe()


def show_quiet(r):
    return int((np.array(holm(r.p.fillna(1).tolist())) & r.steady.values).sum())


if __name__ == "__main__":
    main()
