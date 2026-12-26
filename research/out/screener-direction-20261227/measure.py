"""Can screeners predict direction? Read-only. Rules: docs/audits/2026-12-27-screener-direction-preregistration.md
Run: backend-python/venv/Scripts/python.exe -X utf8 research/out/screener-direction-20261227/measure.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src/server"), str(ROOT / "scripts")]
from db_compat import connect, read_df  # noqa: E402
from factor_backtest import _drop_funds  # noqa: E402
from renamed_symbols import drop_renamed_duplicates  # noqa: E402
from screener_membership_replay import drop_shared, shared_screener_ids  # noqa: E402
from signal_eval import benjamini_hochberg, calibrated_nw, daily_rank_ic, holm, ic_summary  # noqa: E402

SPLIT = "2026-10-01"
MIN_ADT, MIN_PRICE, H = 5e7, 15, (1, 5, 10)


def panel():
    px = read_df("SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv WHERE date >= '2026-02-15' "
                 "AND COALESCE(is_suspect,0)=0 AND close > 0 AND open > 0 AND symbol NOT LIKE 'NIFTY%'")
    px["date"] = pd.to_datetime(px["date"]).dt.strftime("%Y-%m-%d")
    px, _ = drop_renamed_duplicates(_drop_funds(px), read_df)
    sessions = sorted(d for d, n in px.groupby("date").size().items() if n > 500)
    f = {c: px.pivot_table(index="date", columns="symbol", values=c).reindex(sessions)
         for c in ("open", "high", "low", "close", "volume")}
    adt = (f["close"] * f["volume"]).rolling(60, min_periods=30).median()
    ok = (adt >= MIN_ADT) & (f["close"] >= MIN_PRICE) & (f["high"].shift(-1) > f["low"].shift(-1))
    raw = {h: ((f["close"].shift(-h) / f["open"].shift(-1) - 1) * 100).where(ok) for h in H}
    exc = {}
    for h, r in raw.items():
        c = r.clip(r.quantile(.01, axis=1), r.quantile(.99, axis=1), axis=0)
        exc[h] = c.sub(c.mean(axis=1), axis=0)
    return sessions, raw, exc


def events(sessions):
    ev = read_df("SELECT LOWER(source) AS source, screener_id, symbol, appeared_date::date::text AS d FROM screener_appearances")
    ev = ev[ev["d"] > ev.groupby("source")["d"].transform("min")]
    ev = ev[~((ev["source"] == "et_marketstats") & (ev["d"] >= "2026-12-12"))]
    con = connect()
    ev = drop_shared(ev, shared_screener_ids(con))
    con.close()
    pos = np.searchsorted(sessions, ev["d"].to_numpy(), side="right") - 1
    ev = ev[pos >= 0].assign(t=pos[pos >= 0])
    ev["scr"] = ev["source"] + "|" + ev["screener_id"].astype(str)
    return ev[["scr", "symbol", "t"]].drop_duplicates()


def long(ev, m, sessions, name):
    """`m` (date x symbol) looked up at each event."""
    col = pd.Series(range(m.shape[1]), index=m.columns)
    e = ev[ev["symbol"].isin(col.index)]
    return e.assign(**{name: m.to_numpy()[e["t"], col[e["symbol"]].to_numpy()]}).dropna(subset=[name])


def ic(df, sig, ret, h):
    s = daily_rank_ic(df, sig, ret, min_n=200)
    r = ic_summary(s, h)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, s


def book(df, raw, sessions, top=50):
    rows, days = [], sorted(df["t"].unique())
    for t in days[::5]:
        g = df[df["t"] == t].nlargest(top, "score")
        r = raw[5].iloc[t]
        if len(g) == top:
            rows.append((sessions[t], r[g["symbol"]].mean(), r.mean()))
    b = pd.DataFrame(rows, columns=["d", "ret", "uni"])
    x = b["ret"] - b["uni"]
    tstat = lambda v: v.mean() / (v.std(ddof=1) / len(v) ** .5)
    return {"periods": len(b), "gross_excess": round(x.mean(), 3), "t_gross": round(tstat(x), 2),
            "net30": round(x.mean() - .3, 3), "net50": round(x.mean() - .5, 3), "t_net50": round(tstat(x - .5), 2),
            "long_only_net50": round(b["ret"].mean() - .5, 3), "universe": round(b["uni"].mean(), 3)}


def learned(ev, exc5, sessions, planted=None):
    e = long(ev, exc5 if planted is None else planted, sessions, "x")
    m = e.pivot_table(index="t", columns="scr", values="x", aggfunc="mean").reindex(range(len(sessions)))
    n = m.notna().cumsum().shift(5)
    w = (m.fillna(0).cumsum().shift(5) / n * (n / (n + 20))).where(n >= 10)
    s = long(ev, pd.DataFrame(0.0, index=exc5.index, columns=exc5.columns), sessions, "z").drop(columns="z")
    wl = w.stack().rename("w").rename_axis(["t", "scr"]).reset_index()
    return s.merge(wl, on=["t", "scr"]).groupby(["t", "symbol"])["w"].mean().rename("score").reset_index()


def with_ret(s, exc, sessions):
    for h in H:
        s = long(s, exc[h], sessions, f"e{h}") if h == 1 else s.merge(
            long(s[["t", "symbol"]], exc[h], sessions, f"e{h}"), on=["t", "symbol"], how="left")
    return s.assign(date=[sessions[t] for t in s["t"]])


def main():
    out = {}
    sessions, raw, exc = panel()
    ev = events(sessions)
    print(f"{len(ev):,} events, {ev['scr'].nunique()} screeners, sessions {sessions[ev['t'].min()]}..{sessions[-1]}, "
          f"universe/day {exc[1].notna().sum(axis=1).iloc[-60:].median():.0f}")

    s = with_ret(learned(ev, exc[5], sessions), exc, sessions)
    fam, series = {}, {}
    for h in H:
        fam[f"learned_h{h}"], series[h] = ic(s, "score", f"e{h}", h)
    out["book"] = book(s, raw, sessions)

    bias = read_df("SELECT LOWER(source)||'|'||screener_id AS scr, MAX(CASE signal_bias WHEN 'bullish' THEN 1 WHEN 'bearish' "
                   "THEN -1 ELSE 0 END) AS b FROM screener_catalog GROUP BY 1")
    lab = ev.merge(bias, on="scr").groupby(["t", "symbol"])["b"].mean().rename("label").reset_index()
    lab = with_ret(lab, exc, sessions)
    for h in H:
        fam[f"labels_h{h}"], _ = ic(lab, "label", f"e{h}", h)
    keys = ["learned_h1", "learned_h5", "labels_h1", "labels_h5"]
    out["holm"] = dict(zip(keys, holm([fam[k]["p_cal"] for k in keys])))

    cnt = with_ret(ev.groupby(["t", "symbol"]).size().rename("n").reset_index(), exc, sessions)
    cnt["abs5"] = cnt["e5"].abs()
    out["count_vs_movement_h5"], _ = ic(cnt.dropna(subset=["e5"]), "n", "abs5", 5)
    out["count_vs_direction_h5"], _ = ic(cnt, "n", "e5", 5)

    e5 = long(ev, exc[5], sessions, "x")
    g = e5.groupby(["scr", "t"])["x"].agg(["mean", "size"])
    m = g.loc[g["size"] >= 3, "mean"].unstack("scr").sort_index()
    half = m.index.map(lambda t: sessions[t] < SPLIT)
    a, b = m[half], m[~half]
    use = [c for c in m if a[c].count() >= 20 and b[c].count() >= 20]
    pa = [calibrated_nw(a[c], 5, reps=1000)["p_cal"] for c in use]
    pick = [c for c, k in zip(use, benjamini_hochberg([p if p == p else 1.0 for p in pa], .10)) if k]
    pb = [calibrated_nw(b[c], 5, reps=4000)["p_cal"] for c in pick]
    conf = [c for c, k in zip(pick, holm(pb) if pb else []) if k and np.sign(a[c].mean()) == np.sign(b[c].mean())]
    ma, mb = a[use].mean(), b[use].mean()
    out["screeners"] = {"testable": len(use), "picked_in_discovery": len(pick),
                        "same_sign_in_confirmation": int(sum(np.sign(ma[c]) == np.sign(mb[c]) for c in pick)),
                        "confirmed": conf, "rank_corr_between_halves": round(ma.corr(mb, method="spearman"), 3),
                        "same_sign_share_all": round(float((np.sign(ma) == np.sign(mb)).mean()), 3)}
    names = read_df("SELECT LOWER(source)||'|'||screener_id AS scr, MAX(screener_name) AS name FROM screener_catalog GROUP BY 1").set_index("scr")["name"]
    tab = pd.DataFrame({"name": names.reindex(use), "disc_exc5": ma, "conf_exc5": mb, "disc_p": pa,
                        "disc_dates": a[use].count(), "conf_dates": b[use].count()}).sort_values("disc_exc5")
    tab.round(4).to_csv(Path(__file__).with_name("per_screener.csv"), index_label="screener")

    rng = np.random.default_rng(0)
    s["rand"] = rng.normal(size=len(s))
    s["plant"] = s["e5"].fillna(0) + rng.normal(0, 40, len(s))
    out["control_random_h5"], _ = ic(s, "rand", "e5", 5)
    out["control_planted_h5"], _ = ic(s, "plant", "e5", 5)
    out["ic"] = fam
    Path(__file__).with_name("result.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf8")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
