"""Nothing after day t may change day t's signals or matches, and the jump must agree with a plain re-count. python selftest.py <panel.npz> <labels.csv> <dp.npy>"""
import sys

import numpy as np

import delivery_jump as D

p = D.prepare(*sys.argv[1:4])
z = np.load(sys.argv[1], allow_pickle=True)
raw, dp = {k: z[k] for k in ("V", "Cl")}, np.load(sys.argv[3])
rng, n = np.random.default_rng(1), 0
for t in (400, 1900, 2600, 3500):
    base = {g: (s, c) for g, s, c, _ in D.groups(p, t)}
    q = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in p.items()}
    for k in ("r", "jump", "vjump", "over", "like", "Cl", "O"):
        a = q[k][..., t + 1:]
        q[k][..., t + 1:] = a[rng.permutation(a.shape[0])] if a.ndim == 2 else a[:, rng.permutation(a.shape[1])]
    for g, s, c, u in D.groups(q, t):
        assert np.array_equal(s, base[g][0]) and np.array_equal(c, base[g][1]), (t, g)
        assert np.allclose(D.features(q, t, u), D.features(p, t, u), equal_nan=True)
        for i in s:                     # by hand
            d = [float(raw["V"][i, j]) * float(dp[i, j]) for j in range(t - 5, t + 1)]
            assert abs(d[5] / (sum(d[:5]) / 5) - p["jump"][i, t]) < .01 and d[5] >= 2.99 * sum(d[:5]) / 5
            move = raw["Cl"][i, t] / raw["Cl"][i, t - 1] - 1 - p["mkt"][t]
            assert {"up": move > .0299, "down": move < -.0299, "flat": abs(move) < .0101}[g]
            n += 1
print("ok:", n, "signals on 4 days agree with a plain re-count; scrambling later days changes nothing")
# a planted share must be matched with like shares and never with itself
F = rng.normal(size=(3, 6)).astype("float32") * .1
P = np.concatenate([F, F[rng.integers(0, 3, 400)] + rng.normal(size=(400, 6)).astype("float32") * .01])
near, N = D.similar(F, np.arange(3), P, np.concatenate([np.arange(3), np.arange(100, 500)]))
assert near.all() and not np.isin(N, [0, 1, 2]).any()
print("ok: matches are like shares, never the share itself")
