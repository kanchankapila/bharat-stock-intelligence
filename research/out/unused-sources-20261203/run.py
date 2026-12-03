"""Unused data sources through the standard test. Pre-registered:
docs/audits/2026-12-03-unused-sources-preregistration.md. Read-only. Run from the repo root."""
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

sys.path.insert(0, os.path.join("src", "server"))
import signal_eval as se  # noqa: E402
from db_compat import connect  # noqa: E402

COST = 0.30
PX_START = "2026-05-15"
con = connect()
con.execute("SET TRANSACTION READ ONLY")
con.execute("SET LOCAL statement_timeout = '300s'")


def q(sql, params=()):
    return pd.DataFrame([dict(r) for r in con.execute(sql, params).fetchall()])


def load_px(start, symbols=None):
    px = q("SELECT symbol, date::text AS date, open, close, volume FROM stock_ohlcv "
           "WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0", (start,))
    px["date"] = pd.to_datetime(px["date"])
    n = px.groupby("date").symbol.nunique()
    px = px[px.date.isin(n[n >= 1000].index)].sort_values(["symbol", "date"]).reset_index(drop=True)
    g = px.groupby("symbol")
    px["adt"] = (px.close * px.volume).groupby(px.symbol).transform(lambda x: x.rolling(20, min_periods=20).median()) / 1e7
    px["elig"] = (px.adt >= 10) & (px.close >= 20)
    return px


def add_forward(px, h=5):
    g = px.groupby("symbol")
    px["o1"], px["oh"] = g.open.shift(-1), g.open.shift(-(1 + h))
    px["r_h5"] = (px.oh / px.o1 - 1) * 100
    px.loc[px.r_h5.abs() > 50, "r_h5"] = np.nan
    return px


# ---------------- panel + harness gate ----------------
px = add_forward(load_px(PX_START))
print(f"panel {len(px):,} rows, sessions {px.date.nunique()}, {px.date.min().date()}..{px.date.max().date()}")
rng = np.random.default_rng(0)
cand = px[px.r_h5.notna() & (px.date >= "2026-08-01") & (px.date <= "2026-11-15")]
sample = cand.iloc[rng.choice(len(cand), 30, replace=False)]
bad = 0
for r in sample.itertuples():
    rows = con.execute("SELECT open FROM stock_ohlcv WHERE symbol = ? AND date > ? AND COALESCE(is_suspect, 0) = 0 "
                       "AND open > 0 AND close > 0 AND date IN (SELECT date FROM stock_ohlcv WHERE date >= ? "
                       "GROUP BY date HAVING count(*) >= 1000) ORDER BY date LIMIT 6",
                       (r.symbol, r.date.strftime("%Y-%m-%d"), PX_START)).fetchall()
    exp = (rows[5][0] / rows[0][0] - 1) * 100 if len(rows) == 6 else np.nan
    if not (abs(exp - r.r_h5) < 1e-9):
        bad += 1
print(f"HARNESS GATE: {30 - bad}/30 panel forward returns equal independent SQL -> {'PASS' if bad == 0 else 'FAIL'}")
if bad:
    sys.exit("harness gate failed; candidates not read")

# ---------------- candidate signals ----------------
sessions = pd.DatetimeIndex(sorted(px.date.unique()))
base = px[["symbol", "date", "close", "elig", "r_h5"]].copy()

tp = q("SELECT symbol, left(fetched_at,10) AS d, avg(mean) AS m FROM mc_price_forecast WHERE mean > 0 GROUP BY 1, 2")
tp["d"] = pd.to_datetime(tp["d"])
tp = tp.sort_values("d")
b = base.sort_values("date")
m0 = pd.merge_asof(b, tp.rename(columns={"d": "d0", "m": "m0"}), left_on="date", right_on="d0", by="symbol",
                   tolerance=pd.Timedelta("30D"), direction="backward")
b2 = base.assign(date_lag=base.date - pd.Timedelta("14D")).sort_values("date_lag")
m1 = pd.merge_asof(b2, tp.rename(columns={"d": "d1", "m": "m1"}), left_on="date_lag", right_on="d1", by="symbol",
                   tolerance=pd.Timedelta("60D"), direction="backward")[["symbol", "date", "m1"]]
base = m0.merge(m1, on=["symbol", "date"], how="left")
base["P1"] = base.m0 / base.close - 1
base["P2"] = base.m0 / base.m1 - 1

tl = q("SELECT symbol, date::text AS d, piotroski_f, relp_sector_qtr_change_pct, instihold_pct, np_growth_qtr_yoy_pct, "
       "peg_ttm, roe_a FROM trendlyne_stock_metrics_history")
tl["d"] = pd.to_datetime(tl["d"])
tl["T5"] = np.where(tl.peg_ttm > 0, -tl.peg_ttm, np.nan)
tl = tl.rename(columns={"piotroski_f": "T1", "relp_sector_qtr_change_pct": "T2", "instihold_pct": "T3",
                        "np_growth_qtr_yoy_pct": "T4", "roe_a": "T6"})[["symbol", "d", "T1", "T2", "T3", "T4", "T5", "T6"]]
base = pd.merge_asof(base.sort_values("date"), tl.sort_values("d"), left_on="date", right_on="d", by="symbol",
                     tolerance=pd.Timedelta("5D"), direction="backward")

sa = q("SELECT symbol, appeared_date::date::text AS d, count(*) AS c FROM screener_appearances "
       "WHERE appeared_date >= '2026-07-01' GROUP BY 1, 2")
sa["d"] = pd.to_datetime(sa["d"])
sa_min = sa.d.min()
piv = sa.pivot_table(index="d", columns="symbol", values="c", aggfunc="sum").reindex(sessions).fillna(0)
new5 = piv.rolling(5, min_periods=5).sum().stack().rename("S1").reset_index().rename(columns={"level_0": "date", "d": "date"})
new5.columns = ["date", "symbol", "S1"]
base = base.merge(new5, on=["symbol", "date"], how="left")
print(f"screener entries start {sa_min.date()}; price-target snapshots {len(tp):,}; trendlyne rows {len(tl):,}")

SIGNALS = [("P1", "tp_upside"), ("P2", "tp_rev"), ("T1", "piotroski_f"), ("T2", "relp_sector_qtr_chg"),
           ("T3", "instihold_pct"), ("T4", "np_growth_qtr_yoy"), ("T5", "-peg_ttm"), ("T6", "roe_a"), ("S1", "sc_new5")]
results = []  # (id, p, net, halves_same_sign, evaluable)

print("\n===== daily cross-sectional signals (h5) =====")
for sid, name in SIGNALS:
    u = base[base.elig & base[sid].notna() & base.r_h5.notna()].copy()
    if sid == "S1":
        u = u[u.date >= sa_min + pd.Timedelta("7D")]
    ic = se.daily_rank_ic(u, sid, "r_h5")
    names = u.groupby("date").symbol.count()
    n_dates, med_names = len(ic), (float(names.median()) if len(names) else 0.0)
    if n_dates < 60 or med_names < 50:
        print(f"{sid} {name}: NOT EVALUABLE: {n_dates} graded dates (need 60), median {med_names:.0f} names/date (need 50); "
              f"needs about {max(60 - n_dates, 0)} more sessions"
              + (f" and ~{max(50 - med_names, 0):.0f} more names/date" if med_names < 50 else ""))
        results.append((sid, 1.0, float("nan"), False, False))
        continue
    s = se.ic_summary(ic, horizon=5)
    mde = (1.96 + 0.84) * ic.std(ddof=1) / math.sqrt(n_dates / 5)
    side = "top" if s["mean_ic"] > 0 else "bottom"
    bk = se.turnover_book(u, sid, "r_h5", step=5, side=side, cost_rt=COST)
    bs = se.book_summary(bk)
    ex = bk.net - bk.universe
    p = float(2 * t_dist.sf(abs(bs["t"]), len(ex) - 1)) if bs["t"] == bs["t"] else 1.0
    h = len(ex) // 2
    hm1, hm2 = ex.iloc[:h].mean(), ex.iloc[h:].mean()
    halves = bool(hm1 > 0) == bool(hm2 > 0)
    print(f"{sid} {name}: dates {n_dates}, names/date {med_names:.0f}, IC {s['mean_ic']:+.4f} (calibrated p {s['p_cal']:.3f}, crit95 {s['crit95']:.2f}), "
          f"min detectable IC {mde:.3f}\n   book {side}: net {bs['net_excess']:+.3f}%/5d (t {bs['t']:+.2f}, {bs['periods']} periods), "
          f"gross {bs['gross_excess']:+.3f}%, turnover {bs['avg_turnover']:.0%}, halves {hm1:+.3f}/{hm2:+.3f} same sign {halves}")
    results.append((sid, p, bs["net_excess"], halves, True))

# ---------------- E1/E2 event study: beat/miss label ----------------
print("\n===== E1/E2 beat/miss label event study =====")
hm = q("SELECT symbol, quarter, type FROM mc_estimates_hits_misses WHERE type IN ('positive','negative','inline')")
ev = q("SELECT symbol, to_char(period_end,'Mon YYYY') AS quarter, "
       "(min(broadcast_ts) AT TIME ZONE 'Asia/Kolkata')::date::text AS bdate FROM nse_results_filings "
       "WHERE broadcast_ts IS NOT NULL GROUP BY 1, 2")
ev = hm.merge(ev, on=["symbol", "quarter"]).dropna(subset=["bdate"])
ev["bdate"] = pd.to_datetime(ev.bdate).astype("datetime64[ns]")
ev = ev[ev.bdate >= "2024-06-01"]
big = load_px("2024-04-01")
calendar = pd.DatetimeIndex(sorted(big.date.unique()))
big = big.set_index(["symbol", "date"])
opn = big.open.unstack("symbol").reindex(calendar)
elg = big.elig.unstack("symbol").reindex(calendar)
res_e = {}
for sid, h in (("E1", 5), ("E2", 20)):
    ent = np.searchsorted(calendar.values, ev.bdate.values, side="right")  # first session strictly after the broadcast date
    ex_i = ent + h
    ok = (ent < len(calendar)) & (ex_i < len(calendar))
    rows = []
    for (sym, lab, bd, e0, e1) in zip(ev.symbol[ok], ev.type[ok], ev.bdate[ok], ent[ok], ex_i[ok]):
        if sym not in opn.columns or e0 < 1:
            continue
        o0, o1 = opn.iat[e0, opn.columns.get_loc(sym)], opn.iat[e1, opn.columns.get_loc(sym)]
        if not (o0 > 0 and o1 > 0) or not bool(elg.iat[e0 - 1, elg.columns.get_loc(sym)]):
            continue
        r = (o1 / o0 - 1) * 100
        if abs(r) > 50:
            continue
        rows.append((sym, lab, bd, e0, e1, r))
    E = pd.DataFrame(rows, columns=["symbol", "label", "bdate", "e0", "e1", "r"])
    uni = ((opn.shift(-h).loc[:, :] / opn - 1) * 100).where(elg.shift(1).fillna(False))   # eligible names, open to open
    U = pd.Series(uni.mean(axis=1).to_numpy(), index=np.arange(len(calendar)))
    E["exc"] = E.r - U.reindex(E.e0).to_numpy()
    E = E.dropna(subset=["exc"])
    n_pos, n_neg = int((E.label == "positive").sum()), int((E.label == "negative").sum())
    seasons = E.bdate.dt.to_period("Q").nunique()
    if len(E) < 1000 or n_pos < 1 or n_neg < 1 or seasons < 8:
        print(f"{sid} h{h}: NOT EVALUABLE: {len(E)} events (need 1000), {seasons} seasons (need 8)")
        results.append((sid, 1.0, float("nan"), False, False))
        continue
    pos, neg = E[E.label == "positive"], E[E.label == "negative"]
    spread = pos.exc.mean() - neg.exc.mean()
    dates = np.array(sorted(E.bdate.unique()))
    agg = E.assign(p=(E.label == "positive"), n=(E.label == "negative")).groupby("bdate").apply(
        lambda g: pd.Series({"sp": g.exc[g.p].sum(), "np": g.p.sum(), "sn": g.exc[g.n].sum(), "nn": g.n.sum()})).reindex(dates)
    A = agg.to_numpy(dtype=float)
    rg = np.random.default_rng(0)
    idx = rg.integers(0, len(A), size=(2000, len(A)))
    S = A[idx].sum(axis=1)  # 2000 x 4
    ok_b = (S[:, 1] > 0) & (S[:, 3] > 0)
    boot_sp = S[ok_b, 0] / S[ok_b, 1] - S[ok_b, 2] / S[ok_b, 3]
    boot_pos = S[ok_b, 0] / S[ok_b, 1]
    p = float(min(1.0, 2 * min((boot_sp <= 0).mean(), (boot_sp >= 0).mean())))
    lo, hi = np.percentile(boot_sp, [2.5, 97.5])
    mid = pd.Timestamp(dates[len(dates) // 2])
    def sp(m):
        a, b2 = E[m & (E.label == "positive")].exc.mean(), E[m & (E.label == "negative")].exc.mean()
        return a - b2
    h1, h2 = sp(E.bdate < mid), sp(E.bdate >= mid)
    net_pos = pos.exc.mean() - COST
    print(f"{sid} h{h}: events {len(E)} (pos {n_pos}, neg {n_neg}, inline {int((E.label == 'inline').sum())}), seasons {seasons}\n"
          f"   spread pos-neg {spread:+.3f}% (95% date-cluster CI [{lo:+.3f}, {hi:+.3f}], p {p:.3f}); long-positive net of cost {net_pos:+.3f}%; "
          f"halves {h1:+.3f} / {h2:+.3f}")
    bneg = S[ok_b, 2] / S[ok_b, 3]
    lo_n, hi_n = np.percentile(bneg, [2.5, 97.5])
    lo_p, hi_p = np.percentile(boot_pos, [2.5, 97.5])
    inl = E[E.label == "inline"].exc.mean()
    print(f"   DESCRIPTIVE (decomposition of the spread, not a new test): mean excess positive {pos.exc.mean():+.3f}% [{lo_p:+.3f}, {hi_p:+.3f}], "
          f"inline {inl:+.3f}%, negative {neg.exc.mean():+.3f}% [{lo_n:+.3f}, {hi_n:+.3f}]; short-negative after 0.30% cost {-neg.exc.mean() - COST:+.3f}%")
    results.append((sid, p, net_pos, (h1 > 0) == (h2 > 0) and h1 * h2 > 0, True))

# ---------------- Holm over the evaluable family ----------------
ev_res = [r for r in results if r[4]]
print(f"\n===== Holm at 5% over the {len(ev_res)} evaluable of {len(results)} tests =====")
keep = se.holm([r[1] for r in ev_res]) if ev_res else []
for r, k in zip(ev_res, keep):
    ok = k and r[2] > 0 and r[3]
    print(f"  {r[0]}: p {r[1]:.4f} holm {'Y' if k else 'n'}, net {r[2]:+.3f}%, halves same sign {r[3]} -> {'PASS' if ok else 'FAIL'}")
print("not evaluable:", ", ".join(r[0] for r in results if not r[4]) or "none")
