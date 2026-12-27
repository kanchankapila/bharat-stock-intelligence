"""Offline test of docs/audits/2026-12-27-all-memberships-preregistration.md (AF-20261106-04).

Reads production, writes only to --out-dir, and never registers or saves a model.
    python scripts/measure_all_membership_model.py --out-dir <dir>      # stages are cached in <dir>
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src/server"), str(ROOT / "scripts")]

START = dt.date(2026, 7, 1)
COLS = ["screener_bull_count", "screener_bear_count", "screener_cat_breadth", "screener_tier1_count",
        "screener_momentum_score", "screener_name_signal", "screener_alpha_score"]
ARMS, BLOCKS, GAP_DAYS, HOLD, COST = ("old", "all", "no_et"), 5, 21, 5, 0.50


def build_history(conn) -> pd.DataFrame:
    import screener_features_fetcher as F
    import screener_membership_replay as R
    days = [dt.date.fromisoformat(r[0]) for r in conn.execute(
        "SELECT DISTINCT date::date::text FROM technical_signals WHERE date >= ? ORDER BY 1", (START.isoformat(),)).fetchall()]
    ep = R.attach_last_seen(R.load_episodes(conn, START), R.load_last_seen(conn))
    out = []
    for day in days:
        with contextlib.redirect_stdout(io.StringIO()):
            meta = F.load_screener_meta(conn, day.isoformat())
        opened = R.new_arm(ep, day)
        for arm, members in (("old", R.old_arm(ep, day)), ("all", opened),
                             ("no_et", opened[opened["source"] != "et_marketstats"])):
            f = R.features(members, meta, F.compute_features)
            if len(f):
                out.append(f[COLS].rename_axis("symbol").reset_index().assign(date=day.isoformat(), arm=arm))
        print(day, len(opened), flush=True)
    return pd.concat(out, ignore_index=True)


def with_arm(rows: pd.DataFrame, hist: pd.DataFrame, arm: str) -> pd.DataFrame:
    """`rows` with the seven columns replaced by the arm's values; no membership or no rating history is blank."""
    h = hist[hist["arm"] == arm].set_index(["symbol", "date"])[COLS]
    key = pd.MultiIndex.from_arrays([rows["symbol"], rows["signal_date"].astype(str).str[:10]])
    return rows.assign(**{c: h[c].reindex(key).to_numpy(dtype=float) for c in COLS})


def blocks(dates) -> list[tuple[str, str]]:
    d = sorted(x for x in set(dates) if x >= START.isoformat())
    return [(b[0], b[-1]) for b in np.array_split(np.array(d[len(d) // 2:]), BLOCKS)]


def forward_returns(conn) -> pd.DataFrame:
    px = pd.DataFrame([tuple(r) for r in conn.execute(
        "SELECT symbol, date::date::text, open, close, volume FROM stock_ohlcv WHERE date >= '2026-05-15' "
        "AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0").fetchall()],
        columns=["symbol", "date", "o", "c", "v"]).astype({"o": float, "c": float, "v": float}).sort_values(["symbol", "date"])
    g = px.groupby("symbol")
    px["adt"] = (px["c"] * px["v"] / 1e7).groupby(px["symbol"]).transform(lambda s: s.rolling(20, min_periods=15).mean())
    px["ret"] = (g["c"].shift(-HOLD) / g["o"].shift(-1) - 1) * 100
    return px[(px["adt"] >= 5) & px["ret"].abs().lt(60)][["symbol", "date", "ret"]]


def nw_t(x, lags: int = HOLD) -> float:
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    v = e @ e / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, min(lags, n - 1) + 1))
    return float(x.mean() / np.sqrt(v / n)) if v > 0 else float("nan")


def summary(x: pd.Series) -> dict:
    x = x.dropna(); h = len(x) // 2
    return {"dates": len(x), "independent": round(len(x) / HOLD, 1), "mean": round(float(x.mean()), 4), "t": round(nw_t(x), 2),
            "t_half1": round(nw_t(x[:h]), 2), "t_half2": round(nw_t(x[h:]), 2)}


def grade(pred: pd.DataFrame, ret: pd.DataFrame) -> dict:
    d = pred.merge(ret, on=["symbol", "date"])
    per = {}
    for day, g in d.groupby("date"):
        if len(g) < 100:
            continue
        r = {f"ic_{a}": g[a].corr(g["ret"], method="spearman") for a in ARMS}
        top = {a: set(g.nlargest(len(g) // 10, a)["symbol"]) for a in ARMS}
        for a in ARMS:
            r[f"net_{a}"] = g.loc[g["symbol"].isin(top[a]), "ret"].mean() - g["ret"].mean() - COST
            r[f"kept_{a}"] = len(top[a] & top["old"]) / len(top["old"])
        per[day] = r
    p = pd.DataFrame.from_dict(per, orient="index").sort_index()
    late = p[p.index > "2026-11-19"]
    res = {"arms": {a: {"ic": summary(p[f"ic_{a}"]), "net_top_decile": summary(p[f"net_{a}"]),
                        "kept_of_old": round(float(p[f"kept_{a}"].mean()), 3)} for a in ARMS}}
    for a, b in (("all", "old"), ("no_et", "old"), ("no_et", "all")):
        diff = p[f"ic_{a}"] - p[f"ic_{b}"]
        s = summary(diff)
        res[f"{a}_minus_{b}"] = {**s, "after_2026_11_19": summary(late[f"ic_{a}"] - late[f"ic_{b}"]) if len(late) > 5 else None,
                                 "eligible": bool(s["mean"] > 0 and s["t_half1"] > -2 and s["t_half2"] > -2)}
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", required=True, type=Path)
    out = ap.parse_args().out_dir
    out.mkdir(parents=True, exist_ok=True)
    from db_compat import connect
    conn = connect()

    def cached(name, make):
        f = out / f"{name}.pkl"
        if not f.exists():
            make().to_pickle(f)
        return pd.read_pickle(f)

    hist = cached("history", lambda: build_history(conn))
    import ml_ensemble as M
    rows = cached("rows", lambda: M.load_training_data(label="triple_barrier").sort_values("signal_date").reset_index(drop=True))
    day = rows["signal_date"].astype(str).str[:10]
    preds = []
    for i, (a, b) in enumerate(blocks(day)):
        def fit_block():
            test = (day >= a) & (day <= b)
            train = day < (dt.date.fromisoformat(a) - dt.timedelta(days=GAP_DAYS)).isoformat()
            got = rows.loc[test, ["symbol"]].assign(date=day[test])
            for arm in ARMS:
                df = with_arm(rows, hist, arm)
                X, _ = M.drop_retired_source_features(df, M.build_features(df))
                tr = df[train]
                hz = int(pd.to_numeric(tr["horizon_days"], errors="coerce").median() or 15)
                np.random.seed(42)
                ens = M.train_ensemble(X[train].reset_index(drop=True), tr["outcome"].astype(int).reset_index(drop=True),
                                       dates=tr["signal_date"].reset_index(drop=True), horizon_days=hz)
                got[arm] = M.predict_proba_ensemble(ens, X[test])
                print(f"block {i + 1}/{BLOCKS} {a}..{b} {arm} trained on {int(train.sum())}", flush=True)
            return got.groupby(["symbol", "date"], as_index=False)[list(ARMS)].mean()
        preds.append(cached(f"pred{i}", fit_block))
    res = grade(pd.concat(preds, ignore_index=True), forward_returns(connect()))  # a connection opened hours ago may be gone
    (out / "result.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
