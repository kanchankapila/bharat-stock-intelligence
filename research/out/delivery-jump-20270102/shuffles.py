"""Is the t-value honest when days share comparison shares? 200 deals of each day's returns at random among the counted shares; a fair t has spread 1 and passes 1.96 in 5% of deals.
python shuffles.py <panel.npz> <labels.csv> <dp.npy>      Real returns reach their own share in no deal; nothing real is printed."""
import sys

import numpy as np
import pandas as pd

import delivery_jump as D

p = D.prepare(*sys.argv[1:4])
h = D.MAIN
T = len(p["days"])
E = np.full(p["r"].shape, np.nan, "float32")
U = {}
for t in range(D.dates(p)[0] - max(D.BACK.values()), T - h - 1):
    u = np.where(p["ok"][:, t])[0]
    y = D.clip(D.ret(p, t, h))[u]
    E[u, t], U[t] = y - np.nanmean(y), u
M, hist = {g: [] for g in D.GROUPS}, {g: [] for g in D.GROUPS}
for g, t, sig, F, pool, P, _, _, _ in D.walk(p):
    # which session each pool row came from: the pool is the calm shares of the sessions before, oldest first
    hist[g] = [(s, n) for s, n in hist[g] if s >= t - D.BACK[g]]
    done = hist[g][-1][0] if hist[g] else t - D.BACK[g] - 1
    for s in range(max(done + 1, D.dates(p)[0] - max(D.BACK.values())), t + 1):
        hist[g].append((s, len(next(c for k, _, c, _ in D.groups(p, s) if k == g))))
    day = np.repeat([s for s, _ in hist[g]], [n for _, n in hist[g]])
    assert len(day) == len(pool)
    near, N = D.similar(F, sig, P, pool)
    for i, n in zip(sig[near], N[near]):
        M[g].append((t, i, pool[n], day[n]))
M = {g: [np.array(a) for a in zip(*v)] for g, v in M.items()}
print("matched signals", {g: len(v[0]) for g, v in M.items()}, flush=True)


def nwt(x, lag):
    x = x - 0
    e = x - x.mean()
    v = e @ e + 2 * sum((1 - k / (lag + 1)) * (e[k:] @ e[:-k]) for k in range(1, lag + 1))
    return x.mean() / np.sqrt(v) * len(x)


rng, R = np.random.default_rng(0), []
for b in range(200):
    Y = np.full_like(E, np.nan)
    for t, u in U.items():
        Y[u, t] = E[rng.permutation(u), t]
    for g, (t, i, mi, md) in M.items():
        x = pd.Series(Y[i, t] - np.nanmean(Y[mi, md], 1)).groupby(t).mean().dropna().values
        R.append((g, x.mean(), nwt(x, 5), nwt(x, 20), nwt(x, 60)))
d = pd.DataFrame(R, columns=["group", "mean", "lag 5", "lag 20", "lag 60"])
for g, k in d.groupby("group"):
    print(g, f"mean over deals {k['mean'].mean():+.4%} (spread {k['mean'].std():.3%})", {c: f"t spread {k[c].std():.2f}, |t|>1.96 in {np.mean(k[c].abs() > 1.96):.1%}" for c in ("lag 5", "lag 20", "lag 60")})
