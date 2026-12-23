"""Paired replay for AF-20261223-42. Read-only. Rules: docs/audits/2026-12-23-trendlyne-lookahead-preregistration.md"""
import os, pickle, sys, time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "6"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "server"), str(ROOT / "scripts" / "repair")]
import blank_late_captured_trendlyne as repair
from db_compat import read_df
from ml_ensemble import build_features, full_feature_train_sql
from signal_eval import daily_rank_ic, newey_west_t, nw_lags

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)


def late_flags():
    """(symbol, ts_date) -> which columns the repair would blank, from the repair's own SQL."""
    out = []
    for o, cols in zip(repair.plan(None)[0], (repair.ADV, repair.DVM, repair.PRICE)):
        body = o.count_sql.split("SELECT count(*) ", 1)[1]
        every = o.label == "relative returns"
        sel = ", ".join("true AS " + c if every else f"COALESCE({repair._same(c, r)}, false) AS {c}" for c, r in cols.items())
        out.append(read_df(f"SELECT ts.symbol, ts.date AS ts_date, {sel} {body}"))
    f = out[0]
    for o in out[1:]: f = f.merge(o, on=["symbol", "ts_date"], how="outer")
    f["ts_date"] = pd.to_datetime(f.ts_date)
    return f.set_index(["symbol", "ts_date"]).fillna(False).astype(bool)


def load():
    flags = late_flags(); print("rows the repair would touch:", len(flags), flush=True)
    cols, joins = full_feature_train_sql("so", "signal_date")
    dates = read_df("SELECT DISTINCT signal_date::text d FROM signal_outcomes WHERE horizon_days=1 AND signal_source='technical' "
                    "AND outcome<>'PENDING' AND signal_date>='2026-05-18' ORDER BY 1").d.tolist()
    for i in range(0, len(dates), 10):
        p = OUT / f"part{i:03d}.pkl"
        if p.exists(): continue
        t = time.time(); a, b = dates[i], dates[min(i + 9, len(dates) - 1)]
        df = read_df(f"""SELECT so.symbol, so.signal_date, so.horizon_days, ts.signal_score, ts.signals_json, se.vol_rank, se.tb_label,
              se.mfe_pct mfe1, se.mae_pct mae1, ts.date AS ts_date, bar.close*bar.volume AS traded,
              {', '.join('ts.' + c for c in flags.columns)}, {cols}
            FROM signal_outcomes so
            JOIN signal_excursions se ON se.symbol=so.symbol AND se.signal_date=so.signal_date AND se.horizon_days=1
            {joins}
            LEFT JOIN stock_ohlcv bar ON bar.symbol=so.symbol AND bar.date=so.signal_date
            WHERE so.horizon_days=1 AND so.signal_source='technical' AND so.outcome<>'PENDING' AND se.tb_label IS NOT NULL
              AND so.signal_date BETWEEN '{a}' AND '{b}'""")
        df = df.loc[:, ~df.columns.duplicated()].drop_duplicates(["symbol", "signal_date"]).reset_index(drop=True)
        df["ts_date"] = pd.to_datetime(df.ts_date)
        hit = flags.reindex(pd.MultiIndex.from_frame(df[["symbol", "ts_date"]])).fillna(False).astype(bool).reset_index(drop=True)
        clean = df.copy(deep=False)
        for c in flags.columns: clean[c] = pd.to_numeric(df[c], errors="coerce").mask(hit[c])
        A, B = build_features(df).astype("float32"), build_features(clean).astype("float32")
        diff = B[[c for c in A if not np.array_equal(A[c], B[c], equal_nan=True)]]
        meta = df[["symbol", "signal_date", "tb_label", "mfe1", "mae1", "traded"]].assign(
            pivot=pd.to_numeric(df.pivot_dist_pct_tl, errors="coerce"), pivot_clean=clean.pivot_dist_pct_tl, touched=hit.any(axis=1))
        pickle.dump((meta, A, diff), open(p, "wb"))
        print(f"[load] {a}..{b} rows={len(df)} touched={int(meta.touched.sum())} {time.time()-t:.0f}s", flush=True)


def ci(x):
    m, se, t = newey_west_t(x.dropna().sort_index(), nw_lags(x.notna().sum(), 1))
    return f"{m:+.4f} (95% {m-1.96*se:+.4f} to {m+1.96*se:+.4f}, t {t:+.2f}, {x.notna().sum()} dates)"


def grade():
    from lightgbm import LGBMClassifier, LGBMRegressor
    parts = [pickle.load(open(p, "rb")) for p in sorted(OUT.glob("part*.pkl"))]
    names = list(parts[0][1].columns); changed = sorted({c for p in parts for c in p[2].columns})
    meta = pd.concat([p[0] for p in parts], ignore_index=True); meta["date"] = pd.to_datetime(meta.signal_date)
    X = np.concatenate([p[1].to_numpy("float32") for p in parts]); idx = [names.index(c) for c in changed]
    stored = X[:, idx].copy()
    clean = pd.concat([p[1][changed].assign(**{c: p[2][c] for c in p[2]}) for p in parts]).to_numpy("float32"); del parts
    print("rows", len(meta), "rows touched", int(meta.touched.sum()), "features changed:", changed)
    px = read_df(f"SELECT symbol, date, open FROM stock_ohlcv WHERE date >= '{meta.date.min().date()}' AND COALESCE(is_suspect,0)=0 AND open > 0")
    px["date"] = pd.to_datetime(px.date); px = px.sort_values(["symbol", "date"]); g = px.groupby("symbol").open
    px["ret"] = ((g.shift(-2) / g.shift(-1) - 1) * 100).clip(-20, 20); px["ret2"] = ((g.shift(-3) / g.shift(-2) - 1) * 100).clip(-20, 20)
    meta = meta.merge(px[["symbol", "date", "ret", "ret2"]], on=["symbol", "date"], how="left"); assert len(meta) == len(X)
    liq = (meta.traded >= 5e7).to_numpy()
    for c in ("pivot", "pivot_clean"):
        q = meta[liq & meta[c].notna()]; print(f"TEST 1 {c:11s} IC {ci(daily_rank_ic(q, c, 'ret'))}")
    days = np.array(sorted(meta.date.unique())); d = meta.date.to_numpy(); end = np.datetime64("2100-01-01")
    fd = [(np.flatnonzero(d < days[s - 2]), np.flatnonzero((d >= days[s]) & (d < (days[s + 15] if s + 15 < len(days) else end))))
          for s in (len(days) - 15 * k for k in range(5, 0, -1))]
    y = meta.tb_label.astype(int).to_numpy(); err = {}
    for arm, v in (("stored", stored), ("clean", clean)):
        X[:, idx] = v; sc = np.zeros(len(meta)); sc[:] = np.nan
        for tr, te in fd:
            Xtr, Xte = X[tr], X[te]
            sc[te] = np.mean([LGBMClassifier(n_estimators=300, max_depth=4, learning_rate=0.04, subsample=0.8, subsample_freq=1, min_child_samples=5,
                              class_weight="balanced", random_state=s, n_jobs=6, verbose=-1).fit(Xtr, y[tr]).predict_proba(Xte)[:, 1] for s in (1, 2, 3)], axis=0)
            for t in ("mfe1", "mae1"):
                yy = pd.to_numeric(meta[t]).fillna(0).to_numpy()
                e = err.setdefault((arm, t), np.full(len(meta), np.nan))
                e[te] = np.abs(LGBMRegressor(n_estimators=300, max_depth=3, learning_rate=0.03, subsample=0.8, subsample_freq=1, random_state=42,
                                             n_jobs=6, verbose=-1).fit(Xtr, yy[tr]).predict(Xte) - yy[te])
        meta[arm] = sc; print("[fit]", arm, flush=True)
    T = meta[liq & meta.stored.notna()]; ic = {a: daily_rank_ic(T, a, "ret") for a in ("stored", "clean")}
    for a in ic: print(f"TEST 2 {a:6s} model IC {ci(ic[a])}")
    print("TEST 2 clean minus stored", ci(ic["clean"] - ic["stored"]))
    for t in ("mfe1", "mae1"):
        m = {a: pd.Series(err[a, t]).groupby(meta.date).mean() for a in ("stored", "clean")}
        print(f"EXIT {t} error {m['stored'].mean():.3f} -> {m['clean'].mean():.3f}, change", ci(m["clean"] - m["stored"]))
    X[:, idx] = clean; sus = []
    recent = liq & (meta.date >= "2026-08-04").to_numpy(); R = meta[recent][["date", "ret", "ret2"]].copy()
    for j, n in enumerate(names):
        R["f"] = X[recent, j]
        if R.f.nunique() < 20: continue
        a = daily_rank_ic(R, "f", "ret").mean()
        if abs(a) > 0.05:
            b = daily_rank_ic(R, "f", "ret2").mean(); sus.append((n, round(a, 3), round(b, 3), "SUSPECT" if abs(b) < abs(a) / 3 else ""))
    print("features with |IC| above 0.05 in clean (session 1, session 2):", sorted(sus, key=lambda r: -abs(r[1])))


if __name__ == "__main__":
    load(); grade()
