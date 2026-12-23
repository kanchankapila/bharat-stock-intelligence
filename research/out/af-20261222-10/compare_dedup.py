"""AF-20261222-10: accuracy before and after renamed companies stop being counted twice.

READ-ONLY. Every database session is opened with default_transaction_read_only=on, and no model file is written.
Run it from a checkout that contains src/server/renamed_symbols.py; the "before" arm switches the fix off.

    python compare_dedup.py run     --repo <checkout> --out <dir> [--env <.env>]    (all arms, one process at a time)
    python compare_dedup.py report  --out <dir>                                      (tables from the saved arms)

Arms
  before    the loaders without the fix
  drop      the old ticker's duplicated bars removed, nothing else (factor_backtest only)
  after     the fix: drop (old tickers and retired spellings), plus dated side data (delivery, P/B, ...) stored under the old ticker moved to the new one
  placebo1..3  as many ordinary stocks removed at random (breakout only): the size of a change that means nothing

Fixed before any result was seen
  Factors: momentum_12_1 (primary), value_book_to_price, and a random control. Top 50, 21 sessions, next-open entry.
  Floors Rs 5 cr (primary) and Rs 1 cr. Cost 0.30% and 0.50% a round trip.
  Breakout: purged out-of-fold AUC and held-out AUC, pooled as the module reports them and averaged per date.
  "Moved" means: AUC by more than 0.005 (the module's own promotion margin) AND outside the placebo range; or a factor's net
  excess by 0.10 points a period or more, or its t crossing 2. The fix is a correctness fix and does not depend on the result.
  Amended 2026-12-22 after a first factor run and before any breakout result: the fix also drops retired spellings the exchange
  never listed (LARSEN, NESTLE), so every arm is run again with it, on the prices corrected that day.
"""
import argparse
import hashlib
import os
import pickle
import subprocess
import sys

import numpy as np
import pandas as pd

FB_ARMS = ("before", "drop", "after")
BC_ARMS = ("before", "after", "placebo1", "placebo2", "placebo3")
FACTORS = ("momentum_12_1", "value_book_to_price", "_control_random")
FLOORS = {"5cr": 5e7, "1cr": 1e7}
COSTS = {"0.30%": 15.0, "0.50%": 25.0}


def day(s):
    return pd.to_datetime(s).dt.strftime("%Y-%m-%d")


def identical_twins(bars):
    """Same (date, open, close, volume) under two tickers on 20+ days, found without any ISIN: a cross-check on the pair list."""
    b = bars[bars["volume"] > 0][["symbol", "date", "open", "close", "volume"]]
    b = b[b.duplicated(["date", "open", "close", "volume"], keep=False)]
    m = b.merge(b, on=["date", "open", "close", "volume"])
    m = m[m["symbol_x"] < m["symbol_y"]]
    n = m.groupby(["symbol_x", "symbol_y"]).size()
    return [(a, c, int(k)) for (a, c), k in n[n >= 20].items()]


def lean_reader(db_compat):
    """db_compat.read_df with the same rows and types, fetched in pieces with each ticker and date held once: a plain read
    of stock_ohlcv holds every value as a Python object and needs several GB."""
    from sqlalchemy import text

    def read(sql, params=()):
        seen, parts = {}, []
        with db_compat.get_engine().connect().execution_options(stream_results=True, max_row_buffer=100_000) as conn:
            for part in pd.read_sql(text(db_compat.translate(sql)), conn, params=db_compat.build_params(params), chunksize=100_000):
                for c in part.columns.intersection(["symbol", "date", "series"]):
                    part[c] = [seen.setdefault(v, v) for v in part[c]]
                parts.append(part)
        if len(parts) == 1:
            return parts[0]
        for part in parts:                              # a numeric column that is empty for one whole piece arrives as text
            for c in part.columns[part.dtypes == object]:
                if part[c].isna().all():
                    part[c] = part[c].astype(float)
        return pd.concat(parts, ignore_index=True)
    return read


def setup(repo, end, env):
    if env:
        from dotenv import load_dotenv
        load_dotenv(env, override=False)
    os.environ["PGOPTIONS"] = (os.environ.get("PGOPTIONS", "") + " -c default_transaction_read_only=on").strip()
    sys.path.insert(0, os.path.join(repo, "src", "server"))
    os.chdir(repo)
    import db_compat
    ro = str(db_compat.read_df("SELECT current_setting('default_transaction_read_only') AS v")["v"].iloc[0])
    if ro != "on":
        sys.exit("refusing to run: the database session is not read-only")
    db_compat.read_df = lean_reader(db_compat)      # before the loaders import it


def aliases_of(bars, kept, plan):
    return sorted(set(bars["symbol"]) - set(kept["symbol"]) - set(plan))


def drop_rows(df, plan):
    upto = df["symbol"].map({o: p["upto"] for o, p in plan.items()}).fillna("")
    return df[day(df["date"]) > upto]


def run_factor(arm, repo, out, end, env):
    setup(repo, end, env)
    import factor_backtest as fb
    fb.FACTORS["_control_random"] = lambda d: pd.Series(
        [int(hashlib.md5(f"{s}|{t}".encode()).hexdigest()[:12], 16) for s, t in zip(d["symbol"], d["date"])],
        index=d.index, dtype=float)
    state, dedup = {}, fb.drop_renamed_duplicates

    def spy(bars, read):
        kept, plan = dedup(bars, read)
        state.update(bars=len(bars), plan=plan, dropped_bars=len(bars) - len(kept),
                     aliases=aliases_of(bars, kept, plan))
        if arm != "before":
            return kept, plan
        state["twins"] = identical_twins(bars)
        return bars, {}
    fb.drop_renamed_duplicates = spy
    if arm == "drop":
        fb.carry_to_new_symbol = lambda df, *a, **k: df

    # The three factors read price history and P/B only: the other columns are dropped or never loaded, which changes no number.
    valuation = fb._add_valuation
    fb._add_valuation = lambda px, *a: valuation(px[["symbol", "date", "next_open", "adt20", "r12_1"]].copy(), *a)
    for name in ("insider", "mojo_indigraph", "sector", "beta_and_idio_vol", "screener_breadth", "feature_store",
                 "earnings_category", "win_probability"):
        setattr(fb, "_add_" + name, lambda px, *a: px)

    panel = fb.load_price_panel("2021-01-01", end, 1e7)
    old = set(state["plan"])
    res = {"arm": arm, "end": end, **state, "runs": {}, "old_ticker_writeoffs": {}}
    for floor, adt in FLOORS.items():
        panel["signal_eligible"] = panel["adt20"] >= adt
        panel["eligible"] = panel["signal_eligible"] & panel["next_open"].notna() & (panel["next_open"] > 0)
        by, ex, alive = fb.index_by_date(panel), fb.index_exit_prices(panel), fb.index_last_alive(panel)
        d = sorted(panel.loc[panel["eligible"], "date"].unique())[::21]
        res["old_ticker_writeoffs"][floor] = [
            [s, a] for a, b in zip(d, d[1:]) for s in by[a]["symbol"] if (s in old or s in state["aliases"]) and alive.get(s, "") < b]
        for f in FACTORS:
            for cname, bps in COSTS.items():
                try:
                    r = fb.run_backtest(panel, f, 21, 50, bps, by_date=by, exit_by_date=ex, last_alive=alive)
                except Exception as e:      # noqa: BLE001
                    res["runs"][f"{f}|{floor}|{cname}"] = {"error": repr(e)[:200]}
                    continue
                r["_periods_df"] = r["_periods_df"].to_dict("list")
                res["runs"][f"{f}|{floor}|{cname}"] = r
    pickle.dump(res, open(os.path.join(out, f"factor_{arm}.pkl"), "wb"))
    print(f"[factor:{arm}] done", flush=True)


def run_breakout(arm, repo, out, end, env):
    setup(repo, end, env)
    import breakout_classifier as bc
    state, dedup, read = {}, bc.drop_renamed_duplicates, bc.read_df

    def read_to_end(sql, params=()):
        df = read(sql, params)
        return df[day(df["date"]) <= end].reset_index(drop=True) if "FROM stock_ohlcv" in sql else df

    def spy(bars, rd):
        kept, plan = dedup(bars, rd)
        state.update(bars=len(bars), plan=plan, aliases=aliases_of(bars, kept, plan))
        if arm == "after":
            return kept, plan
        if arm == "before":
            return bars, {}
        # placebo: one ordinary stock with a similar number of bars leaves for each symbol the fix removes
        n = bars.groupby("symbol").size()
        gone = {**{o: p["bars"] for o, p in plan.items()}, **{a: int(n[a]) for a in state["aliases"]}}
        ordinary = sorted(set(n.index) - set(gone) - {p["new"] for p in plan.values()})
        rng, pick = np.random.default_rng(int(arm[-1])), {}
        for old in gone:
            near = sorted((s for s in ordinary if s not in pick), key=lambda s: abs(n[s] - gone[old]))[:200]
            pick[str(rng.choice(near))] = None
        state["removed"] = sorted(pick)
        return bars[~bars["symbol"].isin(pick)], pick
    bc.read_df, bc.drop_renamed_duplicates = read_to_end, spy
    r = bc.evaluate_purged_cv(bc.load_labeled_features())
    df = r["df"]
    keep = pd.DataFrame({"symbol": df["symbol"].values, "date": df["date"].values, "y": np.asarray(r["y"]), "p": r["oof"]})
    cv = set(r["cv_df"]["date"].unique()) if r["trained"] else set()
    keep["part"] = np.where(keep["date"].isin(cv), "oof", "holdout")
    res = {"arm": arm, "end": end, **state, "rows": keep.dropna(subset=["p"]),
           "reported": {k: r[k] for k in ("n", "auc", "test_auc", "base_rate", "lift")}}
    pickle.dump(res, open(os.path.join(out, f"breakout_{arm}.pkl"), "wb"))
    print(f"[breakout:{arm}] done", flush=True)


def aucs(rows):
    from sklearn.metrics import roc_auc_score
    out = {}
    for part, g in rows.groupby("part"):
        out[part] = roc_auc_score(g["y"], g["p"])
        per = [roc_auc_score(x["y"], x["p"]) for _, x in g.groupby("date") if x["y"].nunique() == 2]
        out[part + "_per_date"], out[part + "_dates"] = float(np.mean(per)), len(per)
    return out


def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / len(x) ** 0.5)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def report(out):
    L = []
    load = lambda n: pickle.load(open(os.path.join(out, n + ".pkl"), "rb")) if os.path.exists(os.path.join(out, n + ".pkl")) else None
    fa = {a: load("factor_" + a) for a in FB_ARMS}
    b0 = fa["before"]
    if b0:
        L += [f"# Renamed companies counted twice: before and after (data to {b0['end']})", "",
              f"{len(b0['plan'])} old tickers, {sum(p['bars'] for p in b0['plan'].values()):,} duplicate bars of {b0['bars']:,}. "
              f"Bars the fix removes: {b0['dropped_bars']:,}.", "",
              "| Old | New | Duplicate bars | Removed up to |", "|---|---|---|---|"]
        L += [f"| {o} | {p['new']} | {p['bars']} | {p['upto']} |" for o, p in b0["plan"].items()] + ["", f"Retired spellings the exchange never listed: {b0['aliases']}"]
        known = {frozenset((o, p["new"])) for o, p in b0["plan"].items()}
        L += ["Identical twins the ISIN rule did not catch: " + (str([t for t in b0["twins"] if frozenset(t[:2]) not in known]) or "none")]
        for fl, w in b0["old_ticker_writeoffs"].items():
            L += [f"Renames booked as a -100% loss in the benchmark, Rs {fl} floor: {len(w)} {w}"]
        L += ["", "## Factor backtest (net excess against the equal-weight universe, % per 21 sessions)", "",
              "| Factor / floor / cost | Arm | Periods | Net excess | t | Change | t of change | Universe | One-way turnover | Write-offs |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for k in b0["runs"]:
            base = None
            for a in FB_ARMS:
                r = fa[a] and fa[a]["runs"].get(k)
                if not r:
                    continue
                if "error" in r:
                    L.append(f"| {k.replace('|', ' / ')} | {a} | {r['error']} |" + " |" * 7)
                    continue
                p = pd.DataFrame(r["_periods_df"])
                e = (p["net_pct"] - p["universe_pct"]).set_axis(p["date"])
                base = e if a == "before" else base
                diff = (e - base).dropna()
                L.append(f"| {k.replace('|', ' / ')} | {a} | {r['periods']} | {r['net_excess_vs_universe_pct']:+.3f} | {r['excess_t_stat']} | "
                         + ("| |" if a == "before" else f"{diff.mean():+.3f} | {tstat(diff):.2f} |")
                         + f" {r['universe_per_period_pct']:+.3f} | {r['avg_oneway_turnover']} | {r['missing_exits']} |")
    br = {a: load("breakout_" + a) for a in BC_ARMS}
    if br["before"]:
        plan = br["before"]["plan"]
        L += ["", "## Breakout classifier AUC", "",
              "| Arm | Rows | Reported OOF | Reported held-out | OOF, common rows | Held-out, common rows | OOF per date | Held-out per date | Lift |",
              "|---|---|---|---|---|---|---|---|---|"]
        gone = {s for a in BC_ARMS if br[a] for s in br[a].get("removed", []) + br[a]["aliases"]}
        for a in BC_ARMS:
            if not br[a]:
                continue
            x, r = aucs(drop_rows(br[a]["rows"], plan).query("symbol not in @gone")), br[a]["reported"]
            L.append(f"| {a} | {r['n']:,} | {r['auc']:.4f} | {r['test_auc']:.4f} | " + " | ".join(
                f"{x.get(c, float('nan')):.4f}" for c in ("oof", "holdout", "oof_per_date", "holdout_per_date")) + f" | {r['lift']:.2f}x |")
        L += ["", "Common rows: duplicates and every placebo stock removed from the scoring in all arms, so only the model differs."]
    txt = "\n".join(L) + "\n"
    open(os.path.join(out, "report.md"), "w", encoding="utf-8").write(txt)
    print(txt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "factor", "breakout"])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--end", default="2026-12-21")
    ap.add_argument("--arm")
    ap.add_argument("--env", help="path to the .env that holds POSTGRES_URL, when --repo is a separate checkout")
    a = ap.parse_args()
    a.out, a.repo, a.env = os.path.abspath(a.out), os.path.abspath(a.repo), a.env and os.path.abspath(a.env)
    os.makedirs(a.out, exist_ok=True)
    if a.cmd == "report":
        report(a.out)
    elif a.cmd == "run":
        for kind, arms in (("factor", FB_ARMS), ("breakout", BC_ARMS)):
            for arm in arms:
                if not os.path.exists(os.path.join(a.out, f"{kind}_{arm}.pkl")):
                    subprocess.run([sys.executable, os.path.abspath(__file__), kind, "--arm", arm, "--repo", a.repo,
                                    "--out", a.out, "--end", a.end] + (["--env", a.env] if a.env else []), check=True)
        report(a.out)
    else:
        (run_factor if a.cmd == "factor" else run_breakout)(a.arm, a.repo, a.out, a.end, a.env)
