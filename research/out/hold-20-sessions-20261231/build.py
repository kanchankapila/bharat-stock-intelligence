"""Inputs and 20-session returns for every liquid NSE share, 2011-2026, dead companies included. Read-only.
    python build.py <folder with shares.pkl and factors.pkl> <output.npz>
shares.pkl and factors.pkl come from research/out/edge-diagnosis-20261228/share_cache.py; the share, delivery and futures files from NSE's daily archive.
Price chain and inputs are those of futures_test.py in the same folder (options, insider and results have no history before 2021)."""
import glob
import os
import re
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
A, H, STEP = "C:/Users/amitk/nse-bhav-archive", 20, 5
# The daily files carry ISINs for 2012-2020 only, so funds that first traded later are known by name. The companies are the names the pattern catches by mistake.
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


def delivery(q):
    r = []
    for ln in open(q, encoding="utf-8"):
        w = ln.strip().split(",")
        if len(w) >= 7 and w[0] == "20" and w[3].strip() == "EQ":
            try:
                r.append((w[2].strip(), float(w[6])))
            except ValueError:
                pass
    return os.path.basename(q)[:10], r


def futures(q):
    """near close, next close, open interest and volume of the two nearest contracts, by symbol"""
    t = pd.read_csv(q, usecols=["symbol", "expiry", "close", "vol", "oi"]).sort_values(["symbol", "expiry"])
    t["rk"] = t.groupby("symbol").cumcount()
    t = t[t.rk < 2]
    g = t.groupby("symbol")
    near, nxt = (t[t.rk == k].set_index("symbol").close for k in (0, 1))
    return os.path.basename(q)[:10], pd.DataFrame({"near": near, "nxt": nxt, "oi": g.oi.sum(), "fv": g.vol.sum()}).reset_index()


def main():
    T, out = sys.argv[1:3]
    x = pd.read_pickle(T + "/shares.pkl")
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
    del x, a, b, k
    adt = roll(M["val"], 20, "median", 15)
    k = np.nanmax(np.nan_to_num(adt), axis=1) >= 5e7
    adt, syms, M = adt[k], syms[k], {c: v[k] for c, v in M.items()}
    SI, sh = {s: i for i, s in enumerate(syms)}, (len(syms), len(days))

    f = pd.read_pickle(T + "/factors.pkl")
    f["factor"] = f.factor.astype(float)
    f = f[(f.factor > 0) & f.symbol.isin(SI) & f.date.isin(DI)].groupby(["symbol", "date"], as_index=False).factor.prod()
    F1 = np.ones(sh, "float32")
    F1[f.symbol.map(SI), f.date.map(DI)] = f.factor
    o, pc = np.where(M["o"] > 0, M["o"], np.nan), np.where(M["pc"] > 0, M["pc"], np.nan)
    near = (F1 != 1) & (np.abs(np.log(o / (pc * F1))) < np.abs(np.log(o / pc)))
    p2 = np.where(near, pc * F1, pc)
    cut = (o / p2 < .795) | (o / p2 > 1.3)
    gap = np.cumsum(np.where(cut, np.log(np.where(cut, o / p2, 1)), 0), axis=1)     # unexplained overnight moves the chain leaves out
    lost = [(syms[a], days[b], round(float(o[a, b] / p2[a, b]), 3)) for a, b in zip(*np.where(cut))]
    lost_at = np.array(np.where(cut)).T
    p2 = np.where(cut, o, p2)
    lr = np.log(np.where(M["c"] > 0, M["c"], np.nan) / p2)
    K = np.exp(np.cumsum(np.nan_to_num(lr.astype("float64")), axis=1)) / M["c"]
    Cl, O, Hi, Lo, V = (f4(v) for v in (M["c"] * K, M["o"] * K, M["h"] * K, M["l"] * K, M["v"] / K))
    bad = ~((O > 0) & (Hi > 0) & (Lo > 0))
    O[bad] = Hi[bad] = Lo[bad] = np.nan
    liq = (adt >= 5e7) & (M["c"] >= 15)
    print("shares", sh[0], "sessions", sh[1], days[0], days[-1], "| recorded splits used", int(near.sum()), "| chain restarted", int(cut.sum()), "of which liquid", int((cut & liq).sum()))
    print("unexplained overnight moves left out, liquid shares:", ", ".join(f"{w[0]} {w[1]} x{w[2]}" for w, (a, b) in zip(lost, lost_at) if liq[a, b]))
    del F1, o, pc, p2, lr, K, near, cut, bad

    W = {c: np.full(sh, np.nan, "float32") for c in ("near", "nxt", "oi", "fv")}
    with ProcessPoolExecutor(4) as ex:
        for d, r in ex.map(delivery, sorted(glob.glob(A + "/mto/*.dat")), chunksize=50):
            if d in DI:
                r = [(SI[s], v) for s, v in r if s in SI]
                M["dp"][[s for s, _ in r], DI[d]] = [v for _, v in r]
        for d, t in ex.map(futures, sorted(glob.glob(A + "/fo/*.csv")), chunksize=50):
            if d in DI:
                t = t[t.symbol.isin(SI)]
                for c in W:
                    W[c][t.symbol.map(SI).values, DI[d]] = t[c].values

    steps = np.arange(255, sh[1] - H - 1, STEP)
    P = lag(Cl)
    r1 = Cl / P - 1
    r1[np.abs(r1) > .35] = np.nan
    names, X = [], []

    def put(nm, a):
        a = f4(a[:, steps])
        a[~np.isfinite(a)] = np.nan
        names.append(nm)
        X.append(a)

    put("ret_1d", r1)
    for q in (5, 20, 60, 120, 250):
        a = Cl / lag(Cl, q) - 1
        a[np.abs(a) > 5] = np.nan
        put(f"ret_{q}d", a)
    put("mom_12_1", lag(Cl, 20) / lag(Cl, 250) - 1)
    for q in (20, 250):
        put(f"dist_high_{q}d", Cl / roll(Hi, q, "max") - 1)
        put(f"dist_low_{q}d", Cl / roll(Lo, q, "min") - 1)
    g = Hi / Lo - 1
    g20 = roll(g, 20)
    put("volatility_20d", roll(r1, 20, "std"))
    put("range_5_over_20", roll(g, 5) / g20)
    put("range_today_over_20", g / g20)
    put("volume_over_20d", V / lag(roll(V, 20)))
    put("volume_5_over_60", roll(V, 5) / roll(V, 60))
    put("close_in_range", (Cl - Lo) / (Hi - Lo))
    put("gap", O / P - 1)
    put("day_move", Cl / O - 1)
    put("max_day_20d", roll(r1, 20, "max"))
    put("up_days_10", roll(f4(r1 > 0), 10))
    put("log_traded_value", np.log(adt))
    dp, tk = M["dp"], M["val"] / M["n"]
    put("delivery_pct", dp)
    put("delivery_vs_20d", dp - lag(roll(dp, 20)))
    put("delivery_5_vs_60", roll(dp, 5) - roll(dp, 60))
    put("ticket_over_20d", tk / lag(roll(tk, 20)))
    put("trades_over_20d", M["n"] / lag(roll(M["n"], 20)))
    c1 = W["oi"] / lag(W["oi"]) - 1
    put("fut_oi_chg_1d", c1)
    put("fut_oi_chg_5d", W["oi"] / lag(W["oi"], 5) - 1)
    put("fut_carry", W["nxt"] / W["near"] - 1)
    put("fut_volume_over_20d", W["fv"] / lag(roll(W["fv"], 20)))
    put("fut_buildup", np.sign(r1) * c1)
    del M, W, V, g, g20, dp, tk, c1

    last = f4(pd.DataFrame(Cl.T).ffill(limit=H + 1).values.T)      # a share that stops trading is valued at its last close
    rows = []
    for j, i in enumerate(steps):
        out_px = np.where(np.isfinite(O[:, i + H + 1]), O[:, i + H + 1], last[:, i + H + 1])   # ranked on the close of i, bought and sold at the next open
        y = out_px / O[:, i + 1] - 1
        y_raw = (1 + y) * np.exp(gap[:, i + H + 1] - gap[:, i + 1]) - 1
        m = np.where(liq[:, i] & np.isfinite(y))[0]
        locked = (Hi[m, i + 1] == Lo[m, i + 1]) | ((O[m, i + 1] / Cl[m, i] - 1 >= .045) & (O[m, i + 1] >= Hi[m, i + 1] * .9999))
        ranks = pd.DataFrame(np.column_stack([a[m, j] for a in X])).rank(pct=True).values
        rows.append((np.full(len(m), j), m, f4(ranks), f4(y[m]), locked, adt[m, i], np.isfinite(O[m, i + H + 1]), f4(y_raw[m])))
    j, s, xs, y, locked, ad, alive, y_raw = (np.concatenate(v) for v in zip(*rows))
    np.savez(out, j=j, s=s, x=xs, y=y, y_raw=y_raw, locked=locked, adt=ad, alive=alive, day=days[steps], step=steps, feats=names, syms=syms)
    c = pd.Series(j).groupby(j).size().groupby(pd.Series(days[steps]).str[:4]).median().astype(int)
    print("rows", len(j), "inputs", len(names), "| rows holding through a left-out move", int((np.abs(y_raw - y) > 1e-6).sum()), "| liquid shares a session by year", c.to_dict())
    print("could not be bought (locked at the open)", f"{locked.mean():.2%}", "| no opening price on the selling day", f"{(~alive).mean():.2%}")
    print("missing share of an input", {n: round(float(np.isnan(xs[:, k]).mean()), 2) for k, n in enumerate(names) if np.isnan(xs[:, k]).mean() > .05})


if __name__ == "__main__":
    main()
