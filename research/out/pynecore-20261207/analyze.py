"""Grade the holding spells against the equal-weight universe (rules: PREREGISTRATION.md).

    python analyze.py <bars.pkl> <results_dir>      (backend-python/venv)

Writes results.csv beside this file and prints the summary.
"""
import json
import pickle
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server"))
from signal_eval import benjamini_hochberg, holm, newey_west_t  # noqa: E402

COST, CLAMP, MIN_HELD, MIN_DAYS, LAGS = 0.0015, 0.40, 10, 150, 10
PERIODS = {"sel": ("2022-01-01", "2024-12-31"), "conf": ("2025-01-01", "2026-12-07")}


def day(ts_ms):
    return datetime.fromtimestamp(ts_ms / 1000).date().isoformat()


def build(bars):
    dates = sorted({day(r[0]) for v in bars.values() for r in v})
    pos = {d: i for i, d in enumerate(dates)}
    sym = {}
    total = np.zeros((3, len(dates)))
    count = np.zeros((3, len(dates)))
    for s, v in bars.items():
        a = np.array(v, dtype=float)
        o, c = a[:, 1], a[:, 4]
        prev = np.concatenate([[np.nan], c[:-1]])
        di = np.array([pos[day(t)] for t in a[:, 0]])
        sym[s] = dict(o=o, c=c, prev=prev, di=di, at={int(t): i for i, t in enumerate(a[:, 0])})
        for k, r in enumerate((c / prev - 1, c / o - 1, o / prev - 1)):  # cc, oc, co
            ok = np.isfinite(r)
            np.add.at(total[k], di[ok], np.clip(r[ok], -CLAMP, CLAMP))
            np.add.at(count[k], di[ok], 1)
    return dates, sym, total / np.maximum(count, 1)


def spell_returns(x, bench, i0, i1, entry_p, exit_p):
    """Daily gross return, benchmark and cost for one holding from bar i0 to bar i1 (exit_p None = open)."""
    cc, oc, co = bench
    di = x["di"][i0:i1 + 1]
    r = x["c"][i0:i1 + 1] / x["prev"][i0:i1 + 1] - 1
    b = cc[di].copy()
    cost = np.zeros(len(r))
    r[0], b[0], cost[0] = x["c"][i0] / entry_p - 1, oc[di[0]], COST
    if exit_p is not None:
        base = entry_p if i1 == i0 else x["prev"][i1]
        r[-1] = exit_p / base - 1
        cost[-1] += COST
        if i1 > i0:
            b[-1] = co[di[-1]] if abs(exit_p / x["o"][i1] - 1) < 5e-4 else cc[di[-1]]
    r = np.clip(r, -CLAMP, CLAMP)
    return di, r, b, cost


def book(spells_by_symbol, dates, sym, bench):
    n = len(dates)
    net, gross, raw, held = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    trades, bar_days, outside = 0, 0, 0
    for s, spells in spells_by_symbol.items():
        x = sym[s]
        for entry_t, entry_p, exit_t, exit_p in spells:
            i0 = x["at"][int(entry_t)]
            i1 = x["at"][int(exit_t)] if exit_t is not None else len(x["c"]) - 1
            di, r, b, cost = spell_returns(x, bench, i0, i1, entry_p, exit_p if exit_t is not None else None)
            np.add.at(net, di, r - b - cost)
            np.add.at(gross, di, r - b)
            np.add.at(raw, di, r - cost)
            np.add.at(held, di, 1)
            trades += 1
            bar_days += i1 - i0 + 1
            outside += abs(entry_p / x["o"][i0] - 1) > 5e-4
    return net, gross, raw, held, trades, bar_days, outside


def stats(dates, net, gross, raw, held, lo, hi):
    d = np.array(dates)
    m = (d >= lo) & (d <= hi) & (held >= MIN_HELD)
    days = int(m.sum())
    if days < MIN_DAYS:
        return dict(days=days)
    daily = pd.Series(net[m] / held[m])
    mean, _, t = newey_west_t(daily, LAGS)
    return dict(days=days, net_ann=mean * 252 * 100, gross_ann=float((gross[m] / held[m]).mean()) * 252 * 100,
                book_ann=float((raw[m] / held[m]).mean()) * 252 * 100, t=t, p=float(1 - norm.cdf(t)),
                held=float(held[m].mean()))


def controls(dates, sym, bench):
    """Harness check: random entries must lose about the cost; entering before up days must win big."""
    rng = np.random.default_rng(0)
    random_, cheat = {}, {}
    for s, x in sym.items():
        t = sorted(x["at"], key=x["at"].get)
        picks = range(1, len(t) - 6, 12)
        random_[s] = [[t[j], x["o"][j], t[j + 5], x["o"][j + 5]]
                      for j in (p + int(rng.integers(0, 6)) for p in picks) if j + 5 < len(t)]
        cheat[s] = [[t[j], x["o"][j], t[j + 1], x["o"][j + 1]]
                    for j in range(1, len(t) - 1, 3) if x["o"][j + 1] > x["o"][j] * 1.02]
    for name, spells in (("random", random_), ("cheating", cheat)):
        net, gross, raw, held, *_ = book(spells, dates, sym, bench)
        st = stats(dates, net, gross, raw, held, "2022-01-01", "2026-12-07")
        print(f"control {name:9s} days={st['days']} net_ann={st.get('net_ann', float('nan')):+.1f}% "
              f"gross_ann={st.get('gross_ann', float('nan')):+.1f}% t={st.get('t', float('nan')):+.1f}")


def main(bars_path, results_dir):
    with open(bars_path, "rb") as f:
        bars = pickle.load(f)
    dates, sym, bench = build(bars)
    controls(dates, sym, bench)

    rows, skipped = [], {}
    total_trades = total_outside = 0
    for path in sorted(Path(results_dir).glob("strategy_*.json")):
        d = json.loads(path.read_text())
        if d.get("skipped"):
            skipped[d["skipped"]] = skipped.get(d["skipped"], 0) + 1
            continue
        net, gross, raw, held, trades, bar_days, outside = book(d["symbols"], dates, sym, bench)
        total_trades += trades
        total_outside += outside
        row = dict(strategy=d["strategy"][len("strategy_"):], trades=trades,
                   avg_bars=bar_days / trades if trades else 0, errors=d["errors"])
        for key, (lo, hi) in PERIODS.items():
            row.update({f"{key}_{k}": v for k, v in stats(dates, net, gross, raw, held, lo, hi).items()})
        rows.append(row)

    df = pd.DataFrame(rows)
    for col in (f"{k}_{c}" for k in PERIODS for c in ("days", "net_ann", "gross_ann", "book_ann", "t", "p", "held")):
        if col not in df:
            df[col] = np.nan
    df["eligible"] = df["sel_net_ann"].notna() & df["conf_net_ann"].notna()
    e = df[df["eligible"]].copy()
    e["sel_pass"] = np.array(benjamini_hochberg(e["sel_p"].tolist(), q=0.10)) & (e["sel_net_ann"] > 0)
    surv = e[e["sel_pass"]]
    passed = []
    if len(surv):
        passed = list(surv["strategy"][np.array(holm(surv["conf_p"].tolist(), alpha=0.05))
                                       & (surv["conf_net_ann"] > 0).to_numpy()])
    df = df.merge(e[["strategy", "sel_pass"]], how="left", on="strategy")
    df["passed"] = df["strategy"].isin(passed)
    df.sort_values("sel_net_ann", ascending=False).to_csv(HERE / "results.csv", index=False, float_format="%.4g")

    print(f"strategies run={len(df)} skipped={skipped} trading_nothing={(df['trades'] == 0).sum()}")
    print(f"trades={total_trades} entries_not_at_open={total_outside}")
    print(f"eligible={len(e)} selection_survivors={len(surv)} PASSED={len(passed)} {passed}")
    for key in PERIODS:
        for col in ("net_ann", "gross_ann"):
            v = e[f"{key}_{col}"]
            print(f"{key:4s} {col:9s} median={v.median():+.1f}% positive={(v > 0).sum()}/{len(v)}")
        print(f"{key:4s} t>2={(e[f'{key}_t'] > 2).sum()} t<-2={(e[f'{key}_t'] < -2).sum()}")
    print(f"rank correlation of net excess, selection vs confirmation: "
          f"{e['sel_net_ann'].rank().corr(e['conf_net_ann'].rank()):+.2f}")
    show = ["strategy", "trades", "avg_bars", "sel_net_ann", "sel_t", "conf_net_ann", "conf_t", "conf_held"]
    print("\ntop 15 by selection-period net excess:")
    print(e.sort_values("sel_net_ann", ascending=False)[show].head(15).to_string(index=False, float_format="%.2f"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
