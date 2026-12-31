"""Does the replacement model rank better than the published score on lists made after it was frozen? No database, no job.
Rules: docs/audits/2026-12-31-replacement-model-forward-preregistration.md

    python forward.py --freeze <cache>          fit once and save the model here (model.pkl stays on this machine); prints its fingerprint
    python forward.py --panel <cache>           build the input panel from fresh pulls (see the rules for the pull command)
    python forward.py --grade <cache> [--start 2026-08-10]     returns shuffled among the day's stocks: checks the code, says nothing
    python forward.py --grade <cache> --real    the result; refuses before 150 graded sessions, or if the model file changed
"""
import hashlib
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "replacement-model-20261230"))
import study  # noqa: E402
from panel import build, fwd, load  # noqa: E402
from stats import calibrated_nw  # noqa: E402

START, SESSIONS, H, BAR = "2026-12-31", 150, 5, .025
MODEL = os.path.join(HERE, "model.pkl")
SHA = open(os.path.join(HERE, "model.sha256")).read().split()[0] if os.path.exists(os.path.join(HERE, "model.sha256")) else None


def data(cache, real):
    d = object.__new__(study.Data)      # the study's inputs, returns and fit, without its 2026 list handling
    d.p, d.real, d.plant, d.x = load(cache), real, 0.0, {}
    return d


def published(r, p):
    """Score and Buy flag of the last list made from 16:00 on session D to 09:00 on the next session, filed under D."""
    g = pd.to_datetime(r.g, utc=True, format="ISO8601").dt.tz_convert("Asia/Kolkata")
    days = np.array(p.days)
    i = np.searchsorted(days, (g - pd.Timedelta(hours=16)).dt.strftime("%Y-%m-%d").values, "right") - 1
    ok = (i >= 0) & (i < len(days) - 1)     # the last session has no next session yet
    r, g, i = r[ok], g[ok], i[ok]
    k = (g.dt.strftime("%Y-%m-%d %H:%M").values < np.char.add(days[i + 1].astype(str), " 09:00")) & r.symbol.isin(p.SI).values
    r = r[k].assign(i=i[k], t=g[k]).sort_values("t").drop_duplicates(["symbol", "i"], keep="last")
    score, buy = np.full(p.C.shape, np.nan, "float32"), np.zeros(p.C.shape, bool)
    s = r.symbol.map(p.SI).values
    score[s, r.i.values] = r.unified_score.values
    buy[s, r.i.values] = r.classification.isin(["Buy", "Strong Buy"]).values
    return score, buy


def verdict(diff):
    """The one deciding line: rank IC of the frozen model minus that of the published score, per session."""
    x = pd.Series(diff).dropna()
    r, a, b = calibrated_nw(x, H), x.iloc[:len(x) // 2].mean(), x.iloc[len(x) // 2:].mean()
    return {"mean": r["mean"], "t": r["t_nw"], "p": r["p_cal"], "halves": (a, b), "pass": bool(r["mean"] > 0 and r["p_cal"] < BAR and a > 0 and b > 0)}


def grade(cache, real, start):
    d = data(cache, real)
    model = pickle.load(open(MODEL, "rb"))
    r = pd.read_csv(cache + "/rank.csv", usecols=["symbol", "g", "unified_score", "classification"]).dropna(subset=["unified_score"])
    score, buy = published(r, d.p)
    calm, rows, past = d.p.feats.index("volatility_20d"), [], {}
    for i in range(np.searchsorted(d.p.days, start), d.p.D):
        if len(rows) == SESSIONS or fwd(d.p, H, i) is None:
            break
        X, m = d.inputs(i), d.names(i)
        new = model.predict(X)
        row = study.grade(d, i, H, {"old": score[m, i], "new": new, "calm": -X[:, calm]}, past)
        if row:
            y, k = d.ret(i, H), buy[m, i]
            weak = new <= np.quantile(new, .2)
            row["buys_weak"], row["buys_rest"] = (np.nanmean(y[k & w]) if (k & w & np.isfinite(y)).any() else np.nan for w in (weak, ~weak))
            rows.append(row)
    return d, pd.DataFrame(rows)


if __name__ == "__main__":
    a = sys.argv[1:]
    cache = a[1]
    if a[0] == "--freeze":
        if os.path.exists(MODEL):
            sys.exit("refused: a frozen model is already here")
        d = data(cache, True)
        steps = [i for i in range(255, d.p.D, 5) if fwd(d.p, H, i)]
        pickle.dump(d.fit(steps, H), open(MODEL, "wb"))
        sha = hashlib.sha256(open(MODEL, "rb").read()).hexdigest()
        open(os.path.join(HERE, "model.sha256"), "w", newline="\n").write(sha + "  model.pkl\n")
        print(f"{len(steps)} sessions, {d.p.days[steps[0]]} to {d.p.days[steps[-1]]}, last return ends {d.p.days[steps[-1] + H]}; {len(d.p.feats)} inputs; {sha}")
    elif a[0] == "--panel":
        px = pd.read_csv(cache + "/px.csv")
        n = px.date.value_counts()
        last = n[n > 600].index.max()
        px[px.date == last].to_csv(cache + "/today.csv", index=False)
        build(cache, last)
    else:
        real = "--real" in a
        if hashlib.sha256(open(MODEL, "rb").read()).hexdigest() != SHA:
            sys.exit("refused: the model file is not the frozen one")
        if real and "--start" in a:
            sys.exit("refused: the start date is fixed")
        d, t = grade(cache, real, START if "--start" not in a else a[a.index("--start") + 1])
        if real and len(t) < SESSIONS:
            sys.exit(f"refused: {len(t)} of {SESSIONS} sessions can be graded")
        print("REAL RETURNS" if real else "SHUFFLED RETURNS, code check only",
              f"{len(t)} sessions, {d.p.days[t.i.iloc[0]]} to {d.p.days[t.i.iloc[-1]]}, median {t.n.median():.0f} stocks")
        for k, w in (("old", "published score"), ("new", "frozen model"), ("calm", "calm stocks")):
            print(f"  {w:<16} IC {t['ic_' + k].mean():+.3f}  top 50 after costs over the average stock {t['net_' + k].mean() * 100:+.2f}%  worst fifth {t['low_' + k].mean() * 100:+.2f}%")
        print(f"  (reference) published Buys: in the model's worst fifth {t.buys_weak.mean() * 100:+.2f}%, the others {t.buys_rest.mean() * 100:+.2f}%, the average stock {t.market.mean() * 100:+.2f}%")
        v = verdict(t.ic_new - t.ic_old)
        print(f"DECIDES: IC, model minus published {v['mean']:+.3f}  t {v['t']:+.2f}  p {v['p']:.4f}  halves {v['halves'][0]:+.3f} / {v['halves'][1]:+.3f}  ->  {'RANKS BETTER LIVE' if v['pass'] else 'NOT SHOWN'}")
