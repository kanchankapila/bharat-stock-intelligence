"""AF-20261207-09: PyneCore pilot, graded exactly as PREREGISTRATION.md (same folder) freezes.

Runs under the repo venv; shells out to an isolated `pyne` (pynesys-pynecore) for the compiled scripts.
    POSTGRES_URL=... backend-python/venv/bin/python research/out/pyne-pilot-20261207/run_pilot.py \
        --pyne /tmp/pyne-venv/bin/pyne --workdir /tmp/pyne-src
Read-only against Postgres; writes only under --workdir and next to this file.
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pandas as pd
import psycopg2
from scipy.stats import norm

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "server"))

import indian_market_costs as imc  # noqa: E402
import signal_eval as se  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
STRATEGIES = ["kama_strategy_kaufman_s_adaptive_moving_average_h8cfMnVH", "gaussian_channel_strategy_erJi1tWf",
              "chandelier_exit_strategy_yca6gmSk", "profit_maximizer_pmax_strategy_long_short_v6Ws9H9j",
              "alphatrend_strategy_3wdQu7P3"]
INDICATORS = ["laguerre_rsi_B094baNp", "ttm_squeeze_pro_0drMdHsO", "quantitative_qualitative_estimation_qqe_0vn4HZ7O",
              "range_filter_dw_lut7sBgG", "alphatrend_o50NYLAZ", "gaussian_channel_dw_WpVY7GKW",
              "zlsma_zero_lag_lsma_3LGnSrQN", "redk_trader_pressure_index_tpx_v1_0_v8sBugsW",
              "cumulative_delta_volume_vB1T3EMp", "fisherrsi_SWMIQVzR"]
GRADE_FROM = pd.Timestamp("2023-01-02")
H = 10


def universe(conn):
    q = """WITH b AS (SELECT o.symbol, COUNT(*) AS bars,
                         AVG(o.close * o.volume) FILTER (WHERE o.date >= '2022-01-01' AND o.date < '2023-01-01') AS tv22
                  FROM stock_ohlcv o JOIN nse_stocks n ON n.symbol = o.symbol AND n.status = 'ACTIVE'
                  WHERE o.open > 0 AND o.close > 0 GROUP BY o.symbol)
           SELECT symbol FROM b WHERE bars >= 1000 AND tv22 IS NOT NULL ORDER BY tv22 DESC LIMIT 100"""
    return pd.read_sql(q, conn)["symbol"].tolist()


def bars(conn, symbols):
    q = """SELECT symbol, date::date AS date, open, high, low, close, volume FROM stock_ohlcv
           WHERE symbol = ANY(%s) AND open > 0 AND close > 0 ORDER BY symbol, date"""
    df = pd.read_sql(q, conn, params=(symbols,), parse_dates=["date"])
    return df.drop_duplicates(["symbol", "date"], keep="last")


def export(df, data_dir, pyne, workdir):
    for sym, g in df.groupby("symbol"):
        name = f"NSE_{sym.replace('&', '_').replace('-', '_')}_1D"
        out = g.assign(timestamp=(g["date"].dt.tz_localize("Asia/Kolkata").astype("int64") // 10**9))
        out[["timestamp", "open", "high", "low", "close", "volume"]].to_csv(data_dir / f"{name}.csv", index=False)
        subprocess.run([pyne, "data", "convert-from", str(data_dir / f"{name}.csv"), "-p", "NSE", "-s", sym,
                        "-tz", "Asia/Kolkata"], cwd=workdir, check=True, capture_output=True,
                       env={**os.environ, "PYNE_NO_LOGO": "1"})
        yield sym, name


def run_one(pyne, workdir, kind, script, sym, data_name, out_dir):
    base = out_dir / f"{kind}_{script}__{sym}"
    cmd = [pyne, "run", f"{kind}_{script}", data_name, "-pp", f"{base}.csv"]
    if kind == "strategy":
        cmd += ["-sp", f"{base}_strat.csv", "-tp", f"{base}_trade.csv"]
    p = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, env={**os.environ, "PYNE_NO_LOGO": "1"})
    ok = p.returncode == 0 and pathlib.Path(f"{base}.csv").exists()
    return kind, script, sym, ok, "" if ok else (p.stderr or p.stdout)[-400:]


def fwd_returns(df):
    out = []
    for sym, g in df.groupby("symbol"):
        g = g.sort_values("date").reset_index(drop=True)
        o = g["open"].to_numpy(float)
        f = np.full(len(g), np.nan)
        if len(g) > H + 1:
            f[:len(g) - H - 1] = o[H + 1:] / o[1:len(g) - H] - 1
        adt = (g["close"] * g["volume"]).rolling(60).mean()
        out.append(pd.DataFrame({"symbol": sym, "date": g["date"], "fwd": f, "close": g["close"], "adt": adt}))
    return pd.concat(out, ignore_index=True)


def indicator_value(path):
    d = pd.read_csv(path)
    plots = [c for c in d.columns if c not in ("time", "open", "high", "low", "close", "volume")]
    for c in plots:
        v = pd.to_numeric(d[c], errors="coerce")
        if v.nunique(dropna=True) > 1:
            return c, v, d
    return None, None, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pyne", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--procs", type=int, default=6)
    a = ap.parse_args()
    workdir = pathlib.Path(a.workdir)
    data_dir, out_dir = workdir / "data", workdir / "output" / "pilot"
    out_dir.mkdir(parents=True, exist_ok=True)
    conn = psycopg2.connect(os.environ["POSTGRES_URL"])
    conn.set_session(readonly=True)
    syms = universe(conn)
    df = bars(conn, syms)
    names = dict(export(df, data_dir, a.pyne, workdir))
    print(f"universe {len(syms)} symbols, exported {len(names)}", flush=True)

    jobs = [("strategy", s, sym) for s in STRATEGIES for sym in names] + \
           [("indicator", s, sym) for s in INDICATORS for sym in names]
    runs = []
    with cf.ThreadPoolExecutor(a.procs) as ex:
        futs = [ex.submit(run_one, a.pyne, workdir, k, s, sym, names[sym], out_dir) for k, s, sym in jobs]
        for i, f in enumerate(cf.as_completed(futs)):
            runs.append(f.result())
            if i % 100 == 0:
                print(f"{i}/{len(jobs)} runs", flush=True)
    feas = pd.DataFrame(runs, columns=["kind", "script", "symbol", "ok", "error"])

    fr = fwd_returns(df)
    fr_idx = fr.set_index(["symbol", "date"])
    report = {"universe": syms, "feasibility": {}, "indicators": {}, "strategies": {}}
    for (k, s), g in feas.groupby(["kind", "script"]):
        report["feasibility"][f"{k}:{s}"] = {"ok": int(g["ok"].sum()), "failed": int((~g["ok"]).sum()),
                                             "errors": sorted(set(e.strip().splitlines()[-1] for e in g["error"] if e))[:3]}

    # indicators
    pvals, ind_rows = [], []
    for s in INDICATORS:
        parts = []
        for sym in names:
            path = out_dir / f"indicator_{s}__{sym}.csv"
            if not path.exists():
                continue
            col, v, d = indicator_value(path)
            if col is None:
                continue
            dates = pd.to_datetime(d["time"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()
            parts.append(pd.DataFrame({"symbol": sym, "date": dates, "raw": v.to_numpy(), "close": d["close"].to_numpy(float),
                                       "col": col}))
        p = pd.concat(parts, ignore_index=True)
        col = p["col"].mode().iloc[0]
        ratio = (p["raw"] / p["close"]).median()
        level = 0.5 <= ratio <= 2
        p["sig"] = p["close"] / p["raw"] - 1 if level else p["raw"]
        p = p.join(fr_idx["fwd"], on=["symbol", "date"])
        p = p[p["date"] >= GRADE_FROM].replace([np.inf, -np.inf], np.nan)
        ic = se.daily_rank_ic(p, "sig", "fwd", min_n=30)
        summ = se.ic_summary(ic, H)
        half = len(ic) // 2
        r = {"column": col, "price_level": bool(level), "dates": int(len(ic)), **summ,
             "h1_mean_ic": float(ic.iloc[:half].mean()) if half else float("nan"),
             "h2_mean_ic": float(ic.iloc[half:].mean()) if half else float("nan"),
             "placebo_ic": se.placebo_ic(p.dropna(subset=["sig", "fwd"]), "sig", "fwd")}
        ind_rows.append((s, r))
        pv = summ.get("p_cal")
        pvals.append(pv if pv is not None and math.isfinite(pv) else 1.0)
    holm = se.holm(pvals)
    for (s, r), hsig in zip(ind_rows, holm):
        mean = r.get("mean_ic", float("nan"))
        same = np.sign(r["h1_mean_ic"]) == np.sign(mean) == np.sign(r["h2_mean_ic"])
        r["holm"] = bool(hsig)
        r["label"] = "ORDERING" if hsig and same else "NONE"
        report["indicators"][s] = r

    # strategies
    closes = df.pivot(index="date", columns="symbol", values="close").sort_index()
    for s in STRATEGIES:
        trades = []
        for sym in names:
            path = out_dir / f"strategy_{s}__{sym}_trade.csv"
            if not path.exists():
                continue
            t = pd.read_csv(path)
            if t.empty:
                continue
            price_col = [c for c in t.columns if c.startswith("Price")][0]
            t["dt"] = pd.to_datetime(t["Date/Time"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()
            for _, g in t.groupby("Trade #"):
                ent = g[g["Type"].str.startswith("Entry long")]
                ext = g[g["Type"].str.startswith("Exit long")]
                if ent.empty or ext.empty:
                    continue
                e, x = ent.iloc[0], ext.iloc[-1]
                if e["dt"] < GRADE_FROM:
                    continue
                ret = x[price_col] / e[price_col] - 1
                win = closes.loc[(closes.index >= e["dt"]) & (closes.index <= x["dt"])]
                bench = (win.iloc[-1] / win.iloc[0] - 1).mean() if len(win) > 1 else 0.0
                adt = fr_idx["adt"].get((sym, e["dt"]), np.nan)
                adt = None if not np.isfinite(adt) else float(adt)
                cost = imc.round_trip_cost_bps(notional=1e6, trade_type="delivery",
                                               participation_rate=imc.participation_from_adt(adt), adt=adt)
                trades.append((sym, e["dt"], x["dt"], ret - bench, ret - bench - cost, (x["dt"] - e["dt"]).days))
        tr = pd.DataFrame(trades, columns=["symbol", "entry", "exit", "gross_excess", "net_excess", "days"])
        if tr.empty:
            report["strategies"][s] = {"trades": 0}
            continue
        series = tr.groupby("entry")["net_excess"].mean()
        mean, _, t = se.newey_west_t(series, 20)
        r = {"trades": int(len(tr)), "entry_dates": int(len(series)), "mean_gross_excess_pct": tr["gross_excess"].mean() * 100,
             "mean_net_excess_pct": tr["net_excess"].mean() * 100, "mean_days": float(tr["days"].mean()),
             "nw_t_entry_date_series": t, "date_series_mean_pct": mean * 100}
        r["nominated"] = bool(r["mean_net_excess_pct"] > 0 and math.isfinite(t) and t >= 2)
        report["strategies"][s] = r

    (HERE / "result.json").write_text(json.dumps(report, indent=1, default=float))
    lines = ["FEASIBILITY (runs ok / failed)"]
    lines += [f"  {k:75s} {v['ok']:4d} / {v['failed']:3d} {v['errors']}" for k, v in report["feasibility"].items()]
    lines += ["", f"INDICATORS (daily rank IC vs open->open h={H}, from {GRADE_FROM.date()}; Holm over 10)",
              f"  {'indicator':52s} {'column':18s} {'lvl':>4s} {'dates':>5s} {'meanIC':>8s} {'t_nw':>6s} {'p_cal':>7s} {'H1':>7s} {'H2':>7s} {'placebo':>8s} label"]
    for s, r in report["indicators"].items():
        lines.append(f"  {s:52s} {str(r['column'])[:18]:18s} {str(r['price_level'])[:4]:>4s} {r['dates']:5d} "
                     f"{r.get('mean_ic', float('nan')):8.4f} {r.get('t_nw', float('nan')):6.2f} {r.get('p_cal', float('nan')):7.4f} "
                     f"{r['h1_mean_ic']:7.4f} {r['h2_mean_ic']:7.4f} {r['placebo_ic']:8.4f} {r['label']}")
    lines += ["", "STRATEGIES (long trades from 2023-01-02; excess vs equal-weight universe; delivery cost)",
              f"  {'strategy':58s} {'trades':>6s} {'gross%':>7s} {'net%':>7s} {'days':>5s} {'NW t':>6s} nominated"]
    for s, r in report["strategies"].items():
        if not r.get("trades"):
            lines.append(f"  {s:58s} {0:6d}")
            continue
        lines.append(f"  {s:58s} {r['trades']:6d} {r['mean_gross_excess_pct']:7.3f} {r['mean_net_excess_pct']:7.3f} "
                     f"{r['mean_days']:5.1f} {r['nw_t_entry_date_series']:6.2f} {r['nominated']}")
    (HERE / "result.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
