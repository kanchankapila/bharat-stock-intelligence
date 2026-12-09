"""AF-20261207-04: event study of the point-in-time market-structure columns of price_setups.structure(),
graded exactly as PREREGISTRATION.md (same folder) freezes. Harness reused from
research/out/swing-setups-20261207/run_study.py (AF-20261207-08).

Read-only against Postgres (db_compat.database_url(), i.e. the local Mac panel). Usage (from the repo root):
    backend-python/venv/bin/python research/out/smc-structure-20261208/run_study.py
"""
import hashlib
import json
import math
import pathlib
import random
import sys
import time

import numpy as np
import pandas as pd
import psycopg2
from scipy.stats import norm

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "server"))

import indian_market_costs as imc  # noqa: E402
import price_setups as ps  # noqa: E402
import signal_eval as se  # noqa: E402
from db_compat import database_url  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
HORIZONS = (5, 10)
PRIMARY = 10
MIN_BARS, MIN_ADT, BAD_MOVE = 400, 5e7, 0.35
MIN_DATES, MIN_YEARS = 100, 1.0

# (name, direction, rule on the structure() frame). Point events are the boolean columns; the three
# state columns (struct_trend, fvg_*_open) are tested as states via the same one-open-event rule.
EVENTS = [
    ("bos_up", +1, lambda s: s["bos_up"].to_numpy(bool)),
    ("choch_up", +1, lambda s: s["choch_up"].to_numpy(bool)),
    ("sweep_low", +1, lambda s: s["sweep_low"].to_numpy(bool)),
    ("fvg_bull_retest", +1, lambda s: s["fvg_bull_retest"].to_numpy(bool)),
    ("ob_bull_retest", +1, lambda s: s["ob_bull_retest"].to_numpy(bool)),
    ("struct_trend=+1", +1, lambda s: s["struct_trend"].to_numpy() == 1),
    ("fvg_bull_open>bear", +1, lambda s: s["fvg_bull_open"].to_numpy() > s["fvg_bear_open"].to_numpy()),
    ("bos_down", -1, lambda s: s["bos_down"].to_numpy(bool)),
    ("choch_down", -1, lambda s: s["choch_down"].to_numpy(bool)),
    ("sweep_high", -1, lambda s: s["sweep_high"].to_numpy(bool)),
    ("fvg_bear_retest", -1, lambda s: s["fvg_bear_retest"].to_numpy(bool)),
    ("ob_bear_retest", -1, lambda s: s["ob_bear_retest"].to_numpy(bool)),
    ("struct_trend=-1", -1, lambda s: s["struct_trend"].to_numpy() == -1),
    ("fvg_bear_open>bull", -1, lambda s: s["fvg_bear_open"].to_numpy() > s["fvg_bull_open"].to_numpy()),
]
NAMES = [e[0] for e in EVENTS]
FROZEN = {"src/server/price_setups.py", "src/server/signal_eval.py", "src/server/indian_market_costs.py",
          "research/out/smc-structure-20261208/run_study.py"}


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def check_freeze():
    pre = (HERE / "PREREGISTRATION.md").read_text()
    bad = [p for p in sorted(FROZEN) if sha(p) not in pre]
    if bad:
        raise SystemExit(f"frozen hash mismatch vs PREREGISTRATION.md: {bad}")


def load(conn):
    q = """SELECT o.symbol, o.date::date AS date, o.open, o.high, o.low, o.close, o.volume,
                  COALESCE(o.is_suspect, 0) AS is_suspect
           FROM stock_ohlcv o JOIN nse_stocks n ON n.symbol = o.symbol AND n.status = 'ACTIVE'
           WHERE o.open > 0 AND o.close > 0 ORDER BY o.symbol, o.date"""
    return pd.read_sql(q, conn, parse_dates=["date"])


def prep(g):
    g = g.set_index("date").sort_index()
    return g[~g.index.duplicated(keep="last")]


def per_symbol(sym, g):
    g = prep(g)
    o, c, v = g["open"].to_numpy(float), g["close"].to_numpy(float), g["volume"].to_numpy(float)
    n = len(g)
    adt = pd.Series(c * v).rolling(60).mean().to_numpy()
    chg = np.abs(pd.Series(c).pct_change(fill_method=None).to_numpy())
    bad = (np.nan_to_num(chg, nan=0.0) > BAD_MOVE) | (g["is_suspect"].to_numpy() == 1)
    cbad = np.concatenate([[0], np.cumsum(bad)])
    idx = np.arange(n)
    bars = {"date": g.index.values, "adt": adt}
    for h in HORIZONS:
        fwd = np.full(n, np.nan)
        if n > h + 1:
            fwd[:n - h - 1] = o[h + 1:] / o[1:n - h] - 1
        lo, hi = np.maximum(0, idx - 5), np.minimum(n, idx + h + 2)
        badwin = (cbad[hi] - cbad[lo]) > 0
        elig = (n >= MIN_BARS) & np.isfinite(fwd) & (np.nan_to_num(adt) >= MIN_ADT) & ~badwin
        bars[f"fwd{h}"], bars[f"elig{h}"] = fwd, elig
    panel = pd.DataFrame(bars)
    panel["symbol"] = sym
    events = []
    if n >= MIN_BARS:
        st = ps.structure(g)
        for name, _, rule in EVENTS:
            sig = np.asarray(rule(st), bool).copy()
            sig[:ps.MIN_HISTORY] = False
            for h in HORIZONS:
                busy = -1
                for i in np.nonzero(sig)[0]:
                    if i <= busy:
                        continue
                    busy = i + h
                    if bars[f"elig{h}"][i]:
                        events.append((name, h, sym, g.index[i], bars[f"fwd{h}"][i], adt[i]))
    return panel, events


def gate_pit(df, k=10, seed=1):
    """structure() on bars <= t must equal the full-history structure() at rows <= t."""
    rnd = random.Random(seed)
    syms = sorted(s for s, n in df.groupby("symbol").size().items() if n >= MIN_BARS)
    checked = mism = 0
    for sym in rnd.sample(syms, k):
        g = prep(df[df["symbol"] == sym])
        full = ps.structure(g)
        t = rnd.randrange(ps.MIN_HISTORY, len(g) - 30)
        cut = ps.structure(g.iloc[:t + 1])
        mism += int((cut.to_numpy() != full.iloc[:t + 1].to_numpy()).any(axis=1).sum())
        checked += t + 1
    return checked, mism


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


def grade(series, h):
    s = series.sort_index()
    n = len(s)
    mean, _, t = se.newey_west_t(s, se.nw_lags(n, h))
    p = 2 * (1 - norm.cdf(abs(t))) if math.isfinite(t) else float("nan")
    half = n // 2
    span = (s.index.max() - s.index.min()).days / 365.25 if n else 0.0
    return {"dates": n, "span_years": round(span, 2), "mean_pct": mean * 100, "t": t, "p": p,
            "h1_pct": s.iloc[:half].mean() * 100 if half else float("nan"),
            "h2_pct": s.iloc[half:].mean() * 100 if half else float("nan")}


def holm_adjusted(pv):
    m = len(pv)
    order = sorted(range(m), key=lambda i: pv[i])
    adj, run = [1.0] * m, 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[i]))
        adj[i] = run
    return adj


def main():
    t0 = time.time()
    check_freeze()
    conn = psycopg2.connect(database_url().replace("postgresql+psycopg2://", "postgresql://", 1))
    conn.set_session(readonly=True)
    df = load(conn)

    checked, mism = gate_pit(df)
    print(f"gate PIT: {checked} bar-rows over 10 symbols, {mism} rows differ (truncated vs full history)")
    if mism:
        raise SystemExit("POINT-IN-TIME GATE FAILED - no result read")

    panels, events = [], []
    for sym, g in df.groupby("symbol", sort=True):
        p, e = per_symbol(sym, g)
        panels.append(p)
        events.extend(e)
    panel = pd.concat(panels, ignore_index=True)

    worst = gate0(conn, panel)
    print(f"gate0: max |script - SQL| forward return over 20 pairs = {worst:.2e}")
    if not worst < 1e-9:
        raise SystemExit("GATE 0 FAILED - no result read")

    uni = {h: panel[panel[f"elig{h}"]].groupby("date")[f"fwd{h}"].mean() for h in HORIZONS}
    ev = pd.DataFrame(events, columns=["event", "h", "symbol", "date", "fwd", "adt"])
    ev["uni"] = [uni[h].get(d, np.nan) for h, d in zip(ev["h"], ev["date"])]
    ev["cost"] = [imc.round_trip_cost_bps(notional=1e6, trade_type="delivery",
                                          participation_rate=imc.participation_from_adt(a), adt=a) for a in ev["adt"]]
    ev["gross"] = ev["fwd"] - ev["uni"]
    ev["net"] = ev["gross"] - ev["cost"]

    res = {}
    for name, d, _ in EVENTS:
        for h in HORIZONS:
            e = ev[(ev["event"] == name) & (ev["h"] == h)]
            r = {"direction": "bullish" if d > 0 else "bearish", "events": int(len(e)),
                 "cost_pct": float(e["cost"].mean() * 100) if len(e) else float("nan")}
            for kind in ("net", "gross"):
                g = grade(e.groupby("date")[kind].mean(), h) if len(e) else {"dates": 0}
                r.update({f"{kind}_{k}": v for k, v in g.items() if k not in ("dates", "span_years")})
                r["dates"], r["span_years"] = g.get("dates", 0), g.get("span_years", 0.0)
            r["test"] = "net" if d > 0 else "gross"
            res[(name, h)] = r

    prim = [res[(nm, PRIMARY)] for nm in NAMES]
    pv = [r[f"{r['test']}_p"] if r["dates"] and math.isfinite(r.get(f"{r['test']}_p", float("nan"))) else 1.0
          for r in prim]
    sig, adj = se.holm(pv), holm_adjusted(pv)
    for (name, d, _), r, s, a in zip(EVENTS, prim, sig, adj):
        r["holm"], r["holm_p"] = bool(s), a
        if r["dates"] < MIN_DATES or r["span_years"] < MIN_YEARS:
            r["verdict"] = "LOW-DATA"
            continue
        m, h1, h2 = (r[f"{r['test']}_{k}"] for k in ("mean_pct", "h1_pct", "h2_pct"))
        if d > 0:
            r["verdict"] = "PASS" if (m > 0 and s and h1 > 0 and h2 > 0) else "FAIL"
        else:
            r["verdict"] = "AVOID-PASS" if (m < 0 and s and h1 < 0 and h2 < 0) else "FAIL"

    runtime = time.time() - t0
    out = {"ledger": "AF-20261207-04", "label": "LOCAL-PANEL",
           "panel": {"symbols": int(panel["symbol"].nunique()), "first": str(panel["date"].min())[:10],
                     "last": str(panel["date"].max())[:10], "eligible_bars_h10": int(panel[f"elig{PRIMARY}"].sum())},
           "gate_pit": {"rows_checked": checked, "rows_differ": mism}, "gate0_max_abs_diff": worst,
           "runtime_s": round(runtime, 1), "hashes": {p: sha(p) for p in sorted(FROZEN)},
           "results": {f"{nm}|h{h}": r for (nm, h), r in res.items()}}
    (HERE / "result.json").write_text(json.dumps(out, indent=1, default=float))

    L = [f"LOCAL-PANEL  ledger AF-20261207-04  panel: {out['panel']}",
         f"gate PIT: {checked} rows checked, {mism} differ   gate0 max abs diff: {worst:.2e}   runtime {runtime:.0f}s", "",
         f"PRIMARY h={PRIMARY}: excess vs equal-weight eligible universe, per signal date, NW t, Holm over {len(NAMES)}.",
         "Bullish tested on NET excess (>0); bearish tested on GROSS excess (<0, avoid/exit filter).",
         f"{'event':20s} {'dir':>4s} {'events':>7s} {'dates':>6s} {'gross%':>7s} {'cost%':>6s} {'net%':>7s} "
         f"{'t(test)':>7s} {'p':>7s} {'holm_p':>7s} {'H1%':>7s} {'H2%':>7s} verdict"]
    for nm in NAMES:
        r = res[(nm, PRIMARY)]
        if not r["dates"]:
            L.append(f"{nm:20s} no events LOW-DATA")
            continue
        k = r["test"]
        L.append(f"{nm:20s} {r['direction'][:4]:>4s} {r['events']:7d} {r['dates']:6d} {r['gross_mean_pct']:7.3f} "
                 f"{r['cost_pct']:6.3f} {r['net_mean_pct']:7.3f} {r[f'{k}_t']:7.2f} {r[f'{k}_p']:7.4f} "
                 f"{r['holm_p']:7.4f} {r[f'{k}_h1_pct']:7.3f} {r[f'{k}_h2_pct']:7.3f} {r['verdict']}")
    L += ["", "SECONDARY h=5 (descriptive only, no Holm): gross% (t) / net% (t)"]
    for nm in NAMES:
        r = res[(nm, 5)]
        L.append(f"{nm:20s} {r['events']:7d} ev {r['dates']:5d} d  gross {r.get('gross_mean_pct', float('nan')):7.3f} "
                 f"(t {r.get('gross_t', float('nan')):5.2f})  net {r.get('net_mean_pct', float('nan')):7.3f} "
                 f"(t {r.get('net_t', float('nan')):5.2f})" if r["dates"] else f"{nm:20s} n/a")
    (HERE / "result.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
