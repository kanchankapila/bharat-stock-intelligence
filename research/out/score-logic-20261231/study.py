"""Score logic test. Rules: docs/audits/2026-12-31-score-logic-test-preregistration.md. Read-only.

    python study.py prep <cache>       panel and inputs (no result); <cache> holds shares.pkl
    npx tsx tech.ts <cache> k 4        for k in 0..3
    python study.py check <cache>      rebuild check against stored scores (no return)
    python study.py controls <cache>   shuffled returns and a planted effect (no real result)
    python study.py run <cache>        the one real run
Run from the repository root.
"""
import importlib.util
import json
import sys
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, "src/server")
from db_compat import read_df  # noqa: E402

warnings.filterwarnings("ignore")
MODE, C = sys.argv[1], sys.argv[2]
START, CHECK_FROM, COST, SHARDS = 252, "2026-10-01", 0.005, 4
# (trend, vol, sector) multipliers and (confluence, technical) base weights: confluenceEngine.ts and unified_ranker.py
REG = {"BULL": ((1.0, 1.0, 1.0), (.434782, .347826)), "SIDEWAYS": ((.9, 1.0, .9), (.47059, .294117)),
       "HIGH_VOL": ((.8, .6, .8), (.285714, .57143)), "BEAR": ((.7, .5, .7), (.498499, .252253)),
       "CRASH": ((.5, .3, .5), (.437498, .281251))}


def panel():
    z = np.load(C + "/panel.npz", allow_pickle=True)
    return {k: z[k] for k in z.files}


def rank_dates(T):
    return np.arange(START, T - 1, 5)


def prep():
    f = read_df("SELECT symbol, ex_date::text AS date, factor FROM ohlcv_adjustment_factors")
    f.to_csv(C + "/factors.csv", index=False)
    spec = importlib.util.spec_from_file_location("fno", "research/out/fno-and-combinations-20261231/study.py")
    m = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, sys.argv[:1]
    spec.loader.exec_module(m)
    sys.argv = argv
    m.C, m.SHARES = C, C + "/shares.pkl"
    m.panel()
    p = panel()
    days, liq = p["days"].astype(str), p["liq"]
    need = np.zeros(liq.shape, "uint8")
    check = np.where(days >= CHECK_FROM)[0]
    for t in np.concatenate([rank_dates(len(days)), check]):
        need[liq[:, t], max(0, t - 3):t + 1] = 1
    for k in ("O", "Hi", "Lo", "Cl", "V"):
        p[k].astype("float32").tofile(f"{C}/{k}.bin")
    need.tofile(C + "/need.bin")
    json.dump({"syms": p["syms"].astype(str).tolist(), "days": days.tolist()}, open(C + "/meta.json", "w"))
    print("detectSignals calls needed", int(need.sum()))


def load():
    p = panel()
    sh = p["Cl"].shape
    for name in ("score", "vr"):
        a = np.full(sh, np.nan, "float32")
        for k in range(SHARDS):
            b = np.fromfile(f"{C}/{name}_{k}.bin", "float32").reshape(sh)
            a = np.where(np.isfinite(b), b, a)
        p[name] = a
    Cl = p["Cl"].astype("float64")
    n = Cl.shape[1]
    r = {k: np.full(Cl.shape, np.nan) for k in (63, 126, 252)}
    s200 = np.full(Cl.shape, np.nan)
    for i in range(len(Cl)):  # returns and averages count each share's own bars, as quantScoringWorker does
        j = np.where(np.isfinite(Cl[i]))[0]
        c = Cl[i, j]
        for k in r:
            if len(c) > k:
                r[k][i, j[k:]] = c[k:] / c[:-k] - 1
        if len(c) >= 200:
            s200[i, j] = pd.Series(c).rolling(200).mean().values

    def ranks(a):  # percentile 0-100 across names with a bar that day; missing is neutral 50
        x = pd.DataFrame(np.where(np.isfinite(Cl), a, np.nan))
        out = ((x.rank() - .5) / x.count() * 100).values
        return np.where(np.isfinite(out), out, np.where(np.isfinite(Cl), 50.0, np.nan))

    comp = .5 * ranks(r[252]) + .3 * ranks(r[126]) + .2 * ranks(r[63])
    p["mom"] = ranks(comp)
    p["above"] = Cl > s200
    p["far"] = (Cl - s200) / s200 > .05
    p["has200"] = np.isfinite(s200)
    p["up"] = Cl > p["pc"]
    ff = pd.DataFrame(Cl.T).ffill().values.T
    p["ff"] = ff
    return p


def parts(p, t, ix, mult, fixed):
    tr, vm, se = mult
    above, far, mom = p["above"][ix, t], p["far"][ix, t], p["mom"][ix, t]
    trend = 5 * above + 2 * far
    if not fixed:
        trend = trend + 4 * (mom > 70) + 3 * above
    v = p["vr"][ix, t]
    vol = np.select([v > 3, v > 2, v > 1.5, v > 1.2], [10, 7, 5, 2], 0)
    if fixed:
        vol = vol * p["up"][ix, t]
    return np.minimum(15, trend) * tr, vol * vm, np.clip(mom / 100 * 8 * se, 0, 8)


def pct(x):
    r = pd.Series(x).rank().values
    return (r - .5) / len(x) * 100


def tech_mean(p, t, ix):
    return np.nan_to_num(np.nanmean(p["score"][ix, t - 3:t + 1], axis=1))


def arms(p, t, ix, regime):
    mult, (wc, wt) = REG[regime]
    tech = pct(tech_mean(p, t, ix))
    cur = pct(sum(parts(p, t, ix, mult, False)))
    fix = pct(sum(parts(p, t, ix, mult, True)))
    blend = lambda c: (wc * c + wt * tech) / (wc + wt)
    return {"CURRENT": blend(cur), "FIXED": blend(fix), "NO_TECH": cur}


def forward(p, t, h, ix):
    O, Hi, Lo = p["O"][ix, t + 1], p["Hi"][ix, t + 1], p["Lo"][ix, t + 1]
    locked = (O == Hi) & (O == Lo) & (O >= 1.045 * p["Cl"][ix, t])
    ret = p["ff"][ix, t + h] / O - 1 - COST
    return np.where(locked | ~np.isfinite(O), np.nan, ret)


def periods(p, h, top, stored=None, control=None):
    days = p["days"].astype(str)
    key = np.random.default_rng(0).permutation(len(p["syms"]))
    rng = np.random.default_rng(1)
    rows, held = [], {}
    for t in rank_dates(len(days))[::h // 5]:
        if t + h >= len(days):
            break
        regime = "SIDEWAYS"
        if stored is not None:
            past = stored[stored.date <= days[t]]
            if past.empty:
                continue
            regime = past.regime.iloc[-1] if past.regime.iloc[-1] in REG else "SIDEWAYS"
        ix = np.where(p["liq"][:, t] & np.isfinite(p["Cl"][:, t]))[0]
        a = arms(p, t, ix, regime)
        ret = forward(p, t, h, ix)
        if control:
            ret = rng.permutation(ret)
        picks = {k: np.lexsort((key[ix], -v))[:top] for k, v in a.items()}
        if control == "planted":
            for k in ("FIXED", "NO_TECH"):
                new = np.setdiff1d(picks[k], picks["CURRENT"])
                ret[new] += .01
        row = {"date": days[t], "universe": np.nanmean(ret)}
        for k, v in picks.items():
            row[k] = np.nanmean(ret[v])
            names = set(ix[v])
            if k in held:
                row["turn_" + k] = 1 - len(names & held[k]) / top
            held[k] = names
        rows.append(row)
    return pd.DataFrame(rows)


def t_stat(x):
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))


def diffs(d):
    out = []
    for k in ("FIXED", "NO_TECH"):
        x = d[k] - d["CURRENT"]
        out.append(f"{k}-CURRENT {x.mean() * 100:+.3f}% t {t_stat(x):+.2f}")
    return f"periods {len(d)} | " + " | ".join(out)


def check():
    p = load()
    days, syms = p["days"].astype(str), p["syms"].astype(str)
    si = {s: i for i, s in enumerate(syms)}
    ts = read_df("SELECT symbol, date::text AS date, volume_ratio, above_sma200, signal_score FROM technical_signals WHERE date >= '2026-10-01'")
    cf = read_df("""SELECT DISTINCT ON (symbol, substr(computed_at::text,1,10)) symbol, substr(computed_at::text,1,10) AS date,
        trend_alignment_score AS tr, volume_score AS vo, sector_strength_score AS se FROM confluence_signals
        WHERE computed_at >= '2026-10-01' ORDER BY symbol, substr(computed_at::text,1,10), computed_at DESC""")
    reg = read_df("SELECT date::text AS date, regime FROM market_regimes ORDER BY date")
    idx = np.where(days >= CHECK_FROM)[0]

    def corr(a, b):
        k = np.isfinite(a) & np.isfinite(b)
        return pd.Series(a[k]).corr(pd.Series(b[k]), method="spearman") if k.sum() > 50 else np.nan

    for lag in (0, 1):
        res = {k: [] for k in ("volume_ratio", "above_200", "momentum", "confluence_sum", "technical_jaccard")}
        for d in idx:
            t = d - lag
            ix = np.where(p["liq"][:, t] & np.isfinite(p["Cl"][:, t]))[0]
            names = syms[ix]
            a = ts[ts.date == days[d]].set_index("symbol").reindex(names)
            b = cf[cf.date == days[d]].set_index("symbol").reindex(names)
            if a.volume_ratio.notna().sum() < 100 or b.se.notna().sum() < 100:
                continue
            past = reg[reg.date <= days[t]].regime
            mult = REG.get(past.iloc[-1] if len(past) else "", REG["SIDEWAYS"])[0]
            tr, vo, se = parts(p, t, ix, mult, False)
            res["volume_ratio"].append(corr(p["vr"][ix, t].astype(float), a.volume_ratio.values.astype(float)))
            k = a.above_sma200.notna().values & p["has200"][ix, t]
            res["above_200"].append((p["above"][ix, t][k] == (a.above_sma200.values[k].astype(float) == 1)).mean())
            res["momentum"].append(corr(se, b.se.values.astype(float)))
            res["confluence_sum"].append(corr(tr + vo + se, (b.tr + b.vo + b.se).values.astype(float)))
            s = a.signal_score.values.astype(float)
            k = np.isfinite(s) & np.isfinite(p["score"][ix, t])
            x, y = p["score"][ix, t][k] != 0, s[k] != 0
            res["technical_jaccard"].append((x & y).sum() / max(1, (x | y).sum()))
        print(f"lag {lag}: sessions {len(res['volume_ratio'])}", {k: round(float(np.nanmedian(v)), 3) for k, v in res.items()})


def controls():
    p = load()
    for h in (5, 10):
        print(f"h={h} shuffled:", diffs(periods(p, h, 50, control="shuffled")))
        print(f"h={h} planted :", diffs(periods(p, h, 50, control="planted")))


def run():
    p = load()
    reg = read_df("SELECT date::text AS date, regime FROM market_regimes ORDER BY date")
    for h in (5, 10):
        for top in (50, 10):
            d = periods(p, h, top)
            print(f"\n=== h={h} top {top}{' (DECIDING)' if top == 50 else ''}", d.date.min(), "to", d.date.max())
            print(" all      ", diffs(d))
            for lab, s in (("2011-2018", d[d.date < "2019"]), ("2019-2026", d[d.date >= "2019"])):
                print(f" {lab}", diffs(s))
            print(" net per period, %:", {k: round(d[k].mean() * 100, 3) for k in ("CURRENT", "FIXED", "NO_TECH", "universe")})
            print(" excess t:", {k: round(float(t_stat(d[k] - d.universe)), 2) for k in ("CURRENT", "FIXED", "NO_TECH")},
                  "turnover:", {k: round(float(d['turn_' + k].mean()), 2) for k in ("CURRENT", "FIXED", "NO_TECH")})
        d = periods(p, h, 50, stored=reg[reg.date >= "2023-11-01"])
        print(f" h={h} top 50, stored regime labels from 2023-11:", diffs(d))


{"prep": prep, "check": check, "controls": controls, "run": run}[MODE]()
