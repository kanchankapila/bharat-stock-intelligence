"""Pre-registered: docs/audits/2026-12-17-niftytrader-early-movement-preregistration.md. Read-only.

    python study.py extract   # one read of production, cached outside the repo
    python study.py analyse   # offline; prints every arm against its frozen bar
    python study.py smoke     # one session, counts only, no returns printed
"""
import bisect
import os
import pickle
import sys

import numpy as np
import pandas as pd
import psycopg2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "server"))
from db_compat import database_url  # noqa: E402

START = "2026-06-30"
CACHE = "C:/Users/amitk/AppData/Local/Temp/claude/s/205609169784/scratchpad/nt_early_extract.pkl"
RT, RT_SEC, T_BAR, DISC = 0.30, 0.18, 2.50, 0.60
FILTERS = ["todayNR7", "yesterdayNR7", "todayGapUP", "todayGapDown", "yesterdayGapUP", "yesterdayGapDown",
           "todayStockOpenHigh", "todayStockOpenLow", "weeklyStockOpenHigh", "weeklyStockOpenLow", "orb5minHigh",
           "orb5minLow", "range52WeekHigh", "range52WeekLow", "higherHighHigherLow", "lowerHighLowerLow", "insideDay",
           "outsideDay", "todayAbove20SMA", "todayBelow20SMA", "todayAbove50SMA", "todayBelow50SMA",
           "todayAbove200SMA", "todayBelow200SMA"]
BREADTH = [("orb5minHigh", 1), ("orb5minLow", -1), ("todayStockOpenLow", 1), ("todayStockOpenHigh", -1),
           ("todayAbove20SMA", 1), ("todayBelow20SMA", -1)]


def q(sql, params=None):
    dsn = database_url().replace("postgresql+psycopg2://", "postgresql://", 1)
    with psycopg2.connect(dsn, options="-c default_transaction_read_only=on -c statement_timeout=900000",
                          application_name="claude-nt-early-study") as c:
        return pd.read_sql(sql, c, params=params)


def pick_runs(runs):
    runs = runs[(runs.total_filters > 1) & runs.status.isin(["SUCCESS", "PARTIAL"])].copy()
    runs["ts"] = pd.to_datetime(runs.timestamp, utc=True, format="mixed")
    ist = runs.ts.dt.tz_convert("Asia/Kolkata")
    runs["d"], runs["hm"] = ist.dt.date, ist.dt.strftime("%H:%M:%S")
    dec = runs[runs.hm.between("10:00:00", "10:14:59")].sort_values("ts").groupby("d").head(1)
    prev = runs[runs.hm.between("09:45:00", "09:59:59")].sort_values("ts").groupby("d").tail(1)
    return dec[["d", "id", "ts"]], prev[["d", "id", "ts"]]


def extract(only_day=None):
    runs = q("SELECT id, timestamp::text AS timestamp, total_filters, status FROM live_screener_runs")
    dec, prev = pick_runs(runs)
    if only_day:
        dec, prev = dec[dec.d == only_day], prev[prev.d == only_day]
    ids = [int(x) for x in pd.concat([dec.id, prev.id])]
    app = q("SELECT run_id, symbol, filter_key FROM live_screener_appearances "
            "WHERE run_id = ANY(%s) AND filter_key = ANY(%s)", (ids, FILTERS))
    start = str(only_day) if only_day else START
    bars = q("""
        SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata')::date AS d,
               to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI') AS t, open, high, low, close
        FROM intraday_ohlcv
        WHERE interval = '15m' AND datetime >= %s::date AND datetime < %s::date + interval '1 day' * %s
          AND extract(second FROM datetime) = 0 AND extract(minute FROM datetime)::int %% 15 = 0
          AND to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI')
              IN ('09:15','09:30','09:45','10:15','15:00')""", (start, start, 1 if only_day else 400))
    daily = q("SELECT symbol, date AS d, close, volume FROM stock_ohlcv WHERE date >= %s::date - 45", (start,))
    ca = q("""SELECT symbol, ex_date AS d FROM corporate_actions
              WHERE ex_date >= %s AND lower(action_type) SIMILAR TO '%%(split|bonus|right)%%'
              UNION SELECT symbol, record_date FROM stock_corporate_action_history
              WHERE record_date >= %s AND action_type IN ('split','bonus','rights')""", (start, start))
    stocks = q("""SELECT symbol, fno_eligible::text IN ('1','true','t') AS fno,
                  (is_asm::text IN ('1','true','t') OR coalesce(gsm_stage::text,'') NOT IN ('','0')) AS surv
                  FROM nse_stocks""")
    return dict(dec=dec, prev=prev, app=app, bars=bars, daily=daily, ca=ca, stocks=stocks)


def build(x):
    bars = x["bars"].copy()
    bars["d"] = pd.to_datetime(bars.d).dt.date
    n915 = bars[bars.t == "09:15"].groupby("d").symbol.nunique()
    sessions = sorted(d for d, n in n915.items() if n >= 2000 and pd.Timestamp(d).weekday() < 5)
    sessions = [d for d in sessions if d in set(x["dec"].d)]
    bars = bars[bars.d.isin(sessions)]
    w = bars.pivot_table(index=["symbol", "d"], columns="t", values=["open", "high", "low", "close"])
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.reset_index()
    daily = x["daily"].copy()
    daily["d"] = pd.to_datetime(daily.d).dt.date
    daily = daily.sort_values(["symbol", "d"])
    daily["to"] = daily.close * daily.volume / 1e7
    daily["adt"] = daily.groupby("symbol")["to"].transform(lambda s: s.shift(1).rolling(20, min_periods=15).mean())
    w = w.merge(daily[["symbol", "d", "close", "adt"]].rename(columns={"close": "dclose"}), on=["symbol", "d"], how="left")
    w = w[(w["close_15:00"] / w.dclose - 1).abs() <= 0.03]
    bad = set()
    for s, d in x["ca"].itertuples(index=False):
        i = bisect.bisect_left(sessions, pd.Timestamp(d).date())
        for j in (i - 1, i, i + 1):
            if 0 <= j < len(sessions):
                bad.add((s, sessions[j]))
    w = w[~pd.Series(list(zip(w.symbol, w.d)), index=w.index).isin(bad)]
    w = w.merge(x["stocks"], on="symbol", how="left")
    w = w[~w.surv.fillna(False).astype(bool)]
    w["fno"] = w.fno.fillna(False).astype(bool)
    w = w[w["high_10:15"] != w["low_10:15"]]
    w["r"] = ((w["close_15:00"] / w["open_10:15"] - 1) * 100).clip(-20, 20)
    hi = w[["high_09:15", "high_09:30", "high_09:45"]].max(axis=1)
    lo = w[["low_09:15", "low_09:30", "low_09:45"]].min(axis=1)
    w["fh_range"] = (hi - lo) / w["open_09:15"]
    w = w.dropna(subset=["r", "fh_range", "adt"])
    run_d = dict(zip(x["dec"].id, x["dec"].d)) | dict(zip(x["prev"].id, x["prev"].d))
    app = x["app"].copy()
    app["d"] = app.run_id.map(run_d)
    app["which"] = np.where(app.run_id.isin(set(x["dec"].id)), "dec", "prev")
    return w, app, sessions


def tstat(s):
    s = pd.Series(s).dropna()
    return s.mean() / (s.std(ddof=1) / np.sqrt(len(s))) if len(s) > 2 else float("nan")


def verdict(daily_stat, label, extra=""):
    s = pd.Series(daily_stat).dropna()
    h = len(s) // 2
    a, b = s.iloc[:h].mean(), s.iloc[h:].mean()
    ok = abs(tstat(s)) >= T_BAR and np.sign(a) == np.sign(b)
    return ok, (f"{label}: days {len(s)} | mean {s.mean():+.4f} t {tstat(s):+.2f} | halves {a:+.4f} / {b:+.4f} | "
                f"BAR {'PASS' if ok else 'FAIL'}{extra}")


def daily_ic(df, sig, tgt):
    out = {}
    for d, g in df.groupby("d"):
        if len(g) >= 50 and g[sig].nunique() > 1:
            out[d] = g[sig].rank().corr(g[tgt].rank())
    return pd.Series(out).sort_index()


def tails_book(df, sig, side):
    rows = []
    for d, g in df.groupby("d"):
        k = max(3, round(0.02 * len(g)))
        if len(g) < 50 or g[sig].nunique() <= 1:
            continue
        o = g.sort_values(sig, kind="mergesort")
        top, bot = o.r.iloc[-k:].mean(), o.r.iloc[:k].mean()
        lo_, hi_ = (top, bot) if side > 0 else (bot, top)
        rows.append((d, lo_, hi_, g.r.mean()))
    return pd.DataFrame(rows, columns=["d", "long", "short", "mu"]).set_index("d")


def composite(mem, w, weights):
    s = mem.assign(wt=mem.filter_key.map(weights).fillna(0)).groupby(["symbol", "d"]).wt.sum()
    out = w[["symbol", "d"]].merge(s.rename("c").reset_index(), on=["symbol", "d"], how="left")
    return out.c.fillna(0).to_numpy()


def learn(mem, w, days):
    m = mem[mem.d.isin(days)].merge(w[["symbol", "d", "r"]], on=["symbol", "d"])
    mu = w[w.d.isin(days)].groupby("d").r.mean()
    m["ex"] = m.r - m.d.map(mu)
    return m.groupby("filter_key").ex.mean()


def analyse(x, uni_name="F&O ADT>=10cr", judged=True):
    w, app, sessions = build(x)
    w = w[(w.fno & (w.adt >= 10))] if judged else w[w.adt >= 5]
    nd = int(len(sessions) * DISC)
    disc, hold = set(sessions[:nd]), set(sessions[nd:])
    dec = app[app.which == "dec"][["symbol", "d", "filter_key"]]
    prv = app[app.which == "prev"][["symbol", "d", "filter_key"]]
    ent = dec.merge(prv, on=["symbol", "d", "filter_key"], how="left", indicator=True)
    ent = ent[ent._merge == "left_only"].drop(columns="_merge")
    ent = ent[ent.d.isin(set(prv.d))]
    out = [f"== universe {uni_name}: sessions {len(sessions)} ({sessions[0]}..{sessions[-1]}), discovery {nd}, "
           f"holdout {len(sessions) - nd}, median names/day {int(w.groupby('d').size().median())}"]

    # A1 movement beyond the first-hour range
    cnt = dec.groupby(["symbol", "d"]).size().rename("n")
    a1 = w.merge(cnt.reset_index(), on=["symbol", "d"], how="left").fillna({"n": 0})
    a1["absr"] = a1.r.abs()
    res = []
    for d, g in a1.groupby("d"):
        rx, rb = g.n.rank(), g.fh_range.rank()
        beta = np.cov(rx, rb)[0, 1] / rb.var() if rb.var() > 0 else 0
        res.append(pd.Series(rx - beta * rb, index=g.index))
    a1["resid"] = pd.concat(res)
    ok1, line = verdict(daily_ic(a1, "resid", "absr"), "A1 movement (filter count beyond first-hour range) vs |r|")
    base = daily_ic(a1, "fh_range", "absr")
    out += [line, f"   context, not judged: first-hour range alone vs |r| IC {base.mean():+.4f} t {tstat(base):+.2f}"]

    # A2 extreme tails of the learned composite, holdout only
    wts = learn(dec, w, disc)
    w2 = w.copy()
    w2["c"] = composite(dec, w2, wts)
    h2 = w2[w2.d.isin(hold)]
    ic2 = daily_ic(h2, "c", "r")
    ok2, line = verdict(ic2, "A2 extreme-tail composite IC (holdout)")
    out.append(line)
    out += book_lines(h2, "c", np.sign(daily_ic(w2[w2.d.isin(disc)], "c", "r").mean()), ok2)
    rng = np.random.default_rng(20261217)
    shuf = []
    for d, g in dec[dec.d.isin(hold)].groupby("d"):
        perm = dict(zip(wts.index, rng.permutation(wts.to_numpy())))
        gg = w2[w2.d == d].copy()
        gg["c"] = composite(g, gg, perm)
        if gg.c.nunique() > 1 and len(gg) >= 50:
            shuf.append(gg.c.rank().corr(gg.r.rank()))
    out.append(f"   zero control (weights shuffled per day): IC {np.mean(shuf):+.4f} t {tstat(shuf):+.2f}")
    out.append("   discovery weights (pct excess): " + ", ".join(f"{k} {v:+.3f}" for k, v in wts.sort_values().items()))

    # A3 transitions
    wts3 = learn(ent, w, disc)
    w3 = w.copy()
    w3["c"] = composite(ent, w3, wts3)
    h3 = w3[w3.d.isin(hold) & w3.d.isin(set(prv.d))]
    ic3 = daily_ic(h3, "c", "r")
    ok3, line = verdict(ic3, "A3 transition composite IC (holdout)")
    out.append(line)
    out += book_lines(h3, "c", np.sign(daily_ic(w3[w3.d.isin(disc) & w3.d.isin(set(prv.d))], "c", "r").mean()), ok3)

    # A4 breadth -> universe rest-of-day
    um = w.groupby("d").agg(mu=("r", "mean"), n=("r", "size"))
    sign = dict(BREADTH)
    b = dec[dec.filter_key.isin(sign)].merge(w[["symbol", "d"]], on=["symbol", "d"])
    b = b.assign(s=b.filter_key.map(sign)).groupby("d").s.sum()
    um["B"] = (b / um.n).reindex(um.index).fillna(0)
    um = um.sort_index()
    n = len(um)
    r = um.B.rank().corr(um.mu.rank())
    t4 = r * np.sqrt(n - 2) / np.sqrt(1 - r * r)
    h = n // 2
    ra, rb = (um.iloc[:h].B.rank().corr(um.iloc[:h].mu.rank()), um.iloc[h:].B.rank().corr(um.iloc[h:].mu.rank()))
    ok4 = abs(t4) >= T_BAR and np.sign(ra) == np.sign(rb)
    out.append(f"A4 breadth vs universe return: days {n} | rho {r:+.3f} t {t4:+.2f} | halves {ra:+.3f} / {rb:+.3f} | "
               f"BAR {'PASS' if ok4 else 'FAIL'}")
    med = um[um.index.isin(disc)].B.median()
    hd = um[um.index.isin(hold)]
    pos = np.where(hd.B > med, 1, -1)
    pnl = pos * hd.mu - RT
    out.append(f"   timed basket (holdout {len(hd)} days): gross {(pos * hd.mu).mean():+.3f}% net30 {pnl.mean():+.3f}% "
               f"(t {tstat(pnl):+.2f}) net18 {(pos * hd.mu - RT_SEC).mean():+.3f}% | WINNING "
               f"{'PASS' if ok4 and pnl.mean() > 0 and tstat(pnl) >= 2 else 'FAIL'}")
    return "\n".join(out)


def book_lines(h, sig, side, ordering_ok):
    if not side:
        return ["   no book (IC zero)"]
    bk = tails_book(h, sig, side)
    lo, ls = bk.long - RT, bk.long - bk.short - 2 * RT
    win = ordering_ok and ((lo.mean() > 0 and tstat(lo) >= 2) or (ls.mean() > 0 and tstat(ls) >= 2))
    return [f"   tails book (2%, side {'top' if side > 0 else 'bottom'} long): long gross {bk.long.mean():+.3f}% "
            f"excess {(bk.long - bk.mu).mean():+.3f}% (t {tstat(bk.long - bk.mu):+.2f}) | long net30 {lo.mean():+.3f}% "
            f"(t {tstat(lo):+.2f}) net18 {(bk.long - RT_SEC).mean():+.3f}% | long-short gross "
            f"{(bk.long - bk.short).mean():+.3f}% net60 {ls.mean():+.3f}% (t {tstat(ls):+.2f}) | WINNING {'PASS' if win else 'FAIL'}"]


def main():
    mode = sys.argv[1]
    if mode == "smoke":
        runs = q("SELECT id, timestamp::text AS timestamp, total_filters, status FROM live_screener_runs")
        dec, prev = pick_runs(runs)
        day = sorted(dec.d)[-1]
        x = extract(only_day=day)
        print(f"smoke {day}: dec runs {len(x['dec'])} prev {len(x['prev'])} decision sessions total {len(dec)}; "
              f"appearances {len(x['app'])}; bars {len(x['bars'])}; bar times {sorted(x['bars'].t.unique())}")
        return
    if mode == "extract":
        x = extract()
        with open(CACHE, "wb") as fh:
            pickle.dump(x, fh)
        print({k: len(v) for k, v in x.items()})
        return
    with open(CACHE, "rb") as fh:
        x = pickle.load(fh)
    print(analyse(x))
    print(analyse(x, "secondary ADT>=5cr (not judged)", judged=False))


if __name__ == "__main__":
    main()
