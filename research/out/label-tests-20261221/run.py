"""Label tests A and B, frozen in docs/audits/2026-12-21-label-steadiness-preregistration.md. Read-only.

--check   counts only, no price outcome is computed
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "server"))
from db_compat import read_df  # noqa: E402
from signal_eval import calibrated_nw, newey_west_t, nw_lags  # noqa: E402

CHECK = "--check" in sys.argv
FORWARD = pd.Timestamp("2026-12-22", tz="Asia/Kolkata")
FIXED = 0.54
SETS = {"BULL": .556, "HIGH_VOL": .333, "BEAR": .664, "SIDEWAYS": .615}
SELL, BUY = {"Sell", "Strong Sell"}, {"Buy", "Strong Buy"}

r = read_df("""SELECT symbol, generated_at, classification k, unified_score u, confluence_score c, technical_score t,
                      penalties->>'pre_penalty_class' pk, penalties->>'pre_penalty_score' p
               FROM unified_recommendations_history
               WHERE generated_at >= '2026-11-05' AND penalties->>'pre_penalty_score' IS NOT NULL""")
r["generated_at"] = pd.to_datetime(r["generated_at"], utc=True)
r[["u", "c", "t", "p"]] = r[["u", "c", "t", "p"]].astype(float)
px = read_df("SELECT symbol, date, open, close, volume FROM stock_ohlcv WHERE date >= '2026-09-15' "
             "AND COALESCE(is_suspect,0) = 0 AND open > 0 AND close > 0")
listed = read_df("SELECT DISTINCT symbol, date FROM nse_universe_history WHERE date >= '2026-09-15'")
for f in (px, listed):
    f["date"] = pd.to_datetime(f["date"])
px = px.merge(listed, on=["symbol", "date"])
px = px[px.groupby("date")["symbol"].transform("size") > 1000]
O, C, V = (px.pivot(index="date", columns="symbol", values=f).astype(float) for f in ("open", "close", "volume"))
S = O.index
opens = pd.DatetimeIndex(S + pd.Timedelta(hours=9, minutes=15)).tz_localize("Asia/Kolkata")
elig = ((C * V).rolling(20, min_periods=15).mean().shift(1) >= 5e7) & (C.shift(1) >= 20) & O.notna()

i = opens.searchsorted(pd.DatetimeIndex(r["generated_at"]).tz_convert("Asia/Kolkata"), side="right")
r = r[i < len(S)].assign(entry=S[i[i < len(S)]])
r = r[r["generated_at"] == r.groupby("entry")["generated_at"].transform("max")].drop_duplicates(["entry", "symbol"])

# Test B arms, rebuilt on every scored row
days = {}
hist, used = [], None
for d, x in r.dropna(subset=["c", "t", "p", "u"]).groupby("entry"):
    if len(x) < 300:
        continue
    w = np.linalg.lstsq(x[["c", "t"]].to_numpy(), x["p"].to_numpy(), rcond=None)[0][0]
    live = min(SETS, key=lambda k: abs(SETS[k] - w))
    hist.append(live)
    if used is None or hist[-3:] == [live] * 3:
        used = live
    ratio = (x["u"] / x["p"]).clip(0, 1)
    lab = {}
    for arm, wc in (("LIVE", w), ("FIXED", FIXED), ("PERSIST", w if used == live else SETS[used])):
        s = (wc * x["c"] + (1 - wc) * x["t"]) * ratio
        lab[arm] = pd.Series(np.where(s >= 70, 1, np.where(s <= 30, -1, 0)), index=x["symbol"])
    days[d] = {"w": w, "set": live, **lab}
D = pd.DatetimeIndex(days)
fwd_day = {d: opens[S.get_loc(d)] >= FORWARD for d in D}
churn = pd.DataFrame([{"entry": b, "switch": days[a]["set"] != days[b]["set"],
                       **{m: 100 * (days[a][m].align(days[b][m], join="inner")[0]
                                    != days[a][m].align(days[b][m], join="inner")[1]).mean()
                          for m in ("LIVE", "FIXED", "PERSIST")}} for a, b in zip(D, D[1:])]).set_index("entry")
r["pm"] = r["k"].isin(SELL) & r["pk"].isin(BUY | {"Hold"})
r["ok"] = [bool(elig.at[d, s]) if s in elig.columns else False for d, s in zip(r["entry"], r["symbol"])]
g = r[r["ok"]]
print(f"entry sessions {len(D)}  {D[0].date()}..{D[-1].date()}  forward {sum(fwd_day.values())}")
print("weight sets:", pd.Series({d: days[d]["set"] for d in D}).value_counts().to_dict())
print("recovered weight furthest from its set:", round(max(abs(days[d]["w"] - SETS[days[d]["set"]]) for d in D), 3))
print("rows per date, liquid: penalty-made Sell", round(g.groupby("entry")["pm"].sum().mean(), 1),
      " Hold", round((g["k"] == "Hold").groupby(g["entry"]).sum().mean(), 1))
if CHECK:
    sys.exit()

fwd = {h: (C.shift(-(h - 1)) / O - 1) * 100 for h in (1, 5)}


def excess(day, h):
    f = fwd[h].loc[day][elig.loc[day]].dropna()
    return f - f.mean() if len(f) >= 100 else f.iloc[:0]


def report(label, s, h):
    s = pd.Series(s, dtype=float).dropna().sort_index()
    if len(s) < 8:
        print(f"{label:52s} dates {len(s):3d}  too few")
        return None
    q = calibrated_nw(s, h)
    m, se, _ = newey_west_t(s, nw_lags(len(s), h))
    lo, hi = m - q["crit95"] * se, m + q["crit95"] * se
    print(f"{label:52s} dates {len(s):3d} ({len(s)/h:4.1f} independent)  mean {m:+.3f}%  95% [{lo:+.2f}, {hi:+.2f}]  p {q['p_cal']:.3f}")
    return m, lo, q["p_cal"], len(s) / h


def verdict_a(z):
    if z is None:
        return "too few dates"
    m, lo, p, n = z
    v = "Keep Sell" if m <= -0.30 and p < 0.05 else "Relabel as Hold + risk flag" if lo > -0.50 else "not settled"
    return v if n >= 20 else f"LOW-DATA (the rule would read: {v})"


for name, keep in (("LOOK-BACK", False), ("FORWARD", True)):
    dd = [d for d in D if fwd_day[d] == keep]
    print(f"\n===== {name}: {len(dd)} entry sessions")
    if not dd:
        continue
    for h in (5, 1):
        diff, pm, hold, tail = {}, {}, {}, {}
        for d in dd:
            e = excess(d, h)
            x = g[(g["entry"] == d) & g["symbol"].isin(e.index)]
            a, b = x[x["pm"]]["symbol"], x[x["k"] == "Hold"]["symbol"]
            if len(a) >= 5 and len(b) >= 5:
                pm[d], hold[d] = e[a].mean(), e[b].mean()
                diff[d] = pm[d] - hold[d]
                raw = fwd[h].loc[d]
                tail[d] = ((raw[a] <= -8).mean() * 100, (raw[b] <= -8).mean() * 100)
        print(f"\nA. Penalty-made Sell against Hold, {h} session(s)")
        report("  penalty-made Sell, excess", pm, h)
        report("  Hold, excess", hold, h)
        z = report("  difference", diff, h)
        for k in SETS:
            report(f"    difference while weights were {k}", {d: v for d, v in diff.items() if days[d]["set"] == k}, h)
        if tail:
            q = np.mean(list(tail.values()), axis=0)
            print(f"  share down 8% or more: penalty-made Sell {q[0]:.1f}%, Hold {q[1]:.1f}%")
        if h == 5:
            print("  VERDICT A:", verdict_a(z))
    c = churn.loc[churn.index.isin(dd)]
    print("\nB. Share of names changing label between batches, %")
    print(c.groupby("switch")[["LIVE", "FIXED", "PERSIST"]].mean().round(1).assign(batches=c.groupby("switch").size()).to_string())
    print("  all:", c[["LIVE", "FIXED", "PERSIST"]].mean().round(2).to_dict())
    print("  Buys per batch, min to max:", {m: (min(int((days[d][m] == 1).sum()) for d in dd), max(int((days[d][m] == 1).sum()) for d in dd))
                                            for m in ("LIVE", "FIXED", "PERSIST")})
    for arm in ("FIXED", "PERSIST"):
        res = {}
        for h in (5, 1):
            v = {}
            for d in dd:
                e = excess(d, h)
                a = e[e.index.isin(days[d][arm][days[d][arm] == 1].index)]
                b = e[e.index.isin(days[d]["LIVE"][days[d]["LIVE"] == 1].index)]
                if len(a) >= 5 and len(b) >= 5:
                    v[d] = a.mean() - b.mean()
            res[h] = report(f"  Buys, {arm} minus LIVE, {h} session(s)", v, h)
        gain = c["LIVE"].mean() - c[arm].mean()
        z = res[5]
        ok = z is not None and gain >= 1.0 and z[1] > -0.50
        note = "too few dates" if z is None else ("" if z[3] >= 20 else "LOW-DATA, the rule would read: ") + ("pass" if ok else "fail")
        print(f"  VERDICT B {arm}: churn falls {gain:.2f} points; {note}")
