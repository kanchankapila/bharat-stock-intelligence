"""Pre-registered: docs/audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md. Read-only.

    python study.py extract   # one read of production, cached outside the repo
    python study.py analyse   # offline
"""
import bisect
import datetime as dt
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "niftytrader-early-movement-20261217"))
from study import q, tstat  # noqa: E402  (same read-only connection and t-stat as the companion study)

CACHE = "C:/Users/amitk/AppData/Local/Temp/claude/s/205609169784/scratchpad/nt_timing_close_extract.pkl"
T_BAR = 2.39
S1 = ["todayGapUP", "todayStockOpenHigh", "orb5minHigh"]
S5 = ["todayGapUP", "todayStockOpenHigh", "orb5minHigh", "range52WeekHigh", "higherHighHigherLow"]
W5 = ["todayGapDown", "todayStockOpenLow", "orb5minLow", "range52WeekLow", "lowerHighLowerLow"]
COVER = ["todayAbove20SMA", "todayBelow20SMA"]
IST = "Asia/Kolkata"


def runs_frame(runs):
    runs = runs[(runs.total_filters > 1) & runs.status.isin(["SUCCESS", "PARTIAL"])].copy()
    runs["ts"] = pd.to_datetime(runs.timestamp, utc=True, format="mixed")
    ist = runs.ts.dt.tz_convert(IST)
    runs["d"], runs["hm"] = ist.dt.date, ist.dt.strftime("%H:%M:%S")
    return runs.sort_values("ts")


def extract():
    runs = runs_frame(q("SELECT id, timestamp::text AS timestamp, total_filters, status FROM live_screener_runs"))
    b1 = runs[runs.hm.between("09:30:00", "14:59:59") & (runs.d >= dt.date(2026, 8, 11))]
    b2 = runs[runs.hm.between("15:00:00", "15:35:00")].groupby("d").tail(1)
    ids = [int(x) for x in pd.concat([b1.id, b2.id]).unique()]
    app = q("SELECT run_id, symbol, filter_key FROM live_screener_appearances WHERE run_id = ANY(%s) AND filter_key = ANY(%s)",
            (ids, sorted(set(S5 + W5 + COVER))))
    buys = q("SELECT symbol, generated_at FROM unified_recommendations_history WHERE classification IN ('Buy','Strong Buy')")
    n915 = q("""SELECT (datetime AT TIME ZONE 'Asia/Kolkata')::date AS d, count(*) AS n FROM intraday_ohlcv
                WHERE interval = '15m' AND datetime >= '2026-06-30'
                  AND to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI:SS') = '09:15:00' GROUP BY 1""")
    bars = q("""SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata')::date AS d,
                       to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI') AS t, open
                FROM intraday_ohlcv
                WHERE interval = '15m' AND datetime >= '2026-08-11' AND symbol = ANY(%s)
                  AND extract(second FROM datetime) = 0 AND extract(minute FROM datetime)::int %% 15 = 0
                  AND to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI') BETWEEN '09:15' AND '15:00'""",
             (sorted(buys.symbol.unique().tolist()),))
    daily = q("SELECT symbol, date AS d, open, close, volume FROM stock_ohlcv WHERE date >= '2026-05-15'")
    ca = q("""SELECT symbol, ex_date AS d FROM corporate_actions
              WHERE ex_date >= '2026-06-01' AND lower(action_type) SIMILAR TO '%%(split|bonus|right)%%'
              UNION SELECT symbol, record_date FROM stock_corporate_action_history
              WHERE record_date >= '2026-06-01' AND action_type IN ('split','bonus','rights')""")
    stocks = q("""SELECT symbol, (is_asm::text IN ('1','true','t') OR coalesce(gsm_stage::text,'') NOT IN ('','0')) AS surv
                  FROM nse_stocks""")
    return dict(runs=runs, app=app, buys=buys, n915=n915, bars=bars, daily=daily, ca=ca, stocks=stocks)


def next_bar(ts):
    """IST HH:MM of the first 15m bar starting strictly after ts."""
    t = ts.tz_convert(IST)
    base = t.replace(second=0, microsecond=0, nanosecond=0)
    m = (base.minute // 15 + 1) * 15
    nb = base.replace(minute=0) + pd.Timedelta(minutes=m)
    return nb.strftime("%H:%M")


def usable_sets(app, run_ids, sets, label, out):
    sub = app[app.run_id.isin(run_ids)]
    keep = []
    for f in sets:
        has = sub[sub.filter_key == f].run_id.nunique()
        share_empty = 1 - has / max(len(run_ids), 1)
        out.append(f"   {label} filter {f}: empty in {share_empty:.0%} of {len(run_ids)} decision captures")
        if share_empty <= 0.5:
            keep.append(f)
    return keep


def adt_table(daily):
    d = daily.copy()
    d["d"] = pd.to_datetime(d.d).dt.date
    d = d.sort_values(["symbol", "d"])
    d["to"] = d.close * d.volume / 1e7
    d["adt"] = d.groupby("symbol")["to"].transform(lambda s: s.shift(1).rolling(20, min_periods=15).mean())
    return d


def halves(s):
    s = pd.Series(s).dropna()
    h = len(s) // 2
    return s.iloc[:h].mean(), s.iloc[h:].mean()


def judge(s, label, extra=""):
    s = pd.Series(s).dropna()
    a, b = halves(s)
    ok = len(s) > 2 and abs(tstat(s)) >= T_BAR and np.sign(a) == np.sign(b)
    return ok, (f"{label}: n {len(s)} | mean {s.mean():+.4f} t {tstat(s):+.2f} | halves {a:+.4f} / {b:+.4f} | "
                f"BAR {'PASS' if ok else 'FAIL'}{extra}")


def b1(x, out, liquid=False):
    runs, app = x["runs"], x["app"]
    n915 = x["n915"]
    sessions = sorted(pd.to_datetime(n915[n915.n >= 2000].d).dt.date)
    sessions = [s for s in sessions if s.weekday() < 5 and s >= dt.date(2026, 8, 11)]
    buys = x["buys"].copy()
    buys["g"] = pd.to_datetime(buys.generated_at, utc=True)
    starts = [pd.Timestamp(f"{s} 09:15", tz=IST) for s in sessions]
    idx = [bisect.bisect_right(starts, g) for g in buys.g]
    buys["s"] = [sessions[i] if i < len(sessions) else None for i in idx]
    buys = buys.dropna(subset=["s"]).drop_duplicates(["symbol", "s"])
    if liquid:
        adt = adt_table(x["daily"])[["symbol", "d", "adt"]].rename(columns={"d": "s"})
        buys = buys.merge(adt, on=["symbol", "s"], how="left")
        buys = buys[buys.adt >= 10]
    surv = set(x["stocks"][x["stocks"].surv.fillna(False).astype(bool)].symbol)
    buys = buys[~buys.symbol.isin(surv)]
    day_runs = runs[runs.hm.between("09:30:00", "14:59:59")]
    dec = day_runs[day_runs.hm <= "09:44:59"].groupby("d").head(1)
    sset = usable_sets(app, set(dec.id), S1, "B1", out) if not liquid else S1
    mem = app[app.run_id.isin(set(day_runs.id))]
    cover = mem[mem.filter_key.isin(COVER)].groupby("run_id").symbol.apply(set).to_dict()
    flag = mem[mem.filter_key.isin(sset)].groupby("run_id").symbol.apply(set).to_dict()
    bars = x["bars"].copy()
    bars["d"] = pd.to_datetime(bars.d).dt.date
    op = bars.set_index(["symbol", "d", "t"]).open.to_dict()
    rows = []
    for s, g in buys.groupby("s"):
        caps = day_runs[day_runs.d == s]
        dcap = dec[dec.d == s]
        if dcap.empty:
            continue
        rid, rts = int(dcap.id.iloc[0]), dcap.ts.iloc[0]
        later = caps[(caps.ts > rts) & (caps.hm <= "14:45:59")]
        for sym in g.symbol:
            if sym not in cover.get(rid, set()):
                continue
            e0, ed = op.get((sym, s, "09:15")), op.get((sym, s, next_bar(rts)))
            flagged = sym in flag.get(rid, set())
            et = ed
            if flagged:
                et = op.get((sym, s, "15:00"))
                for lid, lts in zip(later.id, later.ts):
                    if sym in cover.get(int(lid), set()) and sym not in flag.get(int(lid), set()):
                        et = op.get((sym, s, next_bar(lts)))
                        break
            if not all(v is not None and v > 0 for v in (e0, ed, et)):
                continue
            rows.append((s, sym, flagged, 100 * np.log(e0 / ed), 100 * np.log(e0 / et), et == op.get((sym, s, "15:00")) and flagged))
    r = pd.DataFrame(rows, columns=["s", "sym", "flag", "sD", "sT", "forced"])
    if r.empty:
        out.append("B1: no trades")
        return
    fl = r[r.flag]
    per = fl.groupby("s").apply(lambda g: (g.sT - g.sD).mean() if len(g) >= 3 else np.nan).dropna()
    allT = r.groupby("s").sT.mean()
    tag = "B1 (ADT>=10cr, reported only)" if liquid else "B1 timing: flagged trades, s_T - s_D"
    ok, line = judge(per, tag)
    adopt = ok and allT.mean() > 0 and tstat(allT) >= 2.0
    out.append(line)
    out.append(f"   all covered trades: s_T {allT.mean():+.4f}% (t {tstat(allT):+.2f}) | s_D {r.groupby('s').sD.mean().mean():+.4f}% "
               f"(t {tstat(r.groupby('s').sD.mean()):+.2f}) | trades {len(r)}, flagged {r.flag.mean():.1%}, "
               f"forced to 15:00 {fl.forced.mean() if len(fl) else 0:.1%} | sessions {r.s.nunique()}"
               + ("" if liquid else f" | ADOPT {'PASS' if adopt else 'FAIL'}"))


def b2(x, out):
    runs, app = x["runs"], x["app"]
    dec = runs[runs.hm.between("15:00:00", "15:35:00")].groupby("d").tail(1)
    s5 = usable_sets(app, set(dec.id), S5, "B2", out)
    w5 = usable_sets(app, set(dec.id), W5, "B2", out)
    d = adt_table(x["daily"])
    cal = sorted(d.groupby("d").symbol.nunique().loc[lambda s: s >= 2000].index)
    pos = {c: i for i, c in enumerate(cal)}
    piv = {k: d.pivot_table(index="d", columns="symbol", values=k).reindex(cal) for k in ("open", "close", "adt")}
    surv = set(x["stocks"][x["stocks"].surv.fillna(False).astype(bool)].symbol)
    bad = set()
    for s, cd in x["ca"].itertuples(index=False):
        i = bisect.bisect_left(cal, pd.Timestamp(cd).date())
        for j in range(i - 6, i + 2):
            if 0 <= j < len(cal):
                bad.add((s, cal[j]))
    res = {"H1": {}, "H5": {}, "rawH1": {}, "rawH5": {}, "r0H1": {}}
    book = {"H1": {}, "H5": {}}
    for rid, D in zip(dec.id, dec.d):
        if D not in pos or pos[D] < 1 or pos[D] + 5 >= len(cal) or D < dt.date(2026, 6, 30):
            continue
        i = pos[D]
        sub = app[app.run_id == rid]
        cov = set(sub[sub.filter_key.isin(COVER)].symbol) - surv
        cnt = sub[sub.filter_key.isin(s5)].groupby("symbol").size().sub(
            sub[sub.filter_key.isin(w5)].groupby("symbol").size(), fill_value=0)
        f = pd.DataFrame({"symbol": sorted(cov)})
        f["score"] = f.symbol.map(cnt).fillna(0)
        f = f[f.symbol.isin(piv["close"].columns)]
        cl, opn, adt = piv["close"], piv["open"], piv["adt"]
        f["adt"] = adt.iloc[i].reindex(f.symbol).to_numpy()
        f["r0"] = (cl.iloc[i] / cl.iloc[i - 1] - 1).reindex(f.symbol).to_numpy()
        f["H1"] = ((cl.iloc[i + 1] / opn.iloc[i + 1] - 1) * 100).reindex(f.symbol).clip(-20, 20).to_numpy()
        f["H5"] = ((cl.iloc[i + 5] / opn.iloc[i + 1] - 1) * 100).reindex(f.symbol).clip(-40, 40).to_numpy()
        f = f[(f.adt >= 10) & ~pd.Series(list(zip(f.symbol, [D] * len(f))), index=f.index).isin(bad)]
        f = f.dropna(subset=["r0", "H1", "H5"])
        if len(f) < 50:
            continue
        rs, rr = f.score.rank(), f.r0.rank()
        beta = np.cov(rs, rr)[0, 1] / rr.var() if rr.var() > 0 else 0
        f["resid"] = rs - beta * rr
        for h in ("H1", "H5"):
            res[h][D] = f.resid.rank().corr(f[h].rank())
            res["raw" + h][D] = f.score.rank().corr(f[h].rank())
            k = max(int(round(0.1 * len(f))), 1)
            cut = f.score.sort_values(kind="mergesort").iloc[k - 1]
            bk = f[f.score < 0] if cut >= 0 else f[f.score <= cut]
            if len(bk) >= 5:
                book[h][D] = (bk[h].mean(), f[h].mean())
        res["r0H1"][D] = f.r0.rank().corr(f.H1.rank())
    for h, cost in (("H1", 0.18), ("H5", 0.22)):
        s = pd.Series(res[h]).sort_index()
        bk = pd.DataFrame(book[h], index=["b", "mu"]).T.sort_index()
        if h == "H5":
            keep = s.index[::5]
            s, bk = s.loc[keep], bk.reindex(keep).dropna()
        ok, line = judge(s, f"B2-{h} residual IC (beyond the day's own return)")
        ex = bk.b - bk.mu - cost
        win = ok and ex.mean() > 0 and tstat(ex) >= 2
        out.append(line)
        out.append(f"   weakness book: gross excess {(bk.b - bk.mu).mean():+.3f}% net {ex.mean():+.3f}% (t {tstat(ex):+.2f}) "
                   f"days {len(bk)} | WINNING {'PASS' if win else 'FAIL'} | context: raw-score IC "
                   f"{pd.Series(res['raw' + h]).mean():+.4f}, all-session residual IC {pd.Series(res[h]).mean():+.4f}")
    r0 = pd.Series(res["r0H1"])
    out.append(f"   context: day's own return vs H1 IC {r0.mean():+.4f} (t {tstat(r0):+.2f})")


def analyse(x):
    out = []
    b1(x, out)
    b1(x, out, liquid=True)
    b2(x, out)
    return "\n".join(out)


def main():
    if sys.argv[1] == "extract":
        x = extract()
        with open(CACHE, "wb") as fh:
            pickle.dump(x, fh)
        print({k: len(v) for k, v in x.items()})
        return
    with open(CACHE, "rb") as fh:
        print(analyse(pickle.load(fh)))


if __name__ == "__main__":
    main()
