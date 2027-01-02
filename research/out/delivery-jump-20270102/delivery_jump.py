"""Does a jump in delivered shares mean something different when the price rises sharply, falls sharply or barely moves?
Rules: docs/audits/2027-01-02-delivery-jump-preregistration.md. Read-only. Run from the repository root.

    python delivery_jump.py fill    <panel.npz> <labels.csv> <dp.npy>    add the 2011-2020 delivery files to the panel's own 2021-2026 figures, and check the join
    python delivery_jump.py count   <panel.npz> <labels.csv> <dp.npy>    signals a day, no return read
    python delivery_jump.py balance <panel.npz> <labels.csv> <dp.npy>    how alike signals and similar shares are, no later return read
    python delivery_jump.py check   <panel.npz> <labels.csv> <dp.npy> [0.01]   stand-in shares only, optionally with a planted rise
    python delivery_jump.py dry     <panel.npz> <labels.csv> <dp.npy>    real signals, each day's returns dealt out at random
    python shuffles.py              <panel.npz> <labels.csv> <dp.npy>    is the t-value honest
    python delivery_jump.py run     <panel.npz> <labels.csv> <dp.npy>    the one real run
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path[:0] = ["src/server", "research/out/swingedge-ideas-20270102"]
from signal_eval import holm  # noqa: E402
from study import COST, DRAWS, HS, clip, lag, load, nw, ret  # noqa: E402

MTO = "C:/Users/amitk/nse-bhav-archive/mto"
JUMP, CALM = 3.0, 2.0                       # times the average of the 5 sessions before
GROUPS = {"up": (.03, np.inf), "down": (-np.inf, -.03), "flat": (-.01, .01)}   # the day's move less the average counted share's
BACK = {"up": 60, "down": 60, "flat": 5}    # sessions, besides the day itself, that similar shares may come from: sharp moves are rare on any one day
K, MINPOOL, MAIN, SPLIT = 20, 40, 5, "2021-01-01"
# day's move in points; then ranks of 5- and 126-session return, volatility, traded value, correlation with the market
WEIGHT = np.array([.40, 1, 1, 2, 1, 2], "float32")
CALIPER = np.array([0.5, .25, .25, .20, .25, .15], "float32")
SPREAD = {"up": 1.12, "down": 1.06, "flat": 1.0}    # shuffles.py: how much too wide t is when days share comparison shares
NAMES = ("day's move, points", "5 sessions", "126 sessions", "volatility", "traded value", "market correlation")


def one_file(d):
    q = f"{MTO}/{d}.dat"
    out = []
    if os.path.exists(q):
        for ln in open(q, encoding="utf-8", errors="replace"):
            w = [v.strip() for v in ln.split(",")]
            if len(w) >= 7 and w[0] == "20" and w[3] == "EQ":
                out.append((w[2], float(w[4]), float(w[5])))
    return d, out


def fill(panel, out):
    z = np.load(panel, allow_pickle=True)
    days, syms, dp, V, L = z["days"].astype(str), z["syms"].astype(str), z["dp"].copy(), z["V"], z["liq"]
    S = {s: i for i, s in enumerate(syms)}
    traded = np.full(dp.shape, np.nan, "float32")
    with ProcessPoolExecutor(4) as ex:
        for t, (_, rows) in enumerate(ex.map(one_file, [d if d < "2021" else "none" for d in days], chunksize=100)):
            for s, q, v in rows:
                if s in S and q > 0:
                    dp[S[s], t], traded[S[s], t] = 100 * v / q, q
    np.save(out, dp)
    r = np.log(traded / V)
    step = np.abs(np.diff(r, axis=1))[L[:, 1:]]
    step = step[np.isfinite(step)]
    print(f"2011-2020, traded shares in the delivery file against the price file: same scale from one day to the next on {np.mean(step < .001):.3%} of {len(step)} share-days (a split or a correction moves it)")
    for y in range(2010, 2027):
        k = np.char.startswith(days, str(y))
        print(f"{y}: delivery known on {np.isfinite(dp[:, k])[L[:, k]].mean():.1%} of liquid share-days, median {np.nanmedian(dp[:, k][L[:, k]]):.1f}%")


def prepare(panel, labels, dpf):
    p = load(panel, labels)
    V, dp = np.load(panel, allow_pickle=True)["V"].astype("float32"), np.load(dpf)
    q = V * dp / 100

    def times(a):
        b = np.stack([lag(a, n) for n in range(1, 6)])
        b = np.where(np.isfinite(b).all(0) & (b > 0).all(0), b.mean(0), np.nan)   # all five sessions, in the ordinary (EQ) series
        return a / b
    with np.errstate(all="ignore"):
        p["jump"], p["vjump"] = times(q), times(V)
    p["over"] = p["r"] - p["mkt"]
    p["ok"] = p["ok"] & np.isfinite(p["jump"]) & np.isfinite(p["over"])
    return p


def groups(p, t, kind="delivery", level=JUMP):
    """signals, comparison pool and everybody counted, by the day's move"""
    u = np.where(p["ok"][:, t])[0]
    o, j, v = p["over"][u, t], p["jump"][u, t], p["vjump"][u, t]
    hit = j >= level if kind == "delivery" else (v >= level) & (j < CALM)
    calm = (j < CALM) & ((v < CALM) if kind == "volume" else True)
    for g, (a, b) in GROUPS.items():
        k = (o >= a) & (o <= b)
        yield g, u[k & hit], u[k & calm], u


def features(p, t, u):
    F = np.full((len(p["syms"]), 6), np.nan, "float32")
    F[u, 0] = p["over"][u, t] * 100
    F[u, 1:] = pd.DataFrame(p["like"][1:, :, t][:, u].T).rank(pct=True).values
    return F


def similar(F, who, P, pool):
    """F, P: inputs of the signals and of the pool; who, pool: share numbers. Never the same share."""
    D = (((F[:, None] - P[None]) * WEIGHT) ** 2).sum(2)
    D[who[:, None] == pool[None]] = np.inf
    N = np.argpartition(D, K, axis=1)[:, :K]
    return (np.abs(F - P[N].mean(1)) <= CALIPER).all(1), N


def dates(p):
    return range(190, len(p["days"]) - 2 - max(HS))


def walk(p, kind="delivery", level=JUMP, returns=None):
    """one (group, day, signals, their inputs, the pool, its inputs, its returns) at a time; pool: calm shares with a like move on the day and the sessions before it"""
    past = {g: [] for g in GROUPS}
    for t in range(dates(p)[0] - max(BACK.values()), dates(p)[-1] + 1):
        G = list(groups(p, t, kind, level))
        F = features(p, t, G[0][3])
        Y = returns(t, G[0][3]) if returns else None
        for g, sig, calm, u in G:
            past[g].append((calm, F[calm], Y[calm] if returns else None))
            del past[g][:-(BACK[g] + 1)]
            if t >= dates(p)[0] and len(sig):
                pool, P = (np.concatenate([a[i] for a in past[g]]) for i in (0, 1))
                if len(pool) >= MINPOOL:
                    yield g, t, sig, F[sig], pool, P, Y, np.concatenate([a[2] for a in past[g]]) if returns else None, u


def collect(p, mode, plant=0., seed=0, kind="delivery", level=JUMP):
    """one row a day; every return is less the average counted share's over the same sessions. x: matched signals less their similar shares, a: every signal"""
    rng = np.random.default_rng(seed)
    rows, draws = {g: [] for g in GROUPS}, {g: [] for g in GROUPS}
    H = range(len(HS))

    def returns(t, u):
        R = np.stack([ret(p, t, h) for h in HS], 1)
        if mode == "dry":
            v = np.full_like(R, np.nan)
            v[u] = R[u[rng.permutation(len(u))]]
            R = v
        if mode == "check":               # only calm shares keep their returns
            hide = np.ones(len(R), bool)
            hide[u[p["jump"][u, t] < CALM]] = False
            R[hide] = np.nan
        Y = clip(R)
        return np.stack([Y - np.nanmean(Y[u], 0), R - np.nanmean(R[u], 0), Y], 2)
    for g, t, sig, F, pool, P, Y, Q, u in walk(p, kind, level, returns):
        near, N = similar(F, sig, P, pool)
        y = Y[sig]
        if mode == "check":               # a similar share takes the signal's place and is matched afresh
            j = N[near][np.arange(near.sum()), rng.integers(0, K, near.sum())]
            if not len(j):
                continue
            near, N = similar(P[j], pool[j], P, pool)
            y, sig = Q[j], pool[j]
        if not near.any():
            continue
        y = y + np.array([plant, plant, plant])
        x = y[near] - np.nanmean(Q[N[near]], 1)
        row = {"date": p["days"][t], "n": len(sig), "m": int(near.sum())}
        big = (p["adt"][sig, t] >= 5e8) & (mode != "check")    # a stand-in may come from an earlier day, when its size was not yet known
        for i, h in zip(H, HS):
            row[f"x{h}"], row[f"raw{h}"], row[f"a{h}"], row[f"own{h}"] = np.nanmean(x[:, i, 0]), np.nanmean(x[:, i, 1]), np.nanmean(y[:, i, 0]), np.nanmean(y[:, i, 2])
            o, e = y[:, i, 2], Y[u, i, 2]
            row[f"win{h}"], row[f"wa{h}"] = np.nanmean((o > COST)[np.isfinite(o)]), np.nanmean((e > COST)[np.isfinite(e)])
            row[f"big{h}"] = np.nanmean(y[big, i, 0]) if big.any() else np.nan
        q = Q[N[near], HS.index(MAIN), 0]                                   # any one of the 20 against the other 19
        q = (q - np.nanmean(q, 1, keepdims=True)) * K / (K - 1)
        draws[g].append(np.nanmean(q[np.arange(len(q))[:, None], rng.integers(0, K, (len(q), DRAWS))], axis=0))
        rows[g].append(row)
    return {g: pd.DataFrame(v) for g, v in rows.items()}, {g: np.array(v) for g, v in draws.items()}


def report(g, d, dr):
    h = MAIN
    a, b = nw(d[f"x{h}"], h, "peer"), nw(d[f"a{h}"] - COST, h, "peer")
    a["p"] = max(a["p"], float(2 * norm.sf(abs(a["t"]) / SPREAD[g])))
    m = np.nanmean(dr, axis=0)
    early, late = d[d.date < SPLIT][f"x{h}"], d[d.date >= SPLIT][f"x{h}"]
    ea, la = (nw(x, h, "peer") for x in (early, late))
    beat = np.mean(m >= a["mean"]) if a["mean"] > 0 else np.mean(m <= a["mean"])
    print(f"{g}: {len(d)} days ({len(d) / h:.0f} separate windows), {int(d.n.sum())} signals of which {int(d.m.sum())} have {K} similar shares, median {d.n.median():.0f} a day, {d.date.min()} to {d.date.max()}")
    print(f"   less similar shares {a['mean']:+.3%} (t {a['t']:.2f}, p {a['p']:.4f}) | unlimited {d[f'raw{h}'].mean():+.3%} | 2011-2020 {ea['mean']:+.3%} (t {ea['t']:.2f}, {len(early)} days), 2021-2026 {la['mean']:+.3%} (t {la['t']:.2f}, {len(late)} days)")
    print(f"   less the average share {d[f'a{h}'].mean():+.3%}, after 0.50% {b['mean']:+.3%} (t {b['t']:.2f}), after 0.30% {b['mean'] + .002:+.3%} | own return after 0.50% {d[f'own{h}'].mean() - COST:+.3%}")
    print(f"   trades above cost {d[f'win{h}'].mean():.1%}, any share {d[f'wa{h}'].mean():.1%} | one of the similar shares instead does as well in {beat:.1%} of 1,000 draws | detects half the time about {2.4 * abs(a['mean'] / a['t']) if a['t'] else np.nan:.3%}")
    return {"m": a["mean"], "p": a["p"], "same": np.sign(ea["mean"]) == np.sign(la["mean"]) == np.sign(a["mean"]) == np.sign(d[f"a{h}"].mean()), "beat": beat,
            "net": b["mean"], "net_t": b["t"], "eff": len(d) / h}


def verdicts(R):
    for (k, r), h in zip(R.items(), holm([r["p"] for r in R.values()])):
        good = h and r["same"] and r["beat"] <= .025
        v = ("LOW-DATA" if r["eff"] < 20 else "FAIL, not proven" if not good
             else ("PASS (buy)" if r["net_t"] >= 1.96 and r["net"] > 0 else "RISES, DOES NOT PAY") if r["m"] > 0
             else ("PASS (avoid)" if r["m"] <= -.003 else "FALLS, TOO LITTLE TO MATTER"))
        print(f"VERDICT {k}: {v} (Holm {'yes' if h else 'no'}, same sign everywhere {'yes' if r['same'] else 'no'})")


def reference(name, D):
    print(f"-- {name}, for reference, cannot pass")
    for g, d in D.items():
        if len(d) < 40:
            print(f"   {g}: {len(d)} days, too few")
            continue
        s = [nw(d[f"x{h}"], h, "peer") for h in HS]
        print(f"   {g} ({len(d)} days, {int(d.n.sum())} signals), less similar: " + ", ".join(f"{h} sessions {a['mean']:+.2%} (t {a['t']:.1f})" for h, a in zip(HS, s))
              + f" | less average, 5 sessions {d.a5.mean():+.2%} | Rs 50 cr a day or more {d.big5.mean():+.2%} on {d.big5.notna().sum()} days")


def contrast(D):
    x = {g: d.set_index("date").x5 for g, d in D.items()}
    for a, b in (("up", "down"), ("up", "flat"), ("down", "flat")):
        k = nw((x[a] - x[b]).dropna(), MAIN, "peer")
        print(f"   {a} less {b}, days with both ({(x[a] - x[b]).notna().sum()}): {k['mean']:+.3%} (t {k['t']:.2f}, p {k['p']:.4f})")


def count(p):
    for level in (3., 5.):
        r = [(p["days"][t][:4], g, len(s), len(c)) for g, t, s, _, c, *_ in walk(p, level=level)]
        d = pd.DataFrame(r, columns=["y", "g", "s", "c"])
        print(f"== {level:.0f} times or more: days with a signal / signals / median shares to compare with")
        print(d.groupby(["y", "g"]).agg(n=("s", "size"), s=("s", "sum"), c=("c", "median")).apply(lambda r: f"{r.n:.0f} / {r.s:.0f} / {r.c:.0f}", axis=1).unstack().to_string())


def balance(p):
    for kind in ("delivery", "volume"):
        G = []
        for g, t, sig, F, pool, P, *_ in walk(p, kind):
            near, N = similar(F, sig, P, pool)
            G += [[g, p["days"][t] < SPLIT, k, *(f - P[n].mean(0)), *(f - P.mean(0)), f[0]] for f, n, k in zip(F, N, near)]
        d = pd.DataFrame(G)
        print(f"== {kind} jump of {JUMP:.0f} times or more")
        for g in GROUPS:
            for lab, k in (("2011-2020", True), ("2021-2026", False)):
                m = d[(d[0] == g) & (d[1] == k)]
                a = m[m[2]].iloc[:, 3:].mean()
                print(f"{g:5}{lab}: {len(m)} signals, {m[2].mean():.1%} with a fair comparison | gap after matching " + ", ".join(f"{n} {a.iloc[i]:+.3f}" for i, n in enumerate(NAMES))
                      + " | before " + ", ".join(f"{a.iloc[i + 6]:+.2f}" for i in range(6)) + f" | average move of all {m[15].mean():+.1f}, of matched ones {a.iloc[12]:+.1f}")


def job(a):
    return collect(prepare(*a[0]), *a[1:])


def main():
    mode, *files = sys.argv[1:5]
    plant = float(sys.argv[5]) if len(sys.argv) > 5 else 0.
    assert mode in ("fill", "count", "balance", "check", "dry", "run")
    if mode == "fill":
        return fill(files[0], files[2])
    if mode in ("count", "balance"):
        return {"count": count, "balance": balance}[mode](prepare(*files))
    print({"check": f"STAND-INS, not a result, planted {plant:.1%}", "dry": "RETURNS DEALT AT RANDOM, not a result", "run": "REAL RUN"}[mode], flush=True)
    jobs = [(files, mode, plant)] + ([(files, mode, plant, 0, "delivery", 5.0), (files, mode, plant, 0, "volume")] if mode != "check" else [])
    with ProcessPoolExecutor(3) as ex:
        out = list(ex.map(job, jobs))
    D, dr = out[0]
    verdicts({g: report(g, D[g], dr[g]) for g in GROUPS})
    print("-- does the direction matter? for reference")
    contrast(D)
    for name, (d, _) in zip((f"{JUMP:.0f} times or more", "5 times or more", f"{JUMP:.0f} times the usual volume without a delivery jump"), out):
        reference(name, d)
    for g in GROUPS:
        y = D[g].groupby(D[g].date.str[:4]).x5.agg(["mean", "size"])
        print(f"   {g} by year, 5 sessions, less similar: " + ", ".join(f"{i} {v['mean']:+.2%} ({int(v['size'])})" for i, v in y.iterrows()))


if __name__ == "__main__":
    main()
