"""How alike are the signals and their 20 similar shares? Rank gap (0-1 scale) on each input. Uses no return after the signal."""
import sys
import numpy as np
import pandas as pd
import study as S
p = S.load(*sys.argv[1:3])
T = len(p["days"])
nm = ["day", "5d", "126d", "vol", "value", "mkt corr"]
for kind, mode, dates in (("peer", "sector", range(260, T - 22, 3)), ("echo", "own", range(290, T - 22, 15))):
    G, n0, n1 = [], 0, 0
    for t in dates:
        s = S.peer_signal(p, t, mode) if kind == "peer" else S.echo_signal(p, t)
        sig, pool = s[0], s[1]
        if sig is None or len(sig) < 3 or len(pool) < 60: continue
        u = np.union1d(sig, pool)
        R = np.full((len(p["syms"]), 6), np.nan); R[u] = pd.DataFrame(p["like"][:, u, t].T).rank(pct=True).values
        r = S.similar(p, t, sig, pool)
        sig2, N = (sig, r) if not isinstance(r, tuple) else r
        n0 += len(sig); n1 += len(sig2)
        if len(sig2) < 3: continue
        G.append([p["days"][t] < S.SPLIT, *(R[sig2] - R[N].mean(1)).mean(0), *(R[sig].mean(0) - R[pool].mean(0))])
    g = pd.DataFrame(G)
    print(kind, len(g), "days; signals kept", f"{n1 / n0:.1%}")
    for lab, k in (("all", slice(None)), ("to 2018", g[0] == True), ("from 2019", g[0] == False)):
        m = g[k].mean() if lab != "all" else g.mean()
        print(f"  {lab:9} matched gap " + ", ".join(f"{a} {m[i + 1]:+.3f}" for i, a in enumerate(nm)) + (" | before matching " + ", ".join(f"{a} {m[i + 7]:+.2f}" for i, a in enumerate(nm)) if lab == "all" else ""))
