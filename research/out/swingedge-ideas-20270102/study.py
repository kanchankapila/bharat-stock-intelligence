"""Peer Sympathy and Echo, two ideas seen on swingedge.info, on NSE daily prices 2010-2026. Rules: docs/audits/2027-01-02-peer-sympathy-echo-preregistration.md. Read-only.

    python study.py check <panel.npz> <labels.csv>             stand-in shares only; no real signal's return is computed
    python study.py check <panel.npz> <labels.csv> 0.01        the same with a rise of 1% planted on the stand-ins
    python study.py dry   <panel.npz> <labels.csv>             the real signals with each day's returns dealt out at random among the shares
    python study.py run   <panel.npz> <labels.csv>             the one real run
panel.npz: research/out/fno-and-combinations-20261231/study.py panel. labels.csv: symbol, sector, industry from nse_stocks. Run from the repository root.
"""
import sys
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, "src/server")
from signal_eval import calibrated_nw, holm  # noqa: E402

warnings.filterwarnings("ignore")
JUMP, LAG, CORR, WIN = 0.05, 0.01, 0.40, 60       # Peer Sympathy
LEN, NEAR, PAST, MINPAST, STEP = 10, 8, 750, 250, 5  # Echo
K, COST, DRAWS, SPLIT = 20, 0.005, 1000, "2019-01-01"
WEIGHT = np.array([1, 1, 1, 2, 1, 3], "float32")   # day, 5-session and 126-session return, volatility, traded value, correlation with the market
CALIPER = np.array([.25, .25, .25, .15, .25, .10], "float32")   # a share whose 20 matches differ by more on average has no fair comparison and is left out
HS = (1, 2, 5, 10, 20)
FUNDS = ("GROWWDEFNC", "GROWWSLVR", "MAHKTECH", "MASPTOP50", "MONQ50", "BANKBETA", "PSUBANK")   # the panel's fund filter missed these
TESTS = (("P2", "peer", 2), ("P5", "peer", 5), ("E5", "echo", 5))


def lag(a, n=1):
    o = np.full_like(a, np.nan)
    o[:, n:] = a[:, :-n]
    return o


def load(panel, labels):
    z = np.load(panel, allow_pickle=True)
    p = {k: z[k].astype("float32") for k in ("Cl", "O", "Hi", "Lo", "adt")}
    p["liq"], p["days"], p["syms"] = z["liq"], z["days"].astype(str), z["syms"].astype(str)
    p["liq"] = p["liq"] & ~np.isin(p["syms"], FUNDS)[:, None]
    d = pd.read_csv(labels).set_index("symbol")
    for c in ("sector", "industry"):
        s = d[c].reindex(p["syms"]).replace("Unknown", np.nan)
        p[c] = pd.factorize(s)[0]
    C = p["Cl"]
    r = C / lag(C) - 1
    r[np.abs(r) > .35] = np.nan
    p["r"] = r
    p["ff"] = pd.DataFrame(C.T).ffill().values.T.astype("float32")
    vol = pd.DataFrame(r.T).rolling(20, min_periods=15).std().values.T.astype("float32")
    mkt = np.nanmean(np.where(p["liq"], r, np.nan), axis=0)
    p["mkt"] = mkt
    co = pd.DataFrame(r.T).rolling(WIN, min_periods=50).corr(pd.Series(mkt)).values.T.astype("float32")
    with np.errstate(all="ignore"):
        p["like"] = np.stack([r, C / lag(C, 5) - 1, C / lag(C, 126) - 1, np.log(vol), np.log(p["adt"]), co]).astype("float32")
    p["ok"] = p["liq"] & np.isfinite(p["like"]).all(0)
    return p


def ret(p, t, h):
    """next open to the open h sessions later; no fill on a day locked at one price above the last close; a missing exit takes the last close"""
    O, Hi, Lo, C = (p[k][:, t + 1] for k in ("O", "Hi", "Lo", "Cl"))
    locked = (Hi == Lo) & (O > p["Cl"][:, t])
    x = p["O"][:, t + 1 + h]
    x = np.where(np.isfinite(x), x, p["ff"][:, t + 1 + h])
    return np.where(locked | ~np.isfinite(O), np.nan, x / O - 1)


def similar(p, t, who, pool):
    """for each share in `who`, the K most alike in `pool` (never itself), on inputs known that evening"""
    F = p["like"][:, :, t]
    u = np.union1d(who, pool)
    R = np.zeros((F.shape[1], F.shape[0]), "float32")
    R[u] = (pd.DataFrame(F[:, u].T).rank(pct=True).values - .5)
    D = (((R[who][:, None] - R[pool][None]) * WEIGHT) ** 2).sum(2)
    D[who[:, None] == pool[None]] = np.inf
    N = pool[np.argpartition(D, K, axis=1)[:, :K]]
    near = (np.abs(R[who] - R[N].mean(1)) <= CALIPER).all(1)
    return who[near], N[near]


def corr_block(p, t, lead, who):
    """correlation of daily returns over the 60 sessions that end the day before"""
    w = p["r"][:, t - WIN:t]

    def z(ix):
        a = w[ix]
        n = np.isfinite(a).sum(1)
        a = np.nan_to_num(a - np.nanmean(a, axis=1, keepdims=True))
        s = np.sqrt((a * a).sum(1, keepdims=True))
        a = a / np.where(s > 0, s, np.nan)
        a[n < 50] = np.nan
        return a
    return z(who) @ z(lead).T


def peer_signal(p, t, mode="sector"):
    """laggards, the candidates they are compared with, and the universe"""
    ok = p["ok"][:, t]
    if mode != "none":
        ok = ok & (p[mode] >= 0)
    u = np.where(ok)[0]
    r = p["r"][u, t]
    lead, who = u[r >= JUMP], u[r <= LAG]
    if not len(lead) or not len(who):
        return None, who, u
    c = corr_block(p, t, lead, who)
    c = np.where(np.isfinite(c), c, -1)
    if mode != "none":
        c = np.where(p[mode][who][:, None] == p[mode][lead][None], c, -1)
    hit = c.max(1) >= (CORR if mode != "none" else .5)
    return who[hit], who[~hit], u


def echo_forecast(p, t, rng=None):
    """mean 5-session return after the 8 past stretches of this share whose 10 daily returns look most like the last 10 (rng: 8 random past stretches)"""
    u = np.where(p["ok"][:, t])[0]
    lo = max(LEN, t - PAST)
    ends = np.arange(lo, t - LEN + 1)    # shares no day with the last 10; the outcome, open e+1 to open e+6, is known by the evening of t
    out = np.full(len(u), np.nan)
    O = p["O"]
    for j, i in enumerate(u):
        R = p["r"][i, lo - LEN + 1:t + 1]
        W = np.lib.stride_tricks.sliding_window_view(R, LEN)   # row k ends on lo + k
        now = W[t - lo]
        past = W[:len(ends)]
        fwd = O[i, ends + 6] / O[i, ends + 1] - 1
        good = np.isfinite(past).all(1) & np.isfinite(fwd)
        if not np.isfinite(now).all() or good.sum() < MINPAST:
            continue
        if rng is None:
            a = past - past.mean(1, keepdims=True)
            b = now - now.mean()
            s = a @ b / np.sqrt((a * a).sum(1) * (b @ b) + 1e-12)
        else:
            s = rng.random(len(ends))
        s = np.where(good, s, -9)
        pick = []
        for k in np.argsort(-s):
            if s[k] == -9 or len(pick) == NEAR:
                break
            if all(abs(k - q) >= LEN for q in pick):
                pick.append(k)
        if len(pick) >= 5:
            out[j] = np.clip(fwd[pick], -.4, .6).mean()
    return u, out


def echo_signal(p, t, rng=None):
    u, f = echo_forecast(p, t, rng)
    k = np.isfinite(f)
    u, f = u[k], f[k]
    if len(u) < 100:
        return None, u, u, f
    top = f >= np.quantile(f, .9)
    return u[top], u[~top], u, f


def clip(a):
    return np.clip(a, -.40, .60)


def collect(p, kind, label, mode, plant=0., seed=0):
    """one row a day; x: matched signals less their similar shares, a: every signal less the average share. mode: check (stand-ins), dry (returns dealt at random), run"""
    rng = np.random.default_rng(seed)
    T = len(p["days"])
    dates = range(260, T - 2 - max(HS)) if kind == "peer" else range(LEN + MINPAST + 30, T - 2 - max(HS), STEP)
    rows, draws, skipped = [], {h: [] for h in HS}, 0
    for t in dates:
        if kind == "peer":
            sig, pool, u = peer_signal(p, t, label)
            f = None
        else:
            sig, pool, u, f = echo_signal(p, t, rng if label == "random" else None)
        if sig is None or len(sig) < 3 or len(pool) < 60:
            skipped += 1
            continue
        mat, N = similar(p, t, sig, pool)
        fair, NN = similar(p, t, pool, pool)
        at = np.full(len(p["syms"]), -1)
        at[fair] = np.arange(len(fair))
        if mode == "check":                # the real signals leave before any return is read
            sig = N[np.arange(len(N)), rng.integers(0, K, len(N))]
            mat = sig = sig[at[sig] >= 0]
            N = NN[at[mat]]
        if len(mat) < 3:
            skipped += 1
            continue
        deal = rng.permutation(len(u))
        row = {"date": p["days"][t], "n": len(sig), "m": len(mat)}
        big, ubig = sig[p["adt"][sig, t] >= 5e8], u[p["adt"][u, t] >= 5e8]
        for h in HS:
            raw = ret(p, t, h)
            if mode == "check":
                hide = np.ones(len(raw), bool)
                hide[pool] = False
                raw = np.where(hide, np.nan, raw)
            if mode == "dry":
                v = np.full(len(raw), np.nan)
                v[u] = raw[u][deal]
                raw = v
            y = clip(raw)
            row[f"x{h}"] = np.nanmean(y[mat] + plant - np.nanmean(y[N], axis=1))
            row[f"raw{h}"] = np.nanmean(raw[mat] + plant - np.nanmean(raw[N], axis=1))
            mine = y[sig] + plant
            row[f"own{h}"] = np.nanmean(mine)
            row[f"a{h}"] = row[f"own{h}"] - np.nanmean(y[u])
            row[f"win{h}"] = np.nanmean((mine > COST)[np.isfinite(mine)])
            row[f"wa{h}"] = np.nanmean((y[u] > COST)[np.isfinite(y[u])])
            row[f"big{h}"] = np.nanmean(y[big]) + plant - np.nanmean(y[ubig]) if len(big) >= 3 else np.nan
            e = np.full(len(raw), np.nan)
            e[fair] = y[fair] - np.nanmean(y[NN], axis=1)
            pick = N[np.arange(len(N))[:, None], rng.integers(0, K, (len(N), DRAWS))]
            draws[h].append(np.nanmean(e[pick], axis=0))
            if f is not None:
                g = np.isfinite(y[u])
                row[f"ic{h}"] = pd.Series(f[g]).corr(pd.Series(y[u][g]), method="spearman")
        rows.append(row)
    return pd.DataFrame(rows), {h: np.array(v) for h, v in draws.items()}, skipped


def nw(x, h, kind):
    x = pd.Series(x).dropna().reset_index(drop=True)
    a = calibrated_nw(x, h if kind == "peer" else 1, reps=2000)
    return {"mean": a["mean"], "t": a["t_nw"], "p": a["p_cal"]}


def report(name, kind, h, d, dr):
    a = nw(d[f"x{h}"], h, kind)
    b = nw(d[f"a{h}"] - COST, h, kind)
    m = np.nanmean(dr[h], axis=0)   # one average a day, then over days, as in the real figure
    early, late = d[d.date < SPLIT][f"x{h}"].mean(), d[d.date >= SPLIT][f"x{h}"].mean()
    beat = np.mean(m >= a["mean"]) if a["mean"] > 0 else np.mean(m <= a["mean"])
    eff = len(d) / (h if kind == "peer" else 1)
    print(f"{name}: {len(d)} days ({eff:.0f} separate windows), {int(d.n.sum())} signals of which {int(d.m.sum())} have 20 similar shares, median {d.n.median():.0f} a day, {d.date.min()} to {d.date.max()}")
    print(f"   less similar shares {a['mean']:+.3%} (t {a['t']:.2f}, p {a['p']:.4f}) | unlimited {d[f'raw{h}'].mean():+.3%} | to 2018 {early:+.3%}, from 2019 {late:+.3%}")
    print(f"   less the average share {d[f'a{h}'].mean():+.3%}, after 0.50% {b['mean']:+.3%} (t {b['t']:.2f}), after 0.30% {b['mean'] + .002:+.3%} | own return after 0.50% {d[f'own{h}'].mean() - COST:+.3%}")
    print(f"   trades above cost {d[f'win{h}'].mean():.1%}, any share {d[f'wa{h}'].mean():.1%} | draws average {m.mean():+.3%}, as good {beat:.1%} | detects half the time about {2.4 * a['mean'] / a['t'] if a['t'] else np.nan:.3%}")
    return {"m": a["mean"], "p": a["p"], "same": np.sign(early) == np.sign(late) == np.sign(a["mean"]) == np.sign(d[f"a{h}"].mean()), "beat": beat,
            "net_t": b["t"], "net": b["mean"], "void": abs(m.mean()) > .0010, "eff": eff}


def verdicts(R):
    ok = holm([R[k]["p"] for k in R])
    for (k, r), h in zip(R.items(), ok):
        good = h and r["same"] and r["beat"] <= .025
        v = ("VOID" if r["void"] else "LOW-DATA" if r["eff"] < 20 else "FAIL, not proven" if not good
             else ("PASS (buy)" if r["net_t"] >= 1.96 and r["net"] > 0 else "RISES, DOES NOT PAY") if r["m"] > 0
             else ("PASS (avoid)" if r["m"] <= -.003 else "FALLS, TOO LITTLE TO MATTER"))
        print(f"VERDICT {k}: {v} (Holm {'yes' if h else 'no'}, same sign everywhere {'yes' if r['same'] else 'no'})")


def reference(name, kind, d, dr):
    print(f"-- {name}, for reference, cannot pass")
    for h in HS:
        a = nw(d[f"x{h}"], h if kind == "peer" else max(1, h // STEP), "peer")
        print(f"   {h:>2} sessions: less similar {a['mean']:+.3%} (t {a['t']:.2f}), less average {d[f'a{h}'].mean():+.3%}" + (f", rank IC {d[f'ic{h}'].mean():+.4f}" if f"ic{h}" in d else ""))
    print(f"   Rs 50 cr a day or more, less the average such share: 2 sessions {d.big2.mean():+.3%}, 5 sessions {d.big5.mean():+.3%} on {d.big5.notna().sum()} days")
    y = d.groupby(d.date.str[:4])[["x5", "a5"]].mean()
    print("   by year, 5 sessions, less similar: " + ", ".join(f"{i} {v:+.2%}" for i, v in y.x5.items()))


def main():
    mode, panel, labels = sys.argv[1:4]
    plant = float(sys.argv[4]) if len(sys.argv) > 4 else 0.
    p = load(panel, labels)
    assert mode in ("check", "dry", "run")
    print({"check": f"STAND-INS, not a result, planted {plant:.1%}", "dry": "RETURNS DEALT AT RANDOM, not a result", "run": "REAL RUN"}[mode], p["days"][0], p["days"][-1], flush=True)
    D = {k: collect(p, k, m, mode, plant) for k, m in (("peer", "sector"), ("echo", "own"))}
    R = {n: report(n, k, h, *D[k][:2]) for n, k, h in TESTS}
    verdicts(R)
    for k in D:
        print("days left out, under 3 signals with a fair comparison or under 60 comparison shares:", k, D[k][2])
        reference(k, k, *D[k][:2])
    for k, m, n in (("peer", "industry", "peer, finer industry label"), ("peer", "none", "peer, no label, correlation 0.50"), ("echo", "random", "echo with random past stretches")):
        reference(n, k, *collect(p, k, m, mode, plant)[:2])


if __name__ == "__main__":
    main()
