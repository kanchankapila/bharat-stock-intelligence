"""Would a replacement model have ranked stocks better than today's published score, on the same past days? Read-only, no database.
Rules: docs/audits/2026-12-30-replacement-model-preregistration.md

    python study.py <cache> --count             coverage, and how closely the stand-in copies the published score; no return is read
    python study.py <cache> [--plant 1.0]       returns shuffled among the day's stocks (the default); --plant adds a pattern only the new model can learn
    python study.py <cache> --real <commit>     the result; refuses unless <commit> holds this exact file

<cache> is the folder built by research/out/news-combinations-20261228/panel.py (prices, delivery, futures, options, insiders, results).
regimes.csv beside this file is a local export, not in the repository: SELECT DISTINCT generated_at::text g, regime
FROM unified_recommendations_history WHERE generated_at >= '2026-08-10'
"""
import os
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "news-combinations-20261228"), os.path.join(HERE, "..", "..", "..", "scripts"),
               os.path.join(HERE, "..", "..", "..", "src", "server")]
from measure_ml_mute_gate import blend  # noqa: E402
from panel import fwd, load  # noqa: E402
from stats import calibrated_nw, cost  # noqa: E402
from unified_ranker import REGIME_WEIGHTS  # noqa: E402

LIVE, TOP, MIN_NAMES, YEARS = "2026-08-10", 50, 100, ("2023", "2024", "2025", "2026")


def model():
    # the settings already used on 2026-12-28 (edge-diagnosis-20261228/deciles.py); nothing was tuned for this test
    return HistGradientBoostingRegressor(max_iter=120, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400,
                                         l2_regularization=10, random_state=0)


def published(cache, p):
    """Last list made after the close of session D and before 09:00 of the next session, filed under D: the score as published,
    and today's formula (confluence and technical, regime weights, ML muted) on the same stored parts."""
    r = pd.read_csv(cache + "/rank.csv", usecols=["symbol", "g", "unified_score", "confluence_score", "technical_score"]).dropna(subset=["unified_score"])
    g = pd.to_datetime(r.g, utc=True, format="ISO8601").dt.tz_convert("Asia/Kolkata")
    days = np.array(p.days)
    after = (g - pd.Timedelta(hours=16)).dt.strftime("%Y-%m-%d").values       # 16:00 opens a session's evening
    r["i"] = np.searchsorted(days, after, "right") - 1
    nxt = np.append(days, "2026-12-29")[r.i.values + 1]
    r = r[(g.dt.strftime("%Y-%m-%d %H:%M").values < np.char.add(nxt, " 09:00")) & r.symbol.isin(p.SI)]
    r = r.assign(g=g).sort_values("g").drop_duplicates(["symbol", "i"], keep="last")
    reg = pd.read_csv(os.path.join(HERE, "regimes.csv"))
    reg = dict(zip(pd.to_datetime(reg.g, utc=True, format="ISO8601"), reg.regime))
    r = r.rename(columns={"confluence_score": "conf", "technical_score": "tech"})
    r["now"] = np.nan
    for _, day in r.groupby("i"):
        w = REGIME_WEIGHTS.get(day.g.map(lambda t: reg.get(t.tz_convert("UTC"))).mode().iloc[0], REGIME_WEIGHTS["SIDEWAYS"])
        r.loc[day.index, "now"] = blend(day, w, False)
    out = {k: np.full(p.C.shape, np.nan, "float32") for k in ("unified_score", "now")}
    for k, a in out.items():
        a[r.symbol.map(p.SI).values, r.i.values] = r[k].values
    return out["unified_score"], out["now"]


class Data:
    def __init__(self, cache, real, plant):
        self.p = p = load(cache)
        self.score, self.now = published(cache, p)
        self.real, self.plant, self.x = real, plant, {}
        self.live = np.searchsorted(p.days, LIVE)
        self.lists = [i for i in range(self.live, p.D) if (np.isfinite(self.score[:, i]) & p.liq[:, i]).sum() >= MIN_NAMES]

    def names(self, i):
        return np.where(self.p.liq[:, i])[0]

    def inputs(self, i):
        if i not in self.x:
            m = self.names(i)
            self.x[i] = pd.DataFrame(np.column_stack([np.asarray(self.p.F[k][m, i]) for k in self.p.feats])).rank(pct=True).values.astype("float32")
        return self.x[i]

    def ret(self, i, h):
        """Open of the next session to the close h sessions after D; NaN where it could not be bought at that open."""
        z = fwd(self.p, h, i)
        if z is None:
            return None
        m = self.names(i)
        y = np.where(z[1][m], np.nan, z[0][m]).astype(float)
        if not self.real:
            ok = np.where(np.isfinite(y))[0]
            y[ok] = y[np.random.default_rng([i, h]).permutation(ok)]
            if self.plant:
                y = y - self.plant / 100 * (np.nan_to_num(self.inputs(i)[:, 0], nan=.5) - .5) * 2    # yesterday's fallers do better
        return y

    def fit(self, sessions, h):
        X, y = [], []
        for i in sessions:
            r = self.ret(i, h)
            k = np.isfinite(r)
            X.append(self.inputs(i)[k])
            y.append(rankdata(r[k]) / k.sum() - .5)
        return model().fit(np.vstack(X), np.concatenate(y))

    def stand_in(self, sessions):
        """Learns to copy today's formula from the same inputs. Never sees a return."""
        X, y = [], []
        for i in sessions:
            s = self.now[self.names(i), i]
            k = np.isfinite(s)
            X.append(self.inputs(i)[k])
            y.append(rankdata(s[k]) / k.sum() - .5)
        return model().fit(np.vstack(X), np.concatenate(y))


def grade(d, i, h, arms, past):
    """One row for session i: rank IC and top 50 (after costs on names that changed) of each arm, on identical stocks."""
    y, m = d.ret(i, h), d.names(i)
    ok = np.isfinite(y) & np.all([np.isfinite(a) for a in arms.values()], axis=0)
    if ok.sum() < MIN_NAMES:
        return None
    row = {"i": i, "n": ok.sum(), "market": y[ok].mean()}
    for k, a in arms.items():
        row["ic_" + k] = np.corrcoef(rankdata(a[ok]), rankdata(y[ok]))[0, 1]
        top = m[ok][np.argsort(-a[ok], kind="stable")[:TOP]]
        low = np.argsort(a[ok], kind="stable")[:ok.sum() // 5]
        old = past.get((k, i - h))
        row["turn_" + k] = 1 - len(set(top) & old) / TOP if old is not None else np.nan
        c = row["turn_" + k] * float(np.median(cost(d.p.adt[top, i])))    # cost() is a fraction, not bps
        own = y[ok][np.isin(m[ok], top)].mean()
        row["gross_" + k], row["net_" + k], row["own_" + k] = own - row["market"], own - row["market"] - c, own - c
        row["low_" + k] = y[ok][low].mean() - row["market"]
        past[(k, i)] = set(top)
    return row


def line(name, x, step, h, unit=100, bar=.025):
    x = pd.Series(x).dropna()
    r = calibrated_nw(x, max(1, h // step))
    a, b = x.iloc[:len(x) // 2].mean(), x.iloc[len(x) // 2:].mean()
    good = r["mean"] > 0 and r["p_cal"] < bar and a > 0 and b > 0
    print(f"  {name:<46}{r['mean'] * unit:+8.3f}  t {r['t_nw']:+5.2f}  p {r['p_cal']:.4f}  halves {a * unit:+.3f} / {b * unit:+.3f}  {'PASS' if good else 'fail'}")
    return good


def arms_of(t):
    return [c[3:] for c in t if c.startswith("ic_")]


def report(title, rows, step, h):
    t = pd.DataFrame(rows)
    print(f"\n{title}: {len(t)} sessions, {len(t) * step / h:.0f} independent periods, median {t.n.median():.0f} stocks, "
          f"{d.p.days[t.i.iloc[0]]} to {d.p.days[t.i.iloc[-1]]}")
    for k, w in (("old", "today's score"), ("now", "today's formula"), ("copy", "stand-in"), ("new", "replacement"), ("calm", "calm stocks (reference)")):
        if "ic_" + k not in t:
            continue
        print(f"  {w:<24} IC {t['ic_' + k].mean():+.3f}  top 50 over the average stock: before costs {t['gross_' + k].mean() * 100:+.2f}%, after {t['net_' + k].mean() * 100:+.2f}%"
              f"  own return after costs {t['own_' + k].mean() * 100:+.2f}%  replaced {t['turn_' + k].mean():.0%}  worst fifth {t['low_' + k].mean() * 100:+.2f}%")
    print(f"  the average stock itself {t.market.mean() * 100:+.2f}%")
    if "new" not in arms_of(t):
        return None
    a = line("BETTER ORDER   IC, new minus old", t.ic_new - t.ic_old, step, h, 1)
    line("(reference) top 50 after costs, new minus old", t.net_new - t.net_old, step, h)
    c = line("WORTH BUYING   new top 50 after costs over average", t.net_new, step, h) & (t.own_new.mean() > 0)
    line("(reference) IC, new minus calm stocks", t.ic_new - t.ic_calm, step, h, 1)
    y = [d.p.days[i][:4] for i in t.i]
    print("  by year, IC old / new:", "  ".join(f"{k} {g.ic_old.mean():+.3f}/{g.ic_new.mean():+.3f}" for k, g in t.groupby(y)),
          "\n  by year, top 50 after costs old / new:", "  ".join(f"{k} {g.net_old.mean() * 100:+.2f}/{g.net_new.mean() * 100:+.2f}" for k, g in t.groupby(y)))
    return a, c, (t.ic_new - t.ic_old).mean() > 0


def closeness(d):
    """The stand-in is trained on the first half of the lists and must copy the second half. Returns it for the check on returns."""
    half = len(d.lists) // 2
    g, r, later = d.stand_in(d.lists[:half]), [], d.lists[half + 5:]
    for i in later:
        s, u = d.now[d.names(i), i], d.score[d.names(i), i]
        k = np.isfinite(s) & np.isfinite(u)
        a, b, u = g.predict(d.inputs(i)[k]), s[k], u[k]
        top = lambda v: set(np.argsort(-v)[:TOP])  # noqa: E731
        r.append((np.corrcoef(rankdata(a), rankdata(b))[0, 1], len(top(a) & top(b)) / TOP, np.corrcoef(rankdata(b), rankdata(u))[0, 1]))
    return g, later, np.median(r, axis=0)


if __name__ == "__main__":
    args = sys.argv[1:]
    real = "--real" in args
    if real:
        rel = subprocess.run(["git", "ls-files", "--full-name", __file__], capture_output=True, text=True, cwd=HERE).stdout.strip() \
            or "research/out/replacement-model-20261230/study.py"
        kept = subprocess.run(["git", "show", f"{args[args.index('--real') + 1]}:{rel}"], capture_output=True, cwd=HERE).stdout
        if kept.replace(b"\r\n", b"\n") != open(__file__, "rb").read().replace(b"\r\n", b"\n"):
            sys.exit("refused: that commit does not hold this exact file")
    plant = float(args[args.index("--plant") + 1]) if "--plant" in args else 0.0
    d = Data(args[0], real, plant)
    half_copy, later, (near, share, same) = closeness(d)
    print(f"{len(d.lists)} published lists, {d.p.days[d.lists[0]]} to {d.p.days[d.lists[-1]]}; on the later {len(later)}: stand-in against today's formula "
          f"{near:.2f} in rank, {share:.0%} of the top 50; today's formula against the published score {same:.2f} in rank")
    if "--count" in args:
        sys.exit()
    print("REAL RETURNS" if real else f"SHUFFLED RETURNS, planted {plant}%")
    calm = d.p.feats.index("volatility_20d")

    def run(sessions, h, **arms):
        past, rows = {}, []
        for i in sessions:
            X = d.inputs(i)
            rows.append(grade(d, i, h, {**{k: f(i, X) for k, f in arms.items()}, "calm": -X[:, calm]}, past))
        return [r for r in rows if r]

    def as_published(i, X):
        return d.score[d.names(i), i]

    def formula(i, X):
        return d.now[d.names(i), i]

    # Test 1: the score really published, against a model that stopped learning before the first published list
    g = d.fit(range(255, d.live - 6, 5), 5)
    graded = [i for i in d.lists if fwd(d.p, 5, i)]
    one = report("TEST 1, the score as published, 5 sessions", run(graded, 5, old=as_published, now=formula, new=lambda i, X: g.predict(X)), 1, 5)
    report("CHECK, what the stand-in loses (lists it was not fitted on)", run([i for i in graded if i in later], 5, old=as_published, now=formula,
           copy=lambda i, X: half_copy.predict(X)), 1, 5)
    # Test 2 and 3: the stand-in, against a model refitted each January on earlier years only
    copy, results = d.stand_in(d.lists), {}
    for h in (5, 20):
        steps = [i for i in range(255, d.live - h - 1, h)]
        fits = {y: d.fit([i for i in range(255, np.searchsorted(d.p.days, y + "-01-01") - h - 1, 5)], h) for y in YEARS}
        results[h] = report(f"TEST {2 if h == 5 else 3}, stand-in for today's formula, {h} sessions", run([i for i in steps if d.p.days[i][:4] in YEARS], h,
                            old=lambda i, X: copy.predict(X), new=lambda i, X: fits[d.p.days[i][:4]].predict(X)), h, h)
    ok = [results[5][0], results[5][1], one[2], near >= .6]
    print(f"\nVERDICT better order: {ok[0]}; worth buying: {ok[1]}; Test 1 agrees in direction: {ok[2]}; stand-in close enough (0.60): {ok[3]}"
          f"  ->  {'PROPOSE A LIVE TRIAL' if all(ok) else 'NO REPLACEMENT'}")
