"""NiftyTrader's 09:30 live screen: does it name the day's strong finishers early, and can that be bought? Read-only.
Rules: docs/audits/2026-12-30-live-screener-early-edge-preregistration.md

    python study.py extract <cache.pkl>              one read of production, kept outside the repo
    python study.py <cache.pkl> --count              coverage and agreement of the end-of-day lists; no result
    python study.py <cache.pkl> [--plant 0.6]        outcomes shuffled among the day's stocks (the default)
    python study.py <cache.pkl> --real <commit>      the result; refuses unless <commit> holds this exact file
"""
import bisect, importlib.util, os, pickle, subprocess, sys
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "src", "server"))
from indian_market_costs import round_trip_cost_bps  # noqa: E402
spec = importlib.util.spec_from_file_location("early", os.path.join(HERE, "..", "niftytrader-early-movement-20261217", "study.py"))
early = importlib.util.module_from_spec(spec); spec.loader.exec_module(early); q, tstat = early.q, early.tstat

START, END, TOP, FIRST, STEP, SEEDS, DRAWS = "2026-06-30", "2026-12-29", 10, 25, 5, 3, 500


def extract(path):
    runs = q("SELECT id, timestamp::text AS ts FROM live_screener_runs WHERE total_filters = 45 AND status IN ('SUCCESS', 'PARTIAL')")
    ist = pd.to_datetime(runs.ts, utc=True, format="mixed").dt.tz_convert("Asia/Kolkata")
    runs["d"], runs["hm"] = ist.dt.date, ist.dt.strftime("%H:%M")
    runs = runs[runs.hm.between("09:30", "09:34") & (runs.d <= pd.Timestamp(END).date())].sort_values("ts").groupby("d").head(1)
    app = q("SELECT run_id, symbol, filter_key FROM live_screener_appearances WHERE run_id = ANY(%s)", ([int(i) for i in runs.id],))
    app["d"] = app.run_id.map(dict(zip(runs.id, runs.d)))
    at = [f"{d} {t}+05:30" for d in runs.d for t in ("09:15", "09:45", "15:00")]
    bars = q("SELECT symbol, datetime, open, high, low, close, volume FROM intraday_ohlcv WHERE interval = '15m' AND datetime = ANY(%s::timestamptz[])", (at,))
    daily = q("SELECT symbol, date AS d, open, high, low, close, volume FROM stock_ohlcv WHERE date >= '2025-06-01' AND date <= %s AND close > 0", (END,))
    pre = q("""SELECT symbol, snapshot_date AS d, iep_gap_pct, preopen_imbalance FROM preopen_stock_snapshot
               WHERE fetched_at::timestamp::date = snapshot_date AND fetched_at::timestamp::time BETWEEN '09:05' AND '09:14:59'""")
    ca = q("""SELECT symbol, ex_date AS d FROM corporate_actions WHERE ex_date >= %s AND lower(action_type) SIMILAR TO '%%(split|bonus|right)%%'
              UNION SELECT symbol, record_date FROM stock_corporate_action_history WHERE record_date >= %s AND action_type IN ('split','bonus','rights')""", (START, START))
    stocks = q("""SELECT symbol, sector, (is_asm::text IN ('1','true','t') OR coalesce(gsm_stage::text,'') NOT IN ('','0')) AS surv FROM nse_stocks""")
    # the vendor's own end-of-day lists; nteod rows are stored under the day they were fetched, t0_date is the session they describe
    eod = q("""SELECT source, symbol, CASE WHEN source LIKE 'nteod%%' THEN (payload_json::jsonb->>'t0_date')::timestamp::date ELSE trade_date::date END AS d
               FROM mover_snapshots WHERE source IN ('nteod_gain5', 'nteod_universe') OR (source IN ('ntlive_eod_gain5', 'ntlive_eod_market') AND substr(captured_at::text, 12, 5) >= '15:30')""")
    pickle.dump(dict(runs=runs, app=app, bars=bars, daily=daily, pre=pre, ca=ca, stocks=stocks, eod=eod), open(path, "wb"))
    print({k: len(v) for k, v in dict(runs=runs, app=app, bars=bars, daily=daily, pre=pre, ca=ca, eod=eod).items()})


def daily_inputs(daily):
    daily = daily.assign(d=pd.to_datetime(daily.d)).sort_values(["symbol", "d"]).drop_duplicates(["symbol", "d"])
    g = daily.groupby("symbol", sort=False)
    c, out = daily.close, daily[["symbol", "d", "close"]].rename(columns={"close": "dclose"})
    f = {"pclose": c, "adt": (c * daily.volume).groupby(daily.symbol, sort=False).transform(lambda s: s.rolling(20, min_periods=15).mean())}
    for k in (1, 5, 20, 60):
        f[f"return {k}d"] = c / g.close.shift(k) - 1
    for k in (20, 60, 250):
        f[f"to {k}d high"] = c / g.high.transform(lambda s: s.rolling(k, min_periods=int(k * .7)).max()) - 1
        f[f"to {k}d low"] = c / g.low.transform(lambda s: s.rolling(k, min_periods=int(k * .7)).min()) - 1
    ch = g.close.diff()
    up, down = (s.groupby(daily.symbol, sort=False).transform(lambda x: x.rolling(14).mean()) for s in (ch.clip(lower=0), -ch.clip(upper=0)))
    f["rsi"] = 100 * up / (up + down)
    f["volatility"] = f["return 1d"].groupby(daily.symbol, sort=False).transform(lambda s: s.rolling(20, min_periods=15).std())
    f["day position"] = (c - daily.low) / (daily.high - daily.low).where(daily.high > daily.low)
    f["volume ratio"] = daily.volume / g.volume.transform(lambda s: s.rolling(20, min_periods=15).mean())
    f = pd.DataFrame(f, index=daily.index).groupby(daily.symbol, sort=False).shift(1)      # known the evening before
    return pd.concat([out, f], axis=1)


def build(x):
    b = x["bars"].copy()
    t = pd.to_datetime(b.datetime, utc=True).dt.tz_convert("Asia/Kolkata")
    b["d"], b["t"] = pd.to_datetime(t.dt.date), t.dt.strftime("%H:%M")
    size = b[b.t == "09:15"].groupby("d").symbol.nunique()
    held = set(pd.to_datetime(x["app"].d))        # captures older than 120 days are deleted nightly, their run records are not
    days = sorted(d for d, k in size.items() if k >= 2000 and d.weekday() < 5 and d in held)
    w = b[b.d.isin(days)].pivot_table(index=["symbol", "d"], columns="t", values=["open", "high", "low", "close", "volume"])
    w.columns = [f"{a} {c}" for a, c in w.columns]
    w = w.reset_index().merge(daily_inputs(x["daily"]), on=["symbol", "d"], how="left").merge(x["stocks"], on="symbol", how="left")
    lost, n0 = {}, len(w)

    def keep(name, m):
        nonlocal w
        lost[name] = int((~m).sum()); w = w[m]
    keep("no bars or daily history", w[["open 09:15", "close 09:15", "open 09:45", "close 15:00", "dclose", "pclose", "adt"]].gt(0).all(axis=1))
    keep("under Rs 5 crore a day", w.adt >= 5e7)
    keep("on a surveillance list today", ~w.surv.fillna(False).astype(bool))
    keep("15:15 price over 3% from the day's close", (w["close 15:00"] / w.dclose - 1).abs() <= .03)
    keep("no trading range in the entry bar", w["high 09:45"] > w["low 09:45"])
    bad = set()
    for s, d in x["ca"].itertuples(index=False):
        i = bisect.bisect_left(days, pd.Timestamp(d))
        bad |= {(s, days[j]) for j in (i - 1, i, i + 1) if 0 <= j < len(days)}
    keep("split, bonus or rights within a session", ~pd.Series(list(zip(w.symbol, w.d)), index=w.index).isin(bad))
    w["move"] = w["close 09:15"] / w.pclose - 1
    w["gap"] = w["open 09:15"] / w.pclose - 1
    w["first bar"] = w["close 09:15"] / w["open 09:15"] - 1
    w["first range"] = (w["high 09:15"] - w["low 09:15"]) / w["open 09:15"]
    w["first position"] = (w["close 09:15"] - w["low 09:15"]) / (w["high 09:15"] - w["low 09:15"]).where(w["high 09:15"] > w["low 09:15"])
    w["first volume"] = np.log1p(w["volume 09:15"].clip(lower=0) * w["close 09:15"] / w.adt)
    w["size"] = np.log(w.adt)
    w["market move"] = w.groupby("d").move.transform("mean")
    w["against market"] = w.move - w["market move"]
    w["against sector"] = w.move - w.groupby(["d", "sector"]).move.transform("mean")
    w["share up"] = (w.move > 0).groupby(w.d).transform("mean")
    w = w.merge(x["pre"].assign(d=pd.to_datetime(x["pre"].d)).drop_duplicates(["symbol", "d"]), on=["symbol", "d"], how="left")
    base = [c for c in w if c in BASE]
    a = x["app"].assign(d=pd.to_datetime(x["app"].d), v=1.0)
    f = a.pivot_table(index=["symbol", "d"], columns="filter_key", values="v", aggfunc="max").reset_index()
    flags = [c for c in f if c not in ("symbol", "d")]
    w = w.merge(f, on=["symbol", "d"], how="left"); w[flags] = w[flags].fillna(0.0)
    w["r"] = ((w["close 15:00"] / w["open 09:45"] - 1) * 100).clip(-20, 20)
    w["strong"], w["weak"] = (w.dclose / w.pclose >= 1.05).astype(int), (w.dclose / w.pclose <= .95).astype(int)
    w["cost"] = 100 * w.adt.map(lambda v: round_trip_cost_bps(trade_type="intraday", adt=v))
    return w.sort_values(["d", "symbol"]).reset_index(drop=True), base, flags, lost, n0


BASE = {"move", "gap", "first bar", "first range", "first position", "first volume", "size", "market move", "against market", "against sector", "share up",
        "iep_gap_pct", "preopen_imbalance", "rsi", "volatility", "day position", "volume ratio", *(f"return {k}d" for k in (1, 5, 20, 60)),
        *(f"to {k}d {s}" for k in (20, 60, 250) for s in ("high", "low"))}


def walk(w, cols, kind):
    """Score each session with a model fitted on earlier sessions only."""
    days, X, out = np.sort(w.d.unique()), w[cols].values, np.full(len(w), np.nan)
    y = w.strong.values if kind == "list" else (w.r - w.groupby("d").r.transform("mean")).clip(-8, 8).values
    par = dict(max_iter=120, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=200, l2_regularization=10, max_features=.5)
    for i in range(FIRST, len(days), STEP):
        tr, te = (w.d < days[i]).values, w.d.isin(days[i:i + STEP]).values
        ms = [(HistGradientBoostingClassifier if kind == "list" else HistGradientBoostingRegressor)(random_state=s, **par).fit(X[tr], y[tr]) for s in range(SEEDS)]
        out[te] = np.mean([m.predict_proba(X[te])[:, 1] if kind == "list" else m.predict(X[te]) for m in ms], axis=0)
    return out


def line(name, s, unit="%"):
    h = len(s) // 2
    print(f"  {name:66s} {s.mean():+.3f}{unit} (t {tstat(s):+.2f}) | first half {s.iloc[:h].mean():+.3f} | second half {s.iloc[h:].mean():+.3f}")


def halves(s): h = len(s) // 2; return s.iloc[:h].mean() > 0 and s.iloc[h:].mean() > 0
def p_of(s): return 2 * stats.t.sf(abs(tstat(s)), len(s) - 1)
def picks(z, col, n=TOP): return z[z.groupby("d")[col].rank(ascending=False, method="first") <= n]


def main(path, args):
    w, base, flags, lost, n0 = build(pickle.load(open(path, "rb")))
    days = np.sort(w.d.unique())
    print(f"sessions {len(days)} ({str(days[0])[:10]} to {str(days[-1])[:10]}), judged after the first {FIRST}: {len(days) - FIRST}; stocks a day (middle) {w.groupby('d').size().median():.0f}; "
          f"stock-days {len(w)} of {n0}; dropped {lost}")
    print(f"inputs: {len(base)} without the live screen, {len(flags)} filters; pre-open prices on {w[w.iep_gap_pct.notna()].d.nunique()} sessions; middle cost {w.cost.median():.3f}%")
    if "--count" in args:
        e = pickle.load(open(path, "rb"))["eod"]; e["d"] = pd.to_datetime(e.d)
        for lst, uni in (("nteod_gain5", "nteod_universe"), ("ntlive_eod_gain5", "ntlive_eod_market")):
            u = e[e.source == uni][["symbol", "d"]].drop_duplicates().merge(w[["symbol", "d", "strong"]], on=["symbol", "d"])
            u = u.merge(e[e.source == lst][["symbol", "d"]].drop_duplicates().assign(listed=1), on=["symbol", "d"], how="left").fillna({"listed": 0})
            print(f"  {lst}: {u.d.nunique()} sessions, listed {int(u.listed.sum())}, ours {int(u.strong.sum())}, both {int((u.listed * u.strong).sum())}")
        print("  end-of-day strong (up 5% or more):", f"{w.strong.mean():.2%} of stock-days; weak: {w.weak.mean():.2%}")
        print("  sessions in which a filter names nobody:", {f: int((w.groupby("d")[f].sum() == 0).sum()) for f in flags if (w.groupby("d")[f].sum() == 0).any()})
        return
    rng = np.random.default_rng(20261230)
    if "--real" in args:
        sha, rel = args[args.index("--real") + 1], "research/out/live-screener-early-20261230/study.py"
        kept = subprocess.run(["git", "show", f"{sha}:{rel}"], capture_output=True, check=True, cwd=HERE).stdout.replace(b"\r\n", b"\n")
        assert kept == open(__file__, "rb").read().replace(b"\r\n", b"\n"), "this file differs from the committed one"
        print(f"*** REAL, script as committed in {sha} ***")
    else:
        plant = float(args[args.index("--plant") + 1]) if "--plant" in args else 0.0
        order = w.assign(u=rng.random(len(w))).sort_values(["d", "u"]).index
        w[["r", "strong", "weak"]] = w.loc[order, ["r", "strong", "weak"]].values
        good = (w.higherHighHigherLow == 1) & (w.move > w["market move"])
        w.loc[good, "r"] += plant; w.loc[good & (rng.random(len(w)) < plant / 5), "strong"] = 1
        w["strong"] = w.strong.astype(int)
        print(f"*** PLACEBO: outcomes shuffled among the day's stocks, {plant:+.2f}% planted on {good.mean():.0%} of them; no real result below ***")
    for kind in ("list", "money"):
        w[f"{kind} all"], w[f"{kind} base"] = walk(w, base + flags, kind), walk(w, base, kind)
    z = w[w["money all"].notna()].copy(); z["net"], z["excess"] = z.r - z.cost, z.r - z.groupby("d").r.transform("mean")
    res = {}

    print(f"\nL1 forecast: the {TOP} stocks a day most likely to finish on the strong list, against up to 5 stocks of the same day within 0.5 points of the same move at 09:30")
    for col in ("list all", "list base"):
        P, rows = picks(z, col), []
        for d, g in z.groupby("d"):
            top = P[P.d == d]; rest = g[~g.index.isin(top.index)]
            for r in top.itertuples():
                c = rest.iloc[(rest.move - r.move).abs().argsort()[:5]]; c = c[(c.move - r.move).abs() <= .005]
                if len(c): rows.append((d, r.strong - c.strong.mean(), r.weak - c.weak.mean(), r.r - c.r.mean()))
        m = pd.DataFrame(rows, columns="d strong weak r".split()).groupby("d").mean() * [100, 100, 1]
        print(f" {'with' if col.endswith('all') else 'without'} the live screen: {P.strong.mean():.1%} of picks finish strong, {P.weak.mean():.1%} weak (all stocks {z.strong.mean():.1%}, {z.weak.mean():.1%}); "
              f"{len(rows)} of {len(P)} picks have a match; up {100 * P.move.mean():+.2f}% at 09:30, {P.r.mean():+.2f}% more from 09:45 to 15:15")
        line("finish strong, picks minus matches", m.strong, " points"); line("finish weak, picks minus matches", m.weak, " points"); line("09:45 to 15:15, picks minus matches, before costs", m.r)
        line("own return of the picks, after costs", P.groupby("d").net.mean())
        if col == "list all": res["L1"] = (m.strong, bool(m.strong.mean() > 0 and halves(m.strong) and (m.strong - m.weak).mean() > 0))

    print(f"\nL2 money: buy the {TOP} best of the return model at the 09:45 open, sell at 15:15")
    for col in ("money all", "money base"):
        P = picks(z, col); g = P.groupby("d"); s = (P.excess - P.cost).groupby(P.d).mean(); own = g.net.mean()
        print(f" {'with' if col.endswith('all') else 'without'} the live screen:")
        line("against the average stock, after costs", s); line("own return, after costs", own); line("own return, after 0.30%", g.r.mean() - .30); line("own return, before costs", g.r.mean())
        print(f"  days that end positive after costs {(own > 0).mean():.0%}; rank correlation with the return {z.groupby('d')[[col, 'r']].apply(lambda q_: q_[col].rank().corr(q_.r.rank())).mean():+.4f}")
        if col == "money all":
            k = z.groupby("d").indices; v = (z.excess - z.cost).values
            dr = np.array([np.mean([v[rng.choice(i, TOP, replace=False)].mean() for i in k.values()]) for _ in range(DRAWS)])
            print(f"  {DRAWS} random lists of {TOP}, same minute, same costs: {dr.mean():+.3f}% on average, 95% between {np.percentile(dr, 2.5):+.3f}% and {np.percentile(dr, 97.5):+.3f}%; {(dr >= s.mean()).mean():.1%} do at least as well")
            res["L2"] = (s, bool(own.mean() > 0 and halves(s) and halves(own) and (dr >= s.mean()).mean() <= .025))
            keep = s
        else: line("what the live screen adds, a session", keep - s)

    print("\nVERDICT (Holm over two, two-sided 5%)"); alive = True
    for i, (h, (s, ok)) in enumerate(sorted(res.items(), key=lambda kv: p_of(kv[1][0]))):
        bar = .05 / (2 - i); alive = alive and p_of(s) <= bar and s.mean() > 0
        print(f"  {h} {'PASS' if alive and ok else 'FAIL'}: p {p_of(s):.4f} against {bar:.3f}, other conditions {ok}, {len(s)} sessions, smallest effect it could prove {stats.t.ppf(1 - .0125, len(s) - 1) * s.std() / len(s) ** .5:.3f}")


if __name__ == "__main__":
    extract(sys.argv[2]) if sys.argv[1] == "extract" else main(sys.argv[1], sys.argv[2:])
