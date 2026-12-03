"""T1 tilt, P1 stock PCR, RS1 RSI definitions. Pre-registered (with the T1 amendment):
docs/audits/2026-12-03-unblocked-measurements-preregistration.md. Read-only. Run from the repo root with an
interpreter that has pyarrow (the production venv has none; the parquet snapshots need it)."""
import json
import math
import os
import sys
import traceback

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

sys.path.insert(0, os.path.dirname(__file__))
from common import COST, add_forward, harness_gate, load_px, q, se  # noqa: E402

START = "2026-03-01"
px = add_forward(load_px(START), hs=(1, 5))
print(f"panel {len(px):,} rows, sessions {px.date.nunique()}, {px.date.min().date()}..{px.date.max().date()}")
harness_gate(px, START)
sessions = pd.DatetimeIndex(sorted(px.date.unique()))


def book(u, sig, ret, step, qq, side):
    bk = se.turnover_book(u, sig, ret, step=step, q=qq, side=side, cost_rt=COST)
    bs = se.book_summary(bk)
    ex = bk.net - bk.universe
    p = float(2 * t_dist.sf(abs(bs["t"]), len(ex) - 1)) if bs.get("t", float("nan")) == bs.get("t") else 1.0
    h = len(ex) // 2
    return bs, p, ex.iloc[:h].mean(), ex.iloc[h:].mean()


def ic_line(u, sig, ret, h):
    ic = se.daily_rank_ic(u, sig, ret)
    s = se.ic_summary(ic, horizon=h)
    names = u.dropna(subset=[sig, ret]).groupby("date").symbol.count()
    return ic, s, float(names.median()) if len(names) else 0.0


# ======================= T1 signal-quality tilt =======================
print("\n===== T1 signal-quality tilt (AF-20261118-03) =====")
try:
    snap = "data/ranker_snapshots"
    days = sorted(d for d in os.listdir(snap) if len(d) == 10 and os.path.exists(f"{snap}/{d}/stock_scores.parquet"))
    w = q("SELECT signal_type, SUM(weight * sample_count) / SUM(sample_count) AS w FROM signal_type_weights "
          "WHERE sample_count > 0 GROUP BY signal_type")
    tw = {r.signal_type: float(r.w) for r in w.itertuples() if r.signal_type and r.w is not None}
    print(f"snapshot dates {len(days)} ({days[0]}..{days[-1]}); current type weights {len(tw)}: "
          f"{sum(1 for v in tw.values() if v <= 0.7)} at or below 0.7, {sum(1 for v in tw.values() if v >= 1.0)} at or above 1.0")
    sj = q("SELECT symbol, date::text AS d, signals_json FROM technical_signals WHERE date >= ? AND signals_json IS NOT NULL",
           (days[0][:8] + "01",))
    types = {}
    for r in sj.itertuples():
        try:
            ts = [s.get("type") for s in json.loads(r.signals_json) if isinstance(s, dict)]
        except Exception:
            continue
        types[(r.symbol, r.d)] = ts
    tdates = sorted({d for _, d in types})
    rows = []
    for d in days:
        ss = pd.read_parquet(f"{snap}/{d}/stock_scores.parquet")
        win = [x for x in tdates if x <= d][-3:]
        for r in ss.itertuples():
            ws = [tw[t] for x in win for t in types.get((r.symbol, x), []) if t in tw]
            mult = max(0.7, min(1.4, max(ws))) if ws else 1.0
            rows.append((r.symbol, pd.Timestamp(d), float(r.score), mult))
    T = pd.DataFrame(rows, columns=["symbol", "date", "score", "mult"])
    T["final_t"] = np.where((T.score > 0) & (T.score < 100), (T.score - 50) / 2, np.nan)
    T["final_u"] = T.final_t / T.mult
    vc = T.mult.round(3).value_counts()
    print(f"engine rows {len(T):,}; multiplier prevalence: " + ", ".join(f"{k}: {v:,} ({v / len(T):.1%})" for k, v in vc.head(6).items()))

    def cls(f, s):
        return np.where(s >= 100, "Buy", np.where(s <= 0, "Sell", np.where(f > 10, "Buy", np.where(f < -5, "Sell", "Hold"))))
    T["cls_t"], T["cls_u"] = cls(T.final_t, T.score), cls(T.final_u, T.score)
    per = T.groupby("date").apply(lambda g: pd.Series({
        "buy_t": (g.cls_t == "Buy").sum(), "buy_u": (g.cls_u == "Buy").sum(),
        "sell_t": (g.cls_t == "Sell").sum(), "sell_u": (g.cls_u == "Sell").sum(),
        "changed": (g.cls_t != g.cls_u).sum(), "n": len(g)}))
    print(f"per date (median): Buy {per.buy_t.median():.0f} tilted vs {per.buy_u.median():.0f} untilted; "
          f"Sell {per.sell_t.median():.0f} vs {per.sell_u.median():.0f}; labels changed {per.changed.median():.0f} of {per.n.median():.0f}")
    # tilted names move toward zero: of setup names (mult 0.7) how many are positive vs negative
    m07 = T[T.mult.round(3) == 0.7]
    print(f"mult 0.7 rows: final > 0 on {(m07.final_t > 0).mean():.1%}, < 0 on {(m07.final_t < 0).mean():.1%}")
    U = T.merge(px[["symbol", "date", "elig", "r_h5"]], on=["symbol", "date"], how="inner")
    U = U[U.elig]
    ic_t, s_t, nn = ic_line(U, "final_t", "r_h5", 5)
    ic_u, s_u, _ = ic_line(U, "final_u", "r_h5", 5)
    diff = (ic_t - ic_u).dropna()
    cal = se.calibrated_nw(diff, 5)
    print(f"LOW-DATA (31 dates, NOT EVALUABLE under the 60-date rule) h5 rank IC: tilted {s_t.get('mean_ic', float('nan')):+.4f}, "
          f"untilted {s_u.get('mean_ic', float('nan')):+.4f}, paired diff {diff.mean():+.4f} (calibrated p {cal['p_cal']:.3f}, "
          f"{len(diff)} dates, names/date {nn:.0f})")
    T.to_csv("research/out/unblocked-20261203/tilt_rows.csv.gz", index=False)
except Exception:
    traceback.print_exc()

# ======================= P1 stock PCR =======================
print("\n===== P1 stock PCR, cost-aware (AF-20261113-27) =====")
try:
    pc = q("SELECT symbol, date::text AS d, expiry, pcr FROM so_stock_oi_summary WHERE pcr IS NOT NULL")
    dup = pc.groupby(["symbol", "d"]).size()
    print(f"so_stock_oi_summary rows {len(pc):,}; symbol-date keys {len(dup):,}; keys with > 1 row {(dup > 1).sum():,} (mean pcr used)")
    pc = pc.groupby(["symbol", "d"], as_index=False).pcr.mean()
    pc["date"] = pd.to_datetime(pc.d)
    ts = q("SELECT symbol, date::text AS d, pcr_oi FROM technical_signals WHERE pcr_oi IS NOT NULL AND date >= '2026-06-01'")
    ts["date"] = pd.to_datetime(ts.d)
    ts = ts.groupby(["symbol", "date"], as_index=False).pcr_oi.mean()
    B = px[["symbol", "date", "elig", "r_h1", "r_h5"]].merge(pc[["symbol", "date", "pcr"]], on=["symbol", "date"])
    B = B.merge(ts, on=["symbol", "date"], how="left")
    B = B[B.elig]
    for sig in ("pcr", "pcr_oi"):
        u = B.dropna(subset=[sig])
        for h in (5, 1):
            ic, s, nn = ic_line(u, sig, f"r_h{h}", h)
            n_dates = len(ic)
            tag = "PRIMARY" if (sig == "pcr" and h == 5) else "secondary"
            if n_dates < 60 or nn < 50:
                print(f"{sig} h{h} [{tag}]: NOT EVALUABLE: {n_dates} graded dates (need 60), median {nn:.0f} names/date (need 50)")
                continue
            mde = (1.96 + 0.84) * ic.std(ddof=1) / math.sqrt(n_dates / h)
            side = "top" if s["mean_ic"] > 0 else "bottom"
            bs, p, h1, h2 = book(u, sig, f"r_h{h}", step=h, qq=0.2, side=side)
            ok = (s["p_cal"] < 0.05) and bs["net_excess"] > 0 and (h1 > 0) == (h2 > 0)
            print(f"{sig} h{h} [{tag}]: dates {n_dates}, names/date {nn:.0f}, IC {s['mean_ic']:+.4f} (calibrated p {s['p_cal']:.3f}, "
                  f"halves {s['half_1']:+.4f}/{s['half_2']:+.4f}), min detectable IC {mde:.3f}\n"
                  f"   quintile book {side}: net {bs['net_excess']:+.3f}%/{h}d (t {bs['t']:+.2f}, p {p:.3f}, {bs['periods']} periods), "
                  f"gross {bs['gross_excess']:+.3f}%, turnover {bs['avg_turnover']:.0%}, halves {h1:+.3f}/{h2:+.3f}"
                  + (f"  -> {'PASS' if ok else 'FAIL'}" if tag == "PRIMARY" else ""))
except Exception:
    traceback.print_exc()

# ======================= RS1 RSI definitions =======================
print("\n===== RS1 two RSI definitions in technical_signals.rsi (AF-20261119-15) =====")
try:
    c = q("SELECT symbol, date::text AS d, close FROM stock_ohlcv WHERE date >= '2025-12-01' AND close > 0")
    c["date"] = pd.to_datetime(c.d)
    c["close"] = c.close.astype(float)
    c = c.sort_values(["symbol", "date"])
    dlt = c.groupby("symbol").close.diff()
    c["g"], c["l"] = dlt.clip(lower=0), (-dlt).clip(lower=0)
    gs = c.groupby("symbol")
    ag, al = gs.g.transform(lambda x: x.rolling(14, min_periods=14).mean()), gs.l.transform(lambda x: x.rolling(14, min_periods=14).mean())
    c["cutler"] = np.where(al == 0, 100.0, 100 - 100 / (1 + ag / al.replace(0, np.nan)))
    wg = gs.g.transform(lambda x: x.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean())
    wl = gs.l.transform(lambda x: x.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean())
    c["wilder"] = np.where(wl == 0, 100.0, 100 - 100 / (1 + wg / wl.replace(0, np.nan)))
    c.loc[ag.isna(), "cutler"] = np.nan
    c.loc[wg.isna(), "wilder"] = np.nan
    st = q("SELECT symbol, date::text AS d, rsi FROM technical_signals WHERE rsi IS NOT NULL AND date >= '2026-05-18'")
    st["date"] = pd.to_datetime(st.d)
    R = st.merge(c[["symbol", "date", "cutler", "wilder"]], on=["symbol", "date"])
    R = R[R.date >= "2026-05-18"].dropna(subset=["cutler", "wilder"])
    mc, mw = (R.rsi - R.cutler).abs() <= 0.5, (R.rsi - R.wilder).abs() <= 0.5
    R["origin"] = np.select([mc & mw, mc, mw], ["both", "cutler", "wilder"], "neither")
    print(f"stored rows matched to recomputed bars: {len(R):,} of {len(st):,}")
    tab = pd.crosstab(R.date.dt.to_period("M"), R.origin, normalize="index").round(3)
    print(tab.to_string())
    print(f"overall: " + ", ".join(f"{k} {v:.1%}" for k, v in R.origin.value_counts(normalize=True).items()))
    print(f"Spearman cutler vs wilder (same bars): {R.cutler.corr(R.wilder, method='spearman'):.4f}; "
          f"median |cutler - wilder| {(R.cutler - R.wilder).abs().median():.2f}")
    opp = ((R.cutler > 70) != (R.wilder > 70)) | ((R.cutler < 30) != (R.wilder < 30))
    print(f"rows where the two disagree on a 70/30 threshold side: {opp.mean():.1%}")
    U = R.merge(px[["symbol", "date", "elig", "r_h5"]], on=["symbol", "date"])
    U = U[U.elig]
    ic_c, s_c, nn = ic_line(U, "cutler", "r_h5", 5)
    ic_w, s_w, _ = ic_line(U, "wilder", "r_h5", 5)
    ic_s, s_s, _ = ic_line(U, "rsi", "r_h5", 5)
    dd = (ic_c - ic_w).dropna()
    cal = se.calibrated_nw(dd, 5)
    print(f"h5 rank IC ({len(ic_c)} dates, names/date {nn:.0f}): cutler {s_c['mean_ic']:+.4f} (p_cal {s_c['p_cal']:.3f}), "
          f"wilder {s_w['mean_ic']:+.4f} (p_cal {s_w['p_cal']:.3f}), stored {s_s['mean_ic']:+.4f}; "
          f"paired cutler - wilder {dd.mean():+.4f} (calibrated p {cal['p_cal']:.3f})")
except Exception:
    traceback.print_exc()
