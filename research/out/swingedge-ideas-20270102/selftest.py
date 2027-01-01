"""Checks on the signal code: no look-ahead, right shares picked, Echo equals a plain re-count, returns equal a hand sum. Prints no result of any signal."""
import sys
import numpy as np
import study as S
p = S.load(*sys.argv[1:3])
T = [next(t for t in range(a, a + 200) if S.peer_signal(p, t)[0] is not None and len(S.peer_signal(p, t)[0]) >= 3) for a in (1000, 2600, 3700)]
base = {t: (S.peer_signal(p, t)[0], S.peer_signal(p, t, "none")[0], S.echo_forecast(p, t)) for t in T}
for t in T:
    q = dict(p)
    for k in ("r", "O", "Cl", "Hi", "Lo", "ff", "adt"):
        q[k] = p[k].copy(); q[k][:, t + 1:] = np.random.default_rng(1).random(q[k][:, t + 1:].shape)
    q["like"] = p["like"].copy(); q["like"][:, :, t + 1:] = 9
    a = (S.peer_signal(q, t)[0], S.peer_signal(q, t, "none")[0], S.echo_forecast(q, t))
    assert np.array_equal(a[0], base[t][0]) and np.array_equal(a[1], base[t][1]) and np.array_equal(a[2][1], base[t][2][1], equal_nan=True)
    who, rest, u = S.peer_signal(p, t)
    hit = set(who)
    for i in np.concatenate([who, rest]):       # every laggard, picked or not, re-counted by hand
        L = [j for j in u if p["sector"][j] == p["sector"][i] and p["r"][j, t] >= .05]
        cs = []
        for j in L:
            x, y = p["r"][i, t - 60:t], p["r"][j, t - 60:t]; g = np.isfinite(x) & np.isfinite(y)
            cs.append(np.corrcoef(x[g], y[g])[0, 1])
        c = max(cs, default=-1)
        assert p["r"][i, t] <= .01 and (abs(c - .4) < .03 or (c >= .4) == (i in hit)), (p["syms"][i], c)   # the code fills a missing day with zero, hence the margin
    u2, f = base[t][2]
    for j in np.where(np.isfinite(f))[0][:5]:
        i = u2[j]; now = p["r"][i, t - 9:t + 1]; c = []
        for e in range(t - 750, t - 9):
            w = p["r"][i, e - 9:e + 1]; fw = p["O"][i, e + 6] / p["O"][i, e + 1] - 1
            if np.isfinite(w).all() and np.isfinite(fw): c.append((np.corrcoef(w, now)[0, 1], e, fw))
        c.sort(reverse=True); pick = []
        for x in c:
            if len(pick) < 8 and all(abs(x[1] - y[1]) >= 10 for y in pick): pick.append(x)
        assert abs(np.mean([min(max(x[2], -.4), .6) for x in pick]) - f[j]) < 1e-4, (p["syms"][i], f[j])
    print(p["days"][t], "laggards", len(who), "of", len(u), "| echo shares with a forecast", int(np.isfinite(f).sum()), "| ok")
n = [len(S.peer_signal(p, t)[0]) if S.peer_signal(p, t)[0] is not None else 0 for t in range(260, 3980, 20)]
print("laggards a day, every 20th day: median", np.median(n), "days with 3 or more", np.mean(np.array(n) >= 3).round(2), "max", max(n))
