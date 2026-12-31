"""Does the better-ranking model earn anything after costs when a stock is held 20 sessions? Read-only, no database.
Rules: docs/audits/2026-12-31-hold-20-sessions-preregistration.md
    python study.py <hold20.npz> [--plant 2]        returns shuffled among each day's stocks (the default); --plant adds a pattern of that many %,
                                                    to show the test finds one when it is there
    python study.py <hold20.npz> --real <commit>    the result; refuses unless <commit> holds these exact files and rules
<hold20.npz> is written by build.py."""
import os
import subprocess
import sys

os.environ.setdefault("OMP_NUM_THREADS", "8")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import rankdata  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
from indian_market_costs import round_trip_cost_bps  # noqa: E402
from signal_eval import calibrated_nw, holm  # noqa: E402

H, BOOKS, EARLIER = 20, 4, .51        # sessions held; books started five sessions apart; the earlier result in % per 20 sessions
COST = round_trip_cost_bps(trade_type="delivery", adt=5e7)      # a fraction, whatever its name says
assert .001 < COST < .01
WINDOWS = {"2013-2020": ("2013", "2020"), "2021-2022": ("2021", "2022"), "2023-2026": ("2023", "2026")}


def book(rank, ids, locked, held, size, keep):
    """Positions to own. rank 0 is best. A held share stays while its rank is under `keep`; free places go to the best shares that can be bought."""
    order = np.argsort(rank, kind="stable")
    stay = [i for i in order if ids[i] in held and rank[i] < keep][:size]
    new = [i for i in order if ids[i] not in held or rank[i] >= keep]
    new = [i for i in new if not locked[i] or ids[i] in held][:size - len(stay)]
    return np.array(stay + new)


def self_check():
    r, ids, no = np.arange(10), np.arange(10) + 100, np.zeros(10, bool)
    assert set(ids[book(r, ids, no, set(), 3, 3)]) == {100, 101, 102}
    assert set(ids[book(r, ids, no, {104, 109}, 3, 6)]) == {104, 100, 101}      # 104 is kept, 109 has fallen too far
    lock = no.copy()
    lock[0] = True
    assert set(ids[book(r, ids, lock, set(), 3, 3)]) == {101, 102, 103}         # a locked share cannot be bought
    assert set(ids[book(r, ids, lock, {100}, 3, 3)]) == {100, 101, 102}         # but it can stay


def guard(commit):
    for f in ("research/out/hold-20-sessions-20261231/study.py", "research/out/hold-20-sessions-20261231/build.py",
              "docs/audits/2026-12-31-hold-20-sessions-preregistration.md"):
        kept = subprocess.run(["git", "show", f"{commit}:{f}"], capture_output=True, cwd=ROOT).stdout.replace(b"\r\n", b"\n")
        if not kept or kept != open(os.path.join(ROOT, f), "rb").read().replace(b"\r\n", b"\n"):
            sys.exit(f"{f} is not in {commit} as it stands here; commit the rules first")


def main():
    self_check()
    real = "--real" in sys.argv
    if real:
        guard(sys.argv[sys.argv.index("--real") + 1])
    z = np.load(sys.argv[1], allow_pickle=True)
    j, s, X, locked, day, step = (z[k] for k in ("j", "s", "x", "locked", "day", "step"))
    y, y_raw, no_open, feats = z["y"].astype(float), z["y_raw"].astype(float), ~z["alive"], list(z["feats"])
    at = [np.where(j == k)[0] for k in range(len(day))]
    if not real:
        for k, a in enumerate(at):
            q = np.random.default_rng(k).permutation(a)
            y[a], y_raw[a] = y[q], y_raw[q]
        if "--plant" in sys.argv:
            extra = float(sys.argv[sys.argv.index("--plant") + 1]) / 50 * (np.nan_to_num(X[:, feats.index("ret_20d")], nan=.5) - .5)
            y, y_raw = y + extra, y_raw + extra
    label = np.concatenate([np.where(locked[a], np.nan, rankdata(y[a]) / len(a) - .5) for a in at])
    year = np.array([d[:4] for d in day])
    score = np.full(len(y), np.nan)
    for yr in sorted(set(year[year >= "2013"])):
        ks = np.where(year == yr)[0]
        k = np.isfinite(label) & (step[j] + H + 1 < step[ks[0]])         # every return it learns from had ended
        m = HistGradientBoostingRegressor(max_iter=120, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400,
                                          l2_regularization=10, random_state=0).fit(X[k], label[k])
        t = np.isin(j, ks)
        score[t] = m.predict(X[t])
    f = {n: np.nan_to_num(X[:, feats.index(n)], nan=.5) for n in ("mom_12_1", "volatility_20d")}
    arms = {"A top tenth": (score, .1, .1), "B top tenth, kept to 30%": (score, .1, .3), "top 50": (score, 50, 50),
            "momentum": (f["mom_12_1"], .1, .1), "calm": (-f["volatility_20d"], .1, .1)}
    rng = np.random.default_rng(1)
    arms.update({f"random {q}": (rng.random(len(y)), .1, .1) for q in range(10)})
    rows, held = [], {}
    for k in np.where(year >= "2013")[0]:
        a = at[k]
        n, lo, hi = len(a), *np.quantile(y[a], [.005, .995])
        mid = (y[a] >= lo) & (y[a] <= hi)
        row = {"day": day[k], "n": n, "market": y[a].mean(), "ic": np.corrcoef(rankdata(score[a]), rankdata(y[a]))[0, 1]}
        for name, (v, size, keep) in arms.items():
            size, keep = (round(size * n), round(keep * n)) if size < 1 else (size, keep)
            old = held.get((name, k % BOOKS), set())
            b = book(rankdata(-v[a], method="ordinal") - 1, s[a], locked[a], old, size, keep)
            own = set(s[a][b])
            turn = 1 - len(own & old) / len(own)
            held[name, k % BOOKS] = own
            g = y[a][b].mean()
            row.update({(name, "gross"): g - row["market"], (name, "net"): g - row["market"] - turn * COST, (name, "own"): g - turn * COST,
                        (name, "turn"): turn, (name, "raw"): y_raw[a][b].mean() - y_raw[a].mean() - turn * COST,
                        (name, "mid"): y[a][b][mid[b]].mean() - y[a][mid].mean() - turn * COST, (name, "halt"): no_open[a][b].mean(),
                        **{(name, c): g - row["market"] - turn * c / 100 for c in (.3, .5)}})
        rows.append(row)
    t = pd.DataFrame(rows).set_index("day")
    yr = t.index.str[:4]
    print("REAL RETURNS" if real else "SHUFFLED RETURNS (no result here)" + (" WITH A PLANTED PATTERN" if "--plant" in sys.argv else ""), f"| cost of one full change {COST:.3%} | figures are % per 20 sessions over the average liquid stock")
    p = {}
    for w, (a0, b0) in WINDOWS.items():
        g = t[(yr >= a0) & (yr <= b0)]
        ic = calibrated_nw(g.ic, BOOKS)
        print(f"\n{w}{' (decides)' if w == '2013-2020' else ' (reference only)'}: {len(g)} starts, {len(g) / BOOKS:.0f} separate periods, median {g.n.median():.0f} stocks; "
              f"average stock {g.market.mean():+.2%}; rank correlation {ic['mean']:+.4f} t {ic['t_nw']:+.2f}")
        print(f"  {'':<26}{'before':>8}{'net':>8}{'t':>7}{'p':>8}{'95% range':>18}{'halves':>16}{'own':>7}{'turn':>6}{'at .30':>8}{'at .50':>8}{'raw gap':>9}{'no 1%':>8}{'halt':>7}")
        names = [n for n in arms if not n.startswith("random")] + ["random"]
        for n in names:
            q = g[[c for c in g if isinstance(c, tuple) and c[0].startswith(n)]]
            v = {c: q[[k for k in q if k[1] == c]].mean(axis=1) * 100 for c in ("gross", "net", "own", "turn", "raw", "mid", "halt", .3, .5)}
            r = calibrated_nw(v["net"], BOOKS)
            wide = r["crit95"] * abs(r["mean"] / r["t_nw"])
            h1, h2 = v["net"].iloc[:len(g) // 2].mean(), v["net"].iloc[len(g) // 2:].mean()
            print(f"  {n:<26}{v['gross'].mean():+8.2f}{r['mean']:+8.2f}{r['t_nw']:+7.2f}{r['p_cal']:8.4f}{r['mean'] - wide:+9.2f} to {r['mean'] + wide:+5.2f}{h1:+8.2f}/{h2:+.2f}"
                  f"{v['own'].mean():+7.2f}{v['turn'].mean():6.0f}{v[.3].mean():+8.2f}{v[.5].mean():+8.2f}{v['raw'].mean():+9.2f}{v['mid'].mean():+8.2f}{v['halt'].mean():7.2f}")
            if w == "2013-2020" and n[0] in "AB":
                by = v["net"].groupby(g.index.str[:4]).mean()
                p[n] = (r, h1, h2, v["own"].mean(), (by > 0).mean(), wide)
    print("\nnet by year"), print((pd.DataFrame({n: t[(n, "net")].groupby(yr).mean() * 100 for n in list(arms)[:5]}).round(2)).to_string())
    print()
    for ok, (n, (r, h1, h2, own, good, wide)) in zip(holm([v[0]["p_cal"] for v in p.values()]), p.items()):
        passed = ok and r["mean"] > 0 and min(h1, h2) > 0 and own > 0 and good >= .6
        dead = r["mean"] <= 0 or r["mean"] + wide < EARLIER
        print(f"{n}: {'PASS' if passed else 'LEAD DEAD' if dead else 'NOT PROVEN'} | Holm {'yes' if ok else 'no'} | years above zero {good:.0%} | smallest gain this sample could prove about {wide:.2f}%")


if __name__ == "__main__":
    main()
