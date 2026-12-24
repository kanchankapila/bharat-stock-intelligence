"""Grades pcr_flow_input_replay.py's cached panel. Usage: grade.py <cache-dir>"""
import os, pickle, sys, time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "6"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "server"))
from db_compat import read_df
from signal_eval import daily_rank_ic, ic_summary, newey_west_t, nw_lags

ARMS = ("base", "pcr", "flow", "both")
FAMILY = ("pcr", "fii", "dii", "bull_trifecta")  # bull_trifecta = rsi zone x volume x fii_buying_flow
TEST_BLOCK, FOLDS, SEEDS = 15, 5, (1, 2, 3)

parts = [pickle.load(open(p, "rb")) for p in sorted(Path(sys.argv[1]).glob("part*.pkl"))]
assert all(list(p[1].columns) == list(parts[0][1].columns) for p in parts), "feature lists differ between chunks"
# Optional second argument: comma-separated name patterns to leave out of every arm.
DROP = tuple(t for t in (sys.argv[2].split(",") if len(sys.argv) > 2 else []) if t)
names = [c for c in parts[0][1].columns if not any(t in c for t in DROP)]
print("left out:", [c for c in parts[0][1].columns if c not in names])
meta = pd.concat([p[0] for p in parts], ignore_index=True)
changed = sorted({c for p in parts for d in p[2].values() for c in d.columns})
assert all(any(f in c for f in FAMILY) for c in changed), f"INVALID: other features changed: {changed}"
X = np.empty((len(meta), len(names)), dtype="float32")
at = 0
for p in parts:
    X[at:at + len(p[1])] = p[1][names].to_numpy("float32"); at += len(p[1])
idx = [names.index(c) for c in changed]
alt = {arm: pd.concat([p[1][changed].assign(**({} if arm == "base" else {c: p[2][arm][c] for c in p[2][arm]})) for p in parts])
       .to_numpy("float32") for arm in ARMS}
del parts
meta["date"] = pd.to_datetime(meta.signal_date)
n_rows = len(meta)

px = read_df(f"SELECT symbol, date, open FROM stock_ohlcv WHERE date >= '{meta.date.min().date()}' AND COALESCE(is_suspect,0)=0 AND open > 0")
px["date"] = pd.to_datetime(px.date); px = px.sort_values(["symbol", "date"])
g = px.groupby("symbol").open
px["ret"] = (g.shift(-2) / g.shift(-1) - 1) * 100
meta = meta.merge(px[["symbol", "date", "ret"]], on=["symbol", "date"], how="left")
assert len(meta) == n_rows, "price join added rows"
meta["ret"] = meta.ret.clip(-20, 20)
liquid = (meta.traded >= 5e7).to_numpy()
days = np.array(sorted(meta.date.unique())); d = meta.date.to_numpy()
print(f"rows={len(meta)} dates={len(days)} features={len(names)} changed={changed}")
print("rows whose inputs change, by arm:", {a: int((alt[a] != alt['base']).any(axis=1).sum()) for a in ARMS[1:]})


def folds(embargo):
    for k in range(FOLDS, 0, -1):
        s = len(days) - k * TEST_BLOCK
        if s - embargo < 20: continue
        yield np.flatnonzero(d < days[s - embargo]), np.flatnonzero((d >= days[s]) & (d < (days[s + TEST_BLOCK] if s + TEST_BLOCK < len(days) else np.datetime64("2100-01-01"))))


def ci(diff, horizon=1):
    m, se, t = newey_west_t(diff.sort_index(), nw_lags(len(diff), horizon))
    return m, m - 1.96 * se, m + 1.96 * se, t


y = meta.tb_label.astype(int).to_numpy()
score = {(a, s): np.full(len(meta), np.nan) for a in ARMS for s in SEEDS}
gain = {a: [] for a in ARMS}
fd = list(folds(2)); t0 = time.time()
for a in ARMS:
    X[:, idx] = alt[a]
    for tr, te in fd:
        Xtr, Xte = X[tr], X[te]
        for s in SEEDS:
            m = LGBMClassifier(n_estimators=300, max_depth=4, learning_rate=0.04, subsample=0.8, subsample_freq=1, min_child_samples=5,
                               class_weight="balanced", random_state=s, n_jobs=6, verbose=-1, importance_type="gain").fit(Xtr, y[tr])
            score[a, s][te] = m.predict_proba(Xte)[:, 1]
            gain[a].append(m.feature_importances_[idx].sum() / m.feature_importances_.sum())
    print(f"[fit] {a} {time.time()-t0:.0f}s", flush=True)
for a in ARMS: meta[a] = np.mean([score[a, s] for s in SEEDS], axis=0)
for s in SEEDS: meta[f"base_s{s}"] = score["base", s]
meta["random"] = np.random.default_rng(0).random(len(meta))
T = meta[meta.base.notna()]; L = T[T.traded >= 5e7]
print("\n== ENSEMBLE STAND-IN, Rs 5 cr or more; test dates", L.dropna(subset=['ret']).date.nunique(), "rows", len(L))
ic = {c: daily_rank_ic(L, c, "ret") for c in (*ARMS, "random", *(f"base_s{s}" for s in SEEDS))}
for c in ic:
    r = ic_summary(ic[c], 1); print(f"  IC {c:8s} {r['mean_ic']:+.4f} t={r['t_nw']:+.2f} p={r['p_cal']:.3f} halves {r['half_1']:+.4f}/{r['half_2']:+.4f}")
print("  random control 95%% interval: %+.4f..%+.4f" % ci(ic["random"])[1:3])
for a in ("both", "pcr", "flow"):
    print(f"  {'PRIMARY ' if a=='both' else ''}{a}-base IC change %+.4f, 95%% %+.4f..%+.4f, t %+.2f" % ci((ic[a] - ic["base"]).dropna()))
for s in SEEDS[1:]: print(f"  noise: base seed{s}-seed1 %+.4f, 95%% %+.4f..%+.4f, t %+.2f" % ci((ic[f"base_s{s}"] - ic["base_s1"]).dropna()))
top = {a: L.dropna(subset=["ret"]).groupby("date").apply(lambda q, a=a: q.nlargest(max(1, len(q) // 10), a).ret.mean() - q.ret.mean(), include_groups=False) for a in ("base", "both")}
print("  top decile excess %% a session, before costs: base %+.3f both %+.3f" % (top["base"].mean(), top["both"].mean()), " change %+.3f, 95%% %+.3f..%+.3f, t %+.2f" % ci(top["both"] - top["base"]))
print("  rank correlation with base per date:", {a: round(float(L.groupby("date").apply(lambda q, a=a: q.base.corr(q[a], method="spearman"), include_groups=False).mean()), 3) for a in ("pcr", "flow", "both")},
      "seed1 vs seed2", round(float(L.groupby("date").apply(lambda q: q.base_s1.corr(q.base_s2, method="spearman"), include_groups=False).mean()), 3))
print("  gain share of changed features:", {a: f"{np.mean(gain[a]):.2%}" for a in ARMS})
print("  score std per date / distinct values:", {a: (round(float(L.groupby("date")[a].std().mean()), 4), int(L.groupby("date")[a].nunique().mean())) for a in ("base", "both")})
rk = T.assign(**{a: T.groupby("date")[a].rank(pct=True) for a in ("base", "both")}); grid = rk.ts_type.eq("GRID")
print("  score-rank gap GRID minus scan:", {a: round(float(rk[grid][a].mean() - rk[~grid][a].mean()), 4) for a in ("base", "both")}, f"GRID share {grid.mean():.1%}")
CH = L[L.chain_pcr.notna()]
ich = {a: daily_rank_ic(CH, a, "ret") for a in ("base", "both")}
print("  option-traded names only: IC base %+.4f both %+.4f;" % (ich["base"].mean(), ich["both"].mean()), "change %+.4f, 95%% %+.4f..%+.4f, t %+.2f" % ci((ich["both"] - ich["base"]).dropna()))

print("\n== EXIT-POLICY STAND-IN: change in mean absolute error, points (margin +0.1)")
for h, emb in ((1, 2), (5, 6)):
    for tgt in ("mfe", "mae"):
        yy = pd.to_numeric(meta[f"{tgt}{h}"], errors="coerce").to_numpy(float); err = {}
        for a in ("base", "both"):
            X[:, idx] = alt[a]; e = np.full(len(meta), np.nan)
            for tr, te in folds(emb):
                tr, te = tr[np.isfinite(yy[tr])], te[np.isfinite(yy[te])]
                if not len(te): continue
                m = LGBMRegressor(n_estimators=300, max_depth=3, learning_rate=0.03, subsample=0.8, subsample_freq=1, random_state=42, n_jobs=6, verbose=-1).fit(X[tr], yy[tr])
                e[te] = np.abs(m.predict(X[te]) - yy[te])
            err[a] = pd.Series(e).groupby(meta.date).mean().dropna()
        print(f"  {h}-session {tgt}: base {err['base'].mean():.3f} both {err['both'].mean():.3f} change %+.4f, 95%% %+.4f..%+.4f, t %+.2f" % ci(err["both"] - err["base"], h), f"dates {len(err['base'])}", flush=True)
