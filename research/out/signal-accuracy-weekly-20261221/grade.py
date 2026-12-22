"""Weekly signal-accuracy review: what the platform said before the open against what the market did.

Read-only. Run: backend-python/venv/Scripts/python.exe research/out/signal-accuracy-weekly-20261221/grade.py
Every rate is computed per entry date and then averaged. Entry is the first session open after the row's
created_at / generated_at; exit is the close of the h-th session (h=1 is the entry session itself).
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "server"))
warnings.filterwarnings("ignore")

from db_compat import connect, read_df  # noqa: E402
from forward_test_report import load_sessions  # noqa: E402
from signal_eval import calibrated_nw  # noqa: E402

SINCE = "2026-08-13"          # first session after the 2026-08-12 baseline
LAST_WEEK = "2026-12-14"
TECH_FIX = "2026-11-13"       # before this, technical rows carried the previous session's bar
HORIZONS = (1, 5, 21)
FLOORS = {"Rs1cr": 1e7, "Rs5cr": 5e7}
MIN_PRICE = 20.0              # on the PRIOR close, which was known at the decision (AF-20261030-09)
BULL, BEAR = {"BUY", "Bullish"}, {"SELL", "Bearish"}
BUY, SELL = {"Buy", "Strong Buy"}, {"Sell", "Strong Sell"}
OUT = Path(__file__).parent


def naive_t(x):
    x = pd.Series(x).dropna()
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 and x.std(ddof=1) > 0 else np.nan


def line(label, s, h, extra=""):
    s = s.dropna().sort_index()
    c = calibrated_nw(s, h)
    p = f"{c['p_cal']:.3f}" if c["evaluable"] else "n/a"
    print(f"{label:44s} dates {len(s):3d} eff {len(s)/h:5.1f}  mean {s.mean():+7.3f}  naive t {naive_t(s):+5.2f}  cal p {p} {extra}")


con = connect()
sessions = load_sessions(con)
px = read_df("SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv "
             "WHERE date >= '2025-07-25' AND COALESCE(is_suspect,0) = 0 AND open > 0 AND close > 0")
px["date"] = pd.to_datetime(px["date"])
px = px[px["date"].isin(sessions)]
kind = read_df("SELECT symbol, COALESCE(instrument_type,'equity') t FROM nse_stocks").set_index("symbol")["t"]
eq = set(kind[kind == "equity"].index)
px = px[px["symbol"].isin(eq)]
# Point in time: only a symbol the exchange itself listed that day. Drops retired aliases that still carry copied bars
# (POLICYBAZAAR beside POLICYBZR), which would count one company twice and read as "not ranked".
listed = read_df("SELECT DISTINCT symbol, date FROM nse_universe_history WHERE date >= '2025-07-25'")
listed["date"] = pd.to_datetime(listed["date"])
n0 = len(px)
full = px
px = px.merge(listed, on=["symbol", "date"], how="inner")
print(f"bars not in the exchange file for their date and symbol, dropped: {n0 - len(px):,}")
traded = px.assign(k=True).pivot(index="date", columns="symbol", values="k").fillna(False).astype(bool)
px = full[full["symbol"].isin(traded.columns)]     # history keeps its bars; eligibility uses `traded`
W = {f: px.pivot(index="date", columns="symbol", values=f).astype(float) for f in ("open", "close", "volume")}
O, C, V = W["open"], W["close"], W["volume"]
S = C.index
adt = (C * V).rolling(20, min_periods=15).mean().shift(1)
prev = C.shift(1)
ret1 = (C / prev - 1) * 100
gap = (O / prev - 1) * 100
volr = V / V.rolling(20, min_periods=15).mean().shift(1)
hi, lo = C.rolling(252, min_periods=200).max().shift(1), C.rolling(252, min_periods=200).min().shift(1)
fwd = {h: ((C.shift(-(h - 1)) / O - 1) * 100) for h in HORIZONS}
elig = {k: (adt >= v) & (prev >= MIN_PRICE) & O.notna() & traded.reindex(index=S, columns=C.columns, fill_value=False) for k, v in FLOORS.items()}
print(f"bars {len(px):,}  equities {C.shape[1]}  sessions {S[0].date()}..{S[-1].date()}")
big = ret1.loc[SINCE:].where(elig["Rs1cr"]).stack()
print("liquid 1d moves above 25% in size:", {(d.strftime("%m-%d"), s): round(v, 1) for (d, s), v in big[big.abs() > 25].items()})

opens = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=15) for d in S]).tz_localize("Asia/Kolkata")


def entry_session(ts):
    i = opens.searchsorted(pd.DatetimeIndex(ts).tz_convert("Asia/Kolkata"), side="right")
    return pd.DatetimeIndex([S[k] if k < len(S) else pd.NaT for k in i])


# ---------------------------------------------------------------- A. unified_signals
sig = read_df("SELECT symbol, signal_date, signal_source src, signal_type typ, created_at FROM unified_signals "
              "WHERE created_at >= '2026-07-01'")
sig["created_at"] = pd.to_datetime(sig["created_at"], utc=True)
sig["entry"] = entry_session(sig["created_at"])
sig["dir"] = np.where(sig["typ"].isin(BULL), 1, np.where(sig["typ"].isin(BEAR), -1, 0))
print("\n== A0 population by source and stored type since", SINCE)
pop = sig[sig["created_at"] >= SINCE]
print(pop.groupby(["src", "typ"]).size().to_string())
d = pop[(pop["dir"] != 0) & pop["entry"].notna()]
conflict = d.groupby(["src", "entry", "symbol"])["dir"].nunique()
print(f"directional {len(d):,}; same source both ways for one entry (dropped): {(conflict > 1).sum()}")
d = d.drop_duplicates(["src", "entry", "symbol", "dir"])
d = d[~d.duplicated(["src", "entry", "symbol"], keep=False)]


def grade(rows, floor, h, label):
    """Per-date signed return, excess over the same-date universe, win rate and its direction-matched base."""
    E, F = elig[floor], fwd[h]
    out = {}
    for day, g in rows.groupby("entry"):
        if day not in F.index:
            continue
        u = F.loc[day][E.loc[day]].dropna()
        g = g[g["symbol"].isin(u.index)]
        if len(g) == 0 or len(u) < 100:
            continue
        r, s = u.reindex(g["symbol"]).values, g["dir"].values
        up, dn = (u > 0).mean(), (u < 0).mean()
        out[day] = (np.mean(s * r), np.mean(s * (r - u.mean())), np.mean(s * r > 0) * 100,
                    np.mean(np.where(s > 0, up, dn)) * 100, len(g))
    t = pd.DataFrame(out, index=["signed", "excess", "win", "base", "n"]).T
    if len(t) < 3:
        print(f"{label:44s} dates {len(t)}: too few")
        return
    line(label + " signed", t["signed"], h, f" win {t['win'].mean():.1f}% base {t['base'].mean():.1f}%  n {int(t['n'].sum()):,}")
    line(label + " excess", t["excess"], h)


for floor in FLOORS:
    print(f"\n== A1 unified_signals since {SINCE}, first open after created_at, {floor}")
    for src in ("technical", "technical_scan", "screener"):
        x = d[(d["src"] == src) & (d["entry"] >= SINCE)]
        if src == "technical":
            x = x[x["entry"] >= TECH_FIX]
        for h in HORIZONS:
            grade(x, floor, h, f"{src} h={h}")
        if src != "screener":
            for nm, k in (("long", 1), ("short", -1)):
                if (x["dir"] == k).sum() > 100:
                    grade(x[x["dir"] == k], floor, 1, f"{src} {nm} h=1")

old = d.copy()
old["sd"] = pd.to_datetime(old["signal_date"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()
same = old[(old["entry"] == old["sd"]) & (old["entry"] >= SINCE)]
print("\n== A2 baseline convention (created before the signal_date's own open), Rs1cr")
print(same.groupby("src").agg(rows=("symbol", "size"), dates=("entry", "nunique"), last=("entry", "max")).to_string())
for h in HORIZONS:
    grade(same, "Rs1cr", h, f"baseline convention h={h}")

# ---------------------------------------------------------------- B. the published ranking
rec = read_df("SELECT symbol, computed_at, generated_at, classification cls, "
              "penalties->>'pre_penalty_class' pre FROM unified_recommendations_history")
rec["generated_at"] = pd.to_datetime(rec["generated_at"], utc=True)
rec["sess"] = pd.to_datetime(rec["computed_at"].str[:10])
batches = rec[["sess", "generated_at"]].drop_duplicates().sort_values("generated_at")
pick, stale = {}, []
for k, day in enumerate(S):
    if day < pd.Timestamp("2026-08-10"):
        continue
    b = batches[(batches["sess"] <= day) & (batches["generated_at"] < opens[k])]
    if len(b) and b.iloc[-1]["sess"] == day:
        pick[day] = b.iloc[-1]["generated_at"]
    else:
        stale.append(day.strftime("%Y-%m-%d"))
print(f"\n== B0 ranker: {len(pick)} sessions with a pre-open batch for that session; none for {stale}")
bykey = dict(tuple(rec.groupby("generated_at")))
calls = {day: bykey[g].drop_duplicates("symbol").set_index("symbol")["cls"] for day, g in pick.items()}


def bucket(cls, direction):
    if pd.isna(cls):
        return "not_flagged"
    if cls == "Hold":
        return "hold"
    if cls in BUY:
        return "matched" if direction > 0 else "opposite"
    if cls in SELL:
        return "matched" if direction < 0 else "opposite"
    return "unsupported"


BK = ["matched", "opposite", "hold", "not_flagged", "unsupported"]
rows = []


def cohort(name, floor, day, syms, direction, entry_day, h):
    if entry_day not in calls or len(syms) == 0:
        return
    c = calls[entry_day]
    u = elig[floor].loc[entry_day]
    uni = pd.Series([bucket(c.get(s, np.nan), direction) for s in u.index[u]]).value_counts(normalize=True)
    for s in syms:
        rows.append(dict(cohort=name, floor=floor, date=day, symbol=s, dir=direction, h=h, bucket=bucket(c.get(s, np.nan), direction),
                         cls=c.get(s, None), move=float(ret1.at[day, s]) if h == 1 else np.nan,
                         o2c=float(fwd[1].at[day, s]) if h == 1 else np.nan, **{f"ch_{b}": uni.get(b, 0.0) for b in BK}))


for floor in FLOORS:
    for i, day in enumerate(S):
        if day < pd.Timestamp("2026-08-10"):
            continue
        e = elig[floor].loc[day]
        r = ret1.loc[day][e].dropna()
        vr, g = volr.loc[day], gap.loc[day][e].dropna()
        cohort("top10 gainers 1d", floor, day, r.nlargest(10).index, 1, day, 1)
        cohort("top10 losers 1d", floor, day, r.nsmallest(10).index, -1, day, 1)
        cohort("up 4%+ on 1.5x volume", floor, day, r[(r >= 4) & (vr.reindex(r.index) >= 1.5)].index, 1, day, 1)
        cohort("down 4%+ on 1.5x volume", floor, day, r[(r <= -4) & (vr.reindex(r.index) >= 1.5)].index, -1, day, 1)
        cohort("new 52w high", floor, day, r[C.loc[day].reindex(r.index) > hi.loc[day].reindex(r.index)].index, 1, day, 1)
        cohort("new 52w low", floor, day, r[C.loc[day].reindex(r.index) < lo.loc[day].reindex(r.index)].index, -1, day, 1)
        cohort("gap up 3%+", floor, day, g[g >= 3].index, 1, day, 1)
        cohort("gap down 3%+", floor, day, g[g <= -3].index, -1, day, 1)
        shock = r[vr.reindex(r.index) >= 5]
        cohort("volume 5x, closed up", floor, day, shock[shock > 0].index, 1, day, 1)
        cohort("volume 5x, closed down", floor, day, shock[shock < 0].index, -1, day, 1)
        for h in (5, 21):
            j = i - h + 1
            if j < 1:
                continue
            e0 = elig[floor].loc[S[j]]
            rr = (C.loc[day] / prev.loc[S[j]] - 1)[e0].dropna()
            cohort(f"top10 gainers {h}d", floor, day, rr.nlargest(10).index, 1, S[j], h)
            cohort(f"top10 losers {h}d", floor, day, rr.nsmallest(10).index, -1, S[j], h)
m = pd.DataFrame(rows)

for floor in FLOORS:
    for since in ("2026-08-10", LAST_WEEK):
        mm = m[(m["floor"] == floor) & (m["date"] >= since)]
        print(f"\n== B1 movers against the pre-open call, {floor}, since {since}: per-date share %, then averaged [chance in brackets]")
        for (name, h), g in mm.groupby(["cohort", "h"], sort=False):
            pd_ = pd.concat([pd.crosstab(g["date"], g["bucket"], normalize="index").reindex(columns=BK, fill_value=0) * 100,
                             g.groupby("date")[[f"ch_{b}" for b in BK]].first() * 100], axis=1)
            assert np.allclose(pd_[BK].sum(axis=1), 100)
            txt = "  ".join(f"{b} {pd_[b].mean():4.1f}[{pd_['ch_' + b].mean():4.1f}]" for b in BK[:4])
            lift = pd_["matched"] - pd_["ch_matched"]
            opp = pd_["opposite"] - pd_["ch_opposite"]
            cm, co = calibrated_nw(lift, h), calibrated_nw(opp, h)
            f = lambda c: f"{c['p_cal']:.3f}" if c["evaluable"] else "n/a"
            print(f"{name:24s} dates {len(pd_):3d} n {len(g):5d} | {txt} | matched lift {lift.mean():+5.1f} (t {naive_t(lift):+.2f}, p {f(cm)})"
                  f" opposite lift {opp.mean():+5.1f} (t {naive_t(opp):+.2f}, p {f(co)}) | matched {int((g.bucket=='matched').sum())} opposite {int((g.bucket=='opposite').sum())}")

# All Buy and Sell calls at the one horizon the frozen forward test does not hold: entry open to same close.
print("\n== B2 every published call, open to close of the entry session (gross)")
for floor in FLOORS:
    for since in ("2026-08-10", LAST_WEEK):
        t = {}
        for day, c in calls.items():
            if day < pd.Timestamp(since):
                continue
            e = elig[floor].loc[day]
            o2c, g = fwd[1].loc[day][e].dropna(), gap.loc[day][e]
            b, s = o2c[o2c.index.isin(c[c.isin(BUY)].index)], o2c[o2c.index.isin(c[c.isin(SELL)].index)]
            t[day] = dict(buy=b.mean(), buy_x=b.mean() - o2c.mean(), buy_gap_x=g.reindex(b.index).mean() - g.mean(), buy_win=(b > 0).mean() * 100,
                          sell=s.mean(), sell_x=s.mean() - o2c.mean(), up=(o2c > 0).mean() * 100, sell_fell=(s < 0).mean() * 100,
                          fell=(o2c < 0).mean() * 100, nb=len(b), ns=len(s))
        t = pd.DataFrame(t).T
        print(f"{floor} since {since}: Buy rose {t.buy_win.mean():.1f}% (all names {t.up.mean():.1f}%), Sell fell {t.sell_fell.mean():.1f}% (all names {t.fell.mean():.1f}%),"
              f" calls/day {t.nb.mean():.0f} Buy {t.ns.mean():.0f} Sell")
        for col in ("buy", "buy_x", "buy_gap_x", "sell", "sell_x"):
            line(f"  {col}", t[col], 1)

# Sell labels split by what made them: the blend itself, or a risk penalty applied to a Hold/Buy blend.
pres = {day: bykey[g].drop_duplicates("symbol").set_index("symbol")["pre"] for day, g in pick.items()}
print("\n== B3 Sell labels: bearish blend (native) against risk penalty (made from Hold or Buy)")
for floor in FLOORS:
    for since in ("2026-08-10", LAST_WEEK):
        t, cnt = {}, {}
        for day, c in calls.items():
            q = pres[day]
            if day < pd.Timestamp(since) or q.notna().sum() < 100:
                continue
            e = elig[floor].loc[day]
            o2c, r = fwd[1].loc[day][e].dropna(), ret1.loc[day][e].dropna()
            sell = c[c.isin(SELL)].index
            nat, pen = sell[q.reindex(sell).isin(SELL)], sell[q.reindex(sell).isin(BUY | {"Hold"})]
            f5 = fwd[5].loc[day][e].dropna()
            row = {}
            for nm, ix in (("native", nat), ("penalty", pen)):
                a = o2c[o2c.index.isin(ix)]
                row[nm + "_x"] = a.mean() - o2c.mean()
                row[nm + "_fell"] = (a < 0).mean() * 100
                row[nm + "_x5"] = f5[f5.index.isin(ix)].mean() - f5.mean() if len(f5) else np.nan
                row[nm + "_n"] = len(a)
                for tail, top in (("gain", r.nlargest(10).index), ("lose", r.nsmallest(10).index)):
                    row[f"{nm}_{tail}"] = top.isin(ix).sum()
                    row[f"{nm}_{tail}_ch"] = 10 * r.index.isin(ix).mean()
            row["fell"] = (o2c < 0).mean() * 100
            t[day] = row
        t = pd.DataFrame(t).T
        print(f"{floor} since {since}: {len(t)} dates, first {t.index.min().date()}")
        for nm in ("native", "penalty"):
            print(f"  {nm:8s} {t[nm+'_n'].mean():.0f}/day  fell {t[nm+'_fell'].mean():.1f}% (all {t.fell.mean():.1f}%)  in top-10 gainers {t[nm+'_gain'].sum():.0f}"
                  f" (chance {t[nm+'_gain_ch'].sum():.1f}, t {naive_t(t[nm+'_gain']-t[nm+'_gain_ch']):+.2f})  in top-10 losers {t[nm+'_lose'].sum():.0f}"
                  f" (chance {t[nm+'_lose_ch'].sum():.1f}, t {naive_t(t[nm+'_lose']-t[nm+'_lose_ch']):+.2f})")
            line(f"    {nm} open-to-close excess", t[nm + "_x"], 1)
            line(f"    {nm} 5-session excess", t[nm + "_x5"], 5)

# ---------------------------------------------------------------- C. recall of the signal rows, 08-12 method
print("\n== C recall of top-10 daily gainers by bullish signal rows (Rs1cr); expected = sum of 10 x flagged/universe")
for src in ("technical", "technical_scan", "screener"):
    for since in (SINCE, LAST_WEEK):
        x = d[(d["src"] == src) & (d["dir"] == 1) & (d["entry"] >= since)]
        hit = exp = days = low = 0
        diff, dl = {}, {}
        for day, g in x.groupby("entry"):
            r = ret1.loc[day][elig["Rs1cr"].loc[day]].dropna()
            top = r.nlargest(10).index
            a, b = top.isin(g["symbol"]).sum(), 10 * r.index.isin(g["symbol"]).mean()
            hit, exp, days, diff[day] = hit + a, exp + b, days + 1, a - b
            z = r.nsmallest(10).index.isin(g["symbol"]).sum()
            low, dl[day] = low + z, z - b
        print(f"{src:15s} since {since}: {hit} of {days*10}, expected {exp:.1f}, dates {days}, per-date t {naive_t(pd.Series(diff)):+.2f}"
              f"  | same rows among top-10 LOSERS: {low}, t {naive_t(pd.Series(dl)):+.2f}")

# ---------------------------------------------------------------- D. names, last week
wk = m[(m["floor"] == "Rs1cr") & (m["date"] >= LAST_WEEK) & m["cohort"].isin(["top10 gainers 1d", "top10 losers 1d"])]
print("\n== D last week's top-10 movers that were called the opposite way, or not ranked at all")
print(wk[wk["bucket"].isin(["opposite", "not_flagged"])][["date", "symbol", "move", "o2c", "cls", "bucket"]].round(1).to_string(index=False))
nf = m[(m["floor"] == "Rs1cr") & (m["bucket"] == "not_flagged") & (m["h"] == 1)].drop_duplicates(["date", "symbol"])
print("\nnot-ranked mover rows by month:", nf.groupby(nf["date"].dt.strftime("%Y-%m")).size().to_dict())
print("most frequent:", nf["symbol"].value_counts().head(25).to_dict())
share = {day.strftime("%m-%d"): int((~pd.Index(elig["Rs1cr"].columns[elig["Rs1cr"].loc[day]]).isin(calls[day].index)).sum()) for day in calls}
print("liquid names absent from the batch, by session:", share)
