"""Checks added AFTER the results were read. Not part of PREREGISTRATION.md and they change no verdict there.

    python fill_check.py <bars.pkl> <results_dir> <control_results_dir>      (backend-python/venv)

Daily bars do not say whether the high or the low came first, so any exit filled inside a bar rests on an
assumed price path. This re-grades with every such exit moved to that bar's close.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as a  # noqa: E402

OFF_OPEN = 5e-4


def regrade(spells_by_symbol, x_all, dates, bench):
    """Same spells, exits that were not at the open moved to the close of their bar."""
    out = {}
    for s, spells in spells_by_symbol.items():
        x = x_all[s]
        out[s] = []
        for entry_t, entry_p, exit_t, exit_p in spells:
            moved = False
            if exit_t is not None:
                i1 = x["at"][int(exit_t)]
                if abs(exit_p / x["o"][i1] - 1) > OFF_OPEN:
                    exit_p, moved = x["c"][i1], True
            out[s].append((entry_t, entry_p, exit_t, exit_p, moved))
    n = len(dates)
    net, gross, raw, held = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    for s, spells in out.items():
        x = x_all[s]
        for entry_t, entry_p, exit_t, exit_p, moved in spells:
            i0 = x["at"][int(entry_t)]
            i1 = x["at"][int(exit_t)] if exit_t is not None else len(x["c"]) - 1
            di, r, b, cost = a.spell_returns(x, bench, i0, i1, entry_p, exit_p if exit_t is not None else None)
            if moved and i1 > i0:
                b[-1] = bench[0][di[-1]]
            np.add.at(net, di, r - b - cost)
            np.add.at(gross, di, r - b)
            np.add.at(raw, di, r - cost)
            np.add.at(held, di, 1)
    return net, gross, raw, held


def exit_profile(spells_by_symbol, x_all):
    closed = intrabar = same_bar = 0
    for s, spells in spells_by_symbol.items():
        x = x_all[s]
        for entry_t, _, exit_t, exit_p in spells:
            if exit_t is None:
                continue
            i1 = x["at"][int(exit_t)]
            closed += 1
            same_bar += int(entry_t) == int(exit_t)
            intrabar += abs(exit_p / x["o"][i1] - 1) > OFF_OPEN
    return intrabar / max(closed, 1), same_bar / max(closed, 1)


def top_symbols(spells_by_symbol, x_all, dates, bench, held, k=5):
    """The k stocks that contributed most to the book's summed daily excess."""
    d = np.array(dates)
    use = (d >= a.PERIODS["sel"][0]) & (held >= a.MIN_HELD)
    total = {}
    for s, spells in spells_by_symbol.items():
        net, *_ = a.book({s: spells}, dates, x_all, bench)
        total[s] = float((net[use] / held[use]).sum())
    return sorted(total, key=total.get, reverse=True)[:k]


def periods(dates, series):
    out = {}
    for key, (lo, hi) in a.PERIODS.items():
        out.update({f"{key}_{k}": v for k, v in a.stats(dates, *series, lo, hi).items()})
    return out


def line(label, s):
    return (f"  {label:22s} selection {s.get('sel_net_ann', np.nan):+7.1f}% (t {s.get('sel_t', np.nan):+5.1f})   "
            f"confirmation {s.get('conf_net_ann', np.nan):+7.1f}% (t {s.get('conf_t', np.nan):+5.1f})")


def main(bars_path, results_dir, control_dir):
    with open(bars_path, "rb") as f:
        bars = pickle.load(f)
    dates, x_all, bench = a.build(bars)
    frozen = pd.read_csv(a.HERE / "results.csv")
    passers = ["strategy_" + n for n in frozen.loc[frozen["passed"], "strategy"]]

    for path in [Path(results_dir) / f"{n}.json" for n in passers] + sorted(Path(control_dir).glob("strategy_*.json")):
        d = json.loads(path.read_text())
        spells = d["symbols"]
        net, gross, raw, held, trades, bar_days, _ = a.book(spells, dates, x_all, bench)
        intrabar, same_bar = exit_profile(spells, x_all)
        print(f"{d['strategy'][len('strategy_'):]}: trades={trades} errors={d['errors']} "
              f"exits_inside_bar={intrabar:.0%} bought_and_sold_same_bar={same_bar:.0%}")
        print(line("as filled", periods(dates, (net, gross, raw, held))))
        print(line("exits at the close", periods(dates, regrade(spells, x_all, dates, bench))))
        drop = set(top_symbols(spells, x_all, dates, bench, held))
        rest = a.book({s: v for s, v in spells.items() if s not in drop}, dates, x_all, bench)[:4]
        print(line("without 5 best stocks", periods(dates, rest)))

    rows = []
    for path in sorted(Path(results_dir).glob("strategy_*.json")):
        d = json.loads(path.read_text())
        if d.get("skipped"):
            continue
        row = dict(strategy=d["strategy"][len("strategy_"):], intrabar=exit_profile(d["symbols"], x_all)[0])
        row.update(periods(dates, regrade(d["symbols"], x_all, dates, bench)))
        rows.append(row)
    df = pd.DataFrame(rows)
    e = df[df["sel_net_ann"].notna() & df["conf_net_ann"].notna()].copy()
    surv = e[np.array(a.benjamini_hochberg(e["sel_p"].tolist(), q=0.10)) & (e["sel_net_ann"] > 0)]
    passed = []
    if len(surv):
        passed = list(surv["strategy"][np.array(a.holm(surv["conf_p"].tolist(), alpha=0.05))
                                       & (surv["conf_net_ann"] > 0).to_numpy()])
    df.sort_values("sel_net_ann", ascending=False).to_csv(a.HERE / "results_exits_at_close.csv",
                                                          index=False, float_format="%.4g")
    print(f"\nall strategies, exits at the close: eligible={len(e)} selection_survivors={len(surv)} "
          f"would_pass={len(passed)} {passed}")
    for key in a.PERIODS:
        v = e[f"{key}_net_ann"]
        print(f"  {key:4s} net median={v.median():+.1f}% positive={(v > 0).sum()}/{len(v)}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
