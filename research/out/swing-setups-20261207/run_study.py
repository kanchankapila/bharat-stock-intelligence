"""AF-20261207-08: the 23 market-lab swing setups, graded exactly as PREREGISTRATION.md (same folder) freezes.

Read-only against Postgres. Usage (from the repo root):
    POSTGRES_URL=... backend-python/venv/bin/python research/out/swing-setups-20261207/run_study.py --index-symbol NIFTY50
"""
import argparse
import json
import math
import os
import pathlib
import random
import sys

import numpy as np
import pandas as pd
import psycopg2
from scipy.stats import norm

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "server"))

import indian_market_costs as imc  # noqa: E402
import price_setups as ps  # noqa: E402
import signal_eval as se  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
HORIZONS = (5, 10, 20)
PRIMARY = 10
MIN_BARS, MIN_ADT, BAD_MOVE = 400, 5e7, 0.35


def load(conn, index_symbol):
    q = """SELECT o.symbol, o.date::date AS date, o.open, o.high, o.low, o.close, o.volume
           FROM stock_ohlcv o JOIN nse_stocks n ON n.symbol = o.symbol AND n.status = 'ACTIVE'
           WHERE o.open > 0 AND o.close > 0 ORDER BY o.symbol, o.date"""
    df = pd.read_sql(q, conn, parse_dates=["date"])
    ix = pd.read_sql("SELECT date::date AS date, close FROM stock_ohlcv WHERE symbol = %s ORDER BY date",
                     conn, params=(index_symbol,), parse_dates=["date"])
    if ix.empty:
        raise SystemExit(f"no index rows for {index_symbol!r}")
    return df, ix.set_index("date")["close"]


def per_symbol(sym, g, nifty):
    g = g.set_index("date").sort_index()
    g = g[~g.index.duplicated(keep="last")]
    o, c, v = g["open"].to_numpy(float), g["close"].to_numpy(float), g["volume"].to_numpy(float)
    n = len(g)
    adt = pd.Series(c * v).rolling(60).mean().to_numpy()
    chg = np.abs(pd.Series(c).pct_change(fill_method=None).to_numpy())
    bad = np.nan_to_num(chg, nan=0.0) > BAD_MOVE
    bars = {"date": g.index.values, "adt": adt}
    for h in HORIZONS:
        fwd = np.full(n, np.nan)
        if n > h + 1:
            fwd[:n - h - 1] = o[h + 1:] / o[1:n - h] - 1
        badwin = np.zeros(n, bool)
        for t in range(n):
            badwin[t] = bad[max(0, t - 5):min(n, t + h + 2)].any()
        elig = (n >= MIN_BARS) & np.isfinite(fwd) & (np.nan_to_num(adt) >= MIN_ADT) & ~badwin
        bars[f"fwd{h}"], bars[f"elig{h}"] = fwd, elig
    panel = pd.DataFrame(bars)
    panel["symbol"] = sym
    events = []
    if n >= MIN_BARS:
        setups = ps.swing_setups(g, nifty)
        for name, (sig, _) in setups.items():
            for h in HORIZONS:
                busy = -1
                for i in np.nonzero(sig)[0]:
                    if i <= busy:
                        continue
                    busy = i + h
                    if bars[f"elig{h}"][i]:
                        events.append((name, h, sym, g.index[i], bars[f"fwd{h}"][i], adt[i]))
    return panel, events


def gate0(conn, panel, k=20, seed=0):
    rows = panel[panel[f"elig{PRIMARY}"]].reset_index(drop=True)
    rnd = random.Random(seed)
    picks = [rows.iloc[rnd.randrange(len(rows))] for _ in range(k)]
    cur = conn.cursor()
    worst = 0.0
    for r in picks:
        cur.execute("SELECT open FROM stock_ohlcv WHERE symbol = %s AND date > %s AND open > 0 AND close > 0 "
                    "ORDER BY date LIMIT %s", (r["symbol"], pd.Timestamp(r["date"]).date(), PRIMARY + 1))
        opens = [float(x[0]) for x in cur.fetchall()]
        worst = max(worst, abs(opens[PRIMARY] / opens[0] - 1 - r[f"fwd{PRIMARY}"]))
    return worst


def grade(series):
    s = series.sort_index()
    n = len(s)
    mean, se_, t = se.newey_west_t(s, se.nw_lags(n, PRIMARY))
    p = 2 * (1 - norm.cdf(abs(t))) if math.isfinite(t) else float("nan")
    half = n // 2
    span_years = (s.index.max() - s.index.min()).days / 365.25 if n else 0.0
    return {"dates": n, "span_years": round(span_years, 2), "mean_net_excess_pct": mean * 100,
            "t": t, "p": p, "first_half_pct": s.iloc[:half].mean() * 100 if half else float("nan"),
            "second_half_pct": s.iloc[half:].mean() * 100 if half else float("nan")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index-symbol", required=True)
    args = ap.parse_args()
    conn = psycopg2.connect(os.environ["POSTGRES_URL"])
    conn.set_session(readonly=True)
    df, nifty = load(conn, args.index_symbol)
    panels, events = [], []
    for sym, g in df.groupby("symbol", sort=True):
        p, e = per_symbol(sym, g, nifty)
        panels.append(p)
        events.extend(e)
    panel = pd.concat(panels, ignore_index=True)

    worst = gate0(conn, panel)
    print(f"gate0: max |script - SQL| forward return over 20 pairs = {worst:.2e}")
    if not worst < 1e-9:
        raise SystemExit("GATE 0 FAILED - no result read")

    uni = {h: panel[panel[f"elig{h}"]].groupby("date")[f"fwd{h}"].mean() for h in HORIZONS}
    ev = pd.DataFrame(events, columns=["setup", "h", "symbol", "date", "fwd", "adt"])
    ev["uni"] = [uni[h].get(d, np.nan) for h, d in zip(ev["h"], ev["date"])]
    ev["cost"] = [imc.round_trip_cost_bps(notional=1e6, trade_type="delivery",
                                          participation_rate=imc.participation_from_adt(a), adt=a) for a in ev["adt"]]
    ev["gross_excess"] = ev["fwd"] - ev["uni"]
    ev["net_excess"] = ev["gross_excess"] - ev["cost"]

    out = {"panel": {"symbols": int(panel["symbol"].nunique()), "first": str(panel["date"].min())[:10],
                     "last": str(panel["date"].max())[:10],
                     "eligible_bars_h10": int(panel[f"elig{PRIMARY}"].sum())}, "gate0_max_abs_diff": worst}
    results = {}
    for h in HORIZONS:
        for name in ps.SETUPS:
            e = ev[(ev["setup"] == name) & (ev["h"] == h)]
            r = grade(e.groupby("date")["net_excess"].mean()) if len(e) else {"dates": 0}
            r["events"] = int(len(e))
            r["gross_excess_pct"] = float(e["gross_excess"].mean() * 100) if len(e) else float("nan")
            r["mean_cost_pct"] = float(e["cost"].mean() * 100) if len(e) else float("nan")
            results[(name, h)] = r
    prim = [results[(nm, PRIMARY)] for nm in ps.SETUPS]
    pv = [r["p"] if r.get("dates") and math.isfinite(r.get("p", float("nan"))) else 1.0 for r in prim]
    sig = se.holm(pv)
    for nm, r, s in zip(ps.SETUPS, prim, sig):
        r["holm"] = bool(s)
        if r.get("dates", 0) < 100 or r.get("span_years", 0) < 1:
            r["verdict"] = "LOW-DATA"
        elif r["mean_net_excess_pct"] > 0 and s and r["first_half_pct"] > 0 and r["second_half_pct"] > 0:
            r["verdict"] = "PASS"
        else:
            r["verdict"] = "FAIL"
    out["results"] = {f"{nm}|h{h}": r for (nm, h), r in results.items()}
    (HERE / "result.json").write_text(json.dumps(out, indent=1, default=float))

    lines = [f"panel: {out['panel']}", f"gate0 max abs diff: {worst:.2e}", "",
             f"PRIMARY h={PRIMARY} (net excess vs equal-weight eligible universe, per signal date; NW t; Holm over 23)",
             f"{'setup':30s} {'events':>7s} {'dates':>6s} {'gross%':>7s} {'cost%':>6s} {'net%':>7s} {'t':>6s} "
             f"{'p':>7s} {'holm':>5s} {'H1%':>7s} {'H2%':>7s} verdict"]
    for nm in ps.SETUPS:
        r = results[(nm, PRIMARY)]
        if not r.get("dates"):
            lines.append(f"{nm:30s} {0:7d} {'':>6s} no events  LOW-DATA")
            continue
        lines.append(f"{nm:30s} {r['events']:7d} {r['dates']:6d} {r['gross_excess_pct']:7.3f} {r['mean_cost_pct']:6.3f} "
                     f"{r['mean_net_excess_pct']:7.3f} {r['t']:6.2f} {r['p']:7.4f} {str(r['holm']):>5s} "
                     f"{r['first_half_pct']:7.3f} {r['second_half_pct']:7.3f} {r['verdict']}")
    lines += ["", "SECONDARY (descriptive only): net excess % per signal date, t"]
    for nm in ps.SETUPS:
        cells = []
        for h in (5, 20):
            r = results[(nm, h)]
            cells.append(f"h{h} {r.get('mean_net_excess_pct', float('nan')):7.3f} (t {r.get('t', float('nan')):5.2f})"
                         if r.get("dates") else f"h{h} n/a")
        lines.append(f"{nm:30s} " + "   ".join(cells))
    (HERE / "result.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
