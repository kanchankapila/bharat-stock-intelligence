"""Pre-registered: docs/audits/2026-11-26-intraday-open-signals-preregistration.md. Read-only."""
import os
import sys

import numpy as np
import pandas as pd
import psycopg2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "server"))
from db_compat import database_url  # noqa: E402

START = "2026-06-30"
RT = 0.30  # % round trip per leg
RT_STRESS = 0.40
T_BAR = 2.81


def q(sql, params=None):
    dsn = database_url().replace("postgresql+psycopg2://", "postgresql://", 1)
    with psycopg2.connect(dsn, options="-c default_transaction_read_only=on -c statement_timeout=600000",
                          application_name="claude-intraday-open-study") as c:
        return pd.read_sql(sql, c, params=params)


def load():
    bars = q("""
        SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata')::date AS d,
               to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI') AS t,
               open, high, low, close, volume
        FROM intraday_ohlcv
        WHERE interval = '15m' AND datetime >= %s::date - interval '1 day'
          AND extract(second FROM datetime) = 0 AND extract(minute FROM datetime)::int %% 15 = 0
          AND to_char(datetime AT TIME ZONE 'Asia/Kolkata', 'HH24:MI')
              IN ('09:15','09:30','09:45','10:00','10:15','15:00')""", (START,))
    bars["d"] = pd.to_datetime(bars.d).dt.date
    bars = bars[bars.d >= pd.Timestamp(START).date()]
    n915 = bars[bars.t == "09:15"].groupby("d").symbol.nunique()
    sessions = sorted(d for d, n in n915.items() if n >= 2000 and pd.Timestamp(d).weekday() < 5)
    bars = bars[bars.d.isin(sessions)]
    daily = q("SELECT symbol, date AS d, close, volume FROM stock_ohlcv WHERE date >= %s::date - 45", (START,))
    pre = q("""SELECT symbol, snapshot_date AS d, iep_gap_pct, preopen_imbalance, fetched_at
               FROM preopen_stock_snapshot WHERE snapshot_date >= %s""", (START,))
    t = pd.to_datetime(pre.fetched_at, errors="coerce")
    ok = (t.dt.date == pd.to_datetime(pre.d).dt.date) & (t.dt.strftime("%H:%M:%S").between("09:05:00", "09:14:59"))
    pre = pre[ok].drop(columns="fetched_at")
    ca = q("""SELECT symbol, ex_date AS d FROM corporate_actions
              WHERE ex_date >= %s AND lower(action_type) SIMILAR TO '%%(split|bonus|right)%%'
              UNION SELECT symbol, record_date FROM stock_corporate_action_history
              WHERE record_date >= %s AND action_type IN ('split','bonus','rights')""", (START, START))
    stocks = q("""SELECT symbol, fno_eligible::text IN ('1','true','t') AS fno,
                  (is_asm::text IN ('1','true','t') OR coalesce(gsm_stage::text,'') NOT IN ('','0')) AS surv
                  FROM nse_stocks""")
    ehp = q("""SELECT symbol, date FROM early_hours_predictions
               WHERE extract(hour FROM computed_at::timestamptz AT TIME ZONE 'UTC') = 3
                 AND ((computed_at::timestamptz AT TIME ZONE 'UTC')::date)::text = date::text""")
    scr = q("""SELECT a.symbol, a.filter_key, r.timestamp FROM live_screener_appearances a
               JOIN live_screener_runs r ON r.id = a.run_id
               WHERE a.filter_key IN ('orb5minLow','orb5minHigh') AND r.status IN ('SUCCESS','PARTIAL')""")
    return bars, sessions, daily, pre, ca, stocks, ehp, scr


def build(bars, sessions, daily, pre, ca, stocks):
    w = bars.pivot_table(index=["symbol", "d"], columns="t", values=["open", "high", "low", "close", "volume"])
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.reset_index()
    daily = daily.copy()
    daily["d"] = pd.to_datetime(daily.d).dt.date
    daily = daily.sort_values(["symbol", "d"])
    daily["to"] = daily.close * daily.volume / 1e7
    daily["adt"] = daily.groupby("symbol")["to"].transform(lambda s: s.shift(1).rolling(20, min_periods=15).mean())
    w = w.merge(daily[["symbol", "d", "close", "adt"]].rename(columns={"close": "dclose"}), on=["symbol", "d"], how="left")
    w = w[(w["close_15:00"] / w.dclose - 1).abs() <= 0.03]
    import bisect
    bad = set()
    for s, d in ca.itertuples(index=False):
        i = bisect.bisect_left(sessions, pd.Timestamp(d).date())  # first session on/after the action date
        for j in (i - 1, i, i + 1):
            if 0 <= j < len(sessions):
                bad.add((s, sessions[j]))
    w = w[~pd.Series(list(zip(w.symbol, w.d)), index=w.index).isin(bad)]
    w = w.merge(stocks, on="symbol", how="left")
    w = w[~w.surv.fillna(False).astype(bool)]
    pre = pre.copy()
    pre["d"] = pd.to_datetime(pre.d).dt.date
    w = w.merge(pre, on=["symbol", "d"], how="left")

    def ret(entry):
        r = (w["close_15:00"] / w[f"open_{entry}"] - 1) * 100
        locked = w[f"high_{entry}"] == w[f"low_{entry}"]
        return r.where(~locked).clip(-20, 20)

    w["r930"] = ret("09:30")
    w["r945"] = ret("09:45")
    w["r1015"] = ret("10:15")
    w["H2"] = w.preopen_imbalance
    w["H3"] = w.iep_gap_pct
    w["H4"] = w["close_09:15"] / w["open_09:15"] - 1
    tp = {t: (w[f"high_{t}"] + w[f"low_{t}"] + w[f"close_{t}"]) / 3 for t in ["09:15", "09:30", "09:45", "10:00"]}
    vol = {t: w[f"volume_{t}"].clip(lower=0) for t in tp}
    vsum = sum(vol.values())
    vwap = sum(tp[t] * vol[t] for t in tp) / vsum.replace(0, np.nan)
    w["H5"] = w["close_10:00"] / vwap - 1
    w["fno"] = w.fno.fillna(False).astype(bool)
    return w


def ic_study(w, sig, rcol, label):
    rows = []
    for d, g in w[[sig, rcol, "d"]].dropna().groupby("d"):
        if len(g) < 50:
            continue
        n = len(g)
        ic = g[sig].rank().corr(g[rcol].rank())
        o = g.sort_values(sig, kind="mergesort")
        k = max(n // 10, 1)
        bot, top, mu = o[rcol].iloc[:k].mean(), o[rcol].iloc[-k:].mean(), g[rcol].mean()
        rows.append((d, ic, top, bot, mu, n))
    r = pd.DataFrame(rows, columns=["d", "ic", "top", "bot", "mu", "n"])
    if r.empty:
        return f"{label}: no days"
    t = lambda s: s.mean() / (s.std(ddof=1) / np.sqrt(len(s))) if len(s) > 2 else float("nan")
    h = len(r) // 2
    side = "top" if r.ic.mean() > 0 else "bot"
    opp = "bot" if side == "top" else "top"
    long_net = r[side] - RT
    ls = r[side] - r[opp] - 2 * RT
    ls_s = r[side] - r[opp] - 2 * RT_STRESS
    out = [f"{label}: days {len(r)}, median names {int(r.n.median())}",
           f"  IC {r.ic.mean():+.4f} t {t(r.ic):+.2f} | halves {r.ic.iloc[:h].mean():+.4f} / {r.ic.iloc[h:].mean():+.4f}"
           f" | positive days {(r.ic > 0).mean():.0%}",
           f"  book side={side}: gross {r[side].mean():+.3f}% excess vs mean {(r[side] - r.mu).mean():+.3f}% "
           f"(t {t(r[side] - r.mu):+.2f}) | long-only net {long_net.mean():+.3f}% (t {t(long_net):+.2f})",
           f"  long-short gross {(r[side] - r[opp]).mean():+.3f}% net60 {ls.mean():+.3f}% (t {t(ls):+.2f}) "
           f"net80 {ls_s.mean():+.3f}% | universe mean {r.mu.mean():+.3f}%"]
    verdict = abs(t(r.ic)) >= T_BAR and np.sign(r.ic.iloc[:h].mean()) == np.sign(r.ic.iloc[h:].mean())
    win = verdict and ((long_net.mean() > 0 and t(long_net) >= 2) or (ls.mean() > 0 and t(ls) >= 2))
    out.append(f"  ORDERING {'PASS' if verdict else 'FAIL'} | WINNING {'PASS' if win else 'FAIL'}")
    return "\n".join(out)


def h1(w, ehp, uni):
    ehp = ehp.copy()
    ehp["d"] = pd.to_datetime(ehp.date).dt.date
    em = set(zip(ehp.symbol, ehp.d))
    u = uni.dropna(subset=["r930"]).copy()
    u["em"] = [(s, d) in em for s, d in zip(u.symbol, u.d)]
    rows = []
    for d, g in u.groupby("d"):
        if g.em.sum() >= 3 and len(g) >= 50:
            rows.append((d, g[g.em].r930.mean(), g.r930.mean(), g.em.sum()))
    r = pd.DataFrame(rows, columns=["d", "em", "mu", "k"])
    if len(r) < 3:
        return "H1: too few days"
    ex = r.em - r.mu
    net = r.em - RT
    t = lambda s: s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    h = len(r) // 2
    v = abs(t(ex)) >= T_BAR and np.sign(ex.iloc[:h].mean()) == np.sign(ex.iloc[h:].mean())
    return (f"H1 early_hours emitted: days {len(r)}, median emitted {int(r.k.median())}\n"
            f"  excess vs universe {ex.mean():+.3f}% t {t(ex):+.2f} | halves {ex.iloc[:h].mean():+.3f} / "
            f"{ex.iloc[h:].mean():+.3f} | long net30 {net.mean():+.3f}% t {t(net):+.2f}\n"
            f"  ORDERING {'PASS' if v else 'FAIL'} | WINNING {'PASS' if v and net.mean() > 0 and t(net) >= 2 else 'FAIL'}")


def h6(scr, bars, uni):
    s = scr.copy()
    ts = pd.to_datetime(s.timestamp, utc=True, format="mixed").dt.tz_convert("Asia/Kolkata")
    s["d"] = ts.dt.date
    s["hm"] = ts.dt.strftime("%H:%M")
    s = s[(s.hm >= "09:15") & (s.hm <= "09:59")]
    # entry bar = first 15m bar starting at/after the run: ceil to the quarter hour
    s["eb"] = ts[s.index].dt.ceil("15min").dt.strftime("%H:%M")
    s = s.sort_values("hm").drop_duplicates(["symbol", "d", "filter_key"])
    ok = uni[["symbol", "d", "close_15:00", "r930"]]
    op = bars[bars.t.isin(["09:15", "09:30", "09:45", "10:00"])][["symbol", "d", "t", "open", "high", "low"]]
    s = s.merge(op, left_on=["symbol", "d", "eb"], right_on=["symbol", "d", "t"]).merge(ok, on=["symbol", "d"])
    s = s[s.high != s.low]
    s["r"] = ((s["close_15:00"] / s.open - 1) * 100).clip(-20, 20)
    mu = uni.groupby("d").r930.mean()
    lo = s[s.filter_key == "orb5minLow"].groupby("d").r.agg(["mean", "size"])
    hi = s[s.filter_key == "orb5minHigh"].groupby("d").r.mean()
    lo = lo[lo["size"] >= 3]
    r = pd.DataFrame({"lo": lo["mean"], "mu": mu.reindex(lo.index), "hi": hi.reindex(lo.index)}).dropna(subset=["mu"])
    if len(r) < 3:
        return "H6: too few days"
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    ex, net = r.lo - r.mu, r.lo - RT
    ls = (r.lo - r.hi - 2 * RT).dropna()
    h = len(r) // 2
    v = abs(t(ex)) >= 2.87 and np.sign(ex.iloc[:h].mean()) == np.sign(ex.iloc[h:].mean())
    win = v and ((net.mean() > 0 and t(net) >= 2) or (len(ls) > 2 and ls.mean() > 0 and t(ls) >= 2))
    return (f"H6 orb5minLow: days {len(r)}, median members {int(lo['size'].median())}\n"
            f"  excess vs universe {ex.mean():+.3f}% t {t(ex):+.2f} | halves {ex.iloc[:h].mean():+.3f} / "
            f"{ex.iloc[h:].mean():+.3f} | long net30 {net.mean():+.3f}% t {t(net):+.2f}\n"
            f"  low-minus-high days {len(ls)} gross {(ls + 2 * RT).mean():+.3f}% net60 {ls.mean():+.3f}% t {t(ls):+.2f}\n"
            f"  ORDERING {'PASS' if v else 'FAIL'} | WINNING {'PASS' if win else 'FAIL'}")


def h5_population_note(uni):
    # post-result data-quality note, not part of the frozen outcome
    out = []
    for name, part in [("before 2026-08-01", uni[uni.d < pd.Timestamp("2026-08-01").date()]),
                       ("from 2026-08-01", uni[uni.d >= pd.Timestamp("2026-08-01").date()])]:
        ics = [g.H5.rank().corr(g.r1015.rank()) for _, g in part[["H5", "r1015", "d"]].dropna().groupby("d") if len(g) >= 50]
        eq = (part["open_10:15"] == part["close_10:00"]).mean()
        out.append(f"  {name}: days {len(ics)}, H5 IC {np.mean(ics):+.4f}, open_10:15 == close_10:00 on {eq:.0%}")
    return "H5 population note (post-result, not graded)\n" + "\n".join(out)


def main():
    bars, sessions, daily, pre, ca, stocks, ehp, scr = load()
    w = build(bars, sessions, daily, pre, ca, stocks)
    print(f"sessions {len(sessions)} ({sessions[0]}..{sessions[-1]}); symbol-days {len(w)}; "
          f"preopen rows kept {len(pre)}; early_hours rows {len(ehp)}")
    prim = w[w.fno & (w.adt >= 10)]
    sec = w[w.adt >= 5]
    for name, uni in [("PRIMARY F&O ADT>=10cr", prim), ("SECONDARY ADT>=5cr", sec)]:
        print(f"\n===== {name} =====")
        print(h1(w, ehp, uni))
        for h, rc in [("H2", "r930"), ("H3", "r930"), ("H4", "r930"), ("H5", "r1015")]:
            print(ic_study(uni, h, rc, h))
        print(ic_study(uni, "H4", "r945", "H4 robustness entry 09:45"))
        print(h6(scr, bars, uni))
        print(h5_population_note(uni))


if __name__ == "__main__":
    main()
