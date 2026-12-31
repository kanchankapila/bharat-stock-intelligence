"""Do shares fall when the six-month lock-in of a new listing ends and a large part of the company can be sold? Read-only.
Rules: docs/audits/2026-12-31-six-month-lockin-preregistration.md
    python study.py <shares.pkl> <events.csv> [--plant 2.5]    each listing replaced by a random liquid stock on the same day (the default);
                                                               --plant takes that many % off the large group, to show the test finds a fall when there is one
    python study.py <shares.pkl> <events.csv> --real <commit>  the result; refuses unless <commit> holds these exact files and rules
events.csv is written by events.py. Prices, eligible stocks and returns are the code of the 90-day test (research/out/edge-tests-20261229/run.py)."""
import hashlib
import os
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
os.chdir(ROOT)
LARGE, LENGTH, BAR, HALF = 10, 8, 2.24, "2024-12-01"      # % of the company; sessions; |t| needed; start of the second half
real, plant = "--real" in sys.argv, float(sys.argv[sys.argv.index("--plant") + 1]) if "--plant" in sys.argv else 0.0
if real:
    if hashlib.sha256(open(sys.argv[2], "rb").read()).hexdigest() not in open("docs/audits/2026-12-31-six-month-lockin-preregistration.md", encoding="utf-8").read():
        sys.exit("the events file is not the one named in the rules")
    for f in ("research/out/six-month-lockin-20261231/study.py", "research/out/six-month-lockin-20261231/events.py", "research/out/edge-tests-20261229/run.py",
              "docs/audits/2026-12-31-six-month-lockin-preregistration.md"):
        kept = subprocess.run(["git", "show", f"{sys.argv[sys.argv.index('--real') + 1]}:{f}"], capture_output=True).stdout.replace(b"\r\n", b"\n")
        if not kept or kept != open(f, "rb").read().replace(b"\r\n", b"\n"):
            sys.exit(f"{f} is not in that commit as it stands here; commit the rules first")
ev = pd.read_csv(sys.argv[2], parse_dates=["first", "start"]).dropna(subset=["pct"])

x = pd.read_pickle(sys.argv[1])
x = x[x.date.astype(str) >= "2021-08-01"][["symbol", "date", "o", "c", "pc", "val"]].rename(columns={"o": "open", "c": "close"})
x["date"] = pd.to_datetime(x.date.astype(str))
tmp = sys.argv[2] + ".prices.pkl"
x.to_pickle(tmp)
del x
sys.argv = [sys.argv[0], tmp]
env = {}
exec(open("research/out/edge-tests-20261229/run.py", encoding="utf-8").read().split("# new listings")[0], env)
os.remove(tmp)
D, EL, ret, col, n = (env[k] for k in ("D", "EL", "ret", "col", "n"))
rng = np.random.default_rng(0)


def event(z, shift=0, length=LENGTH, cost=0.0):
    """Return of each listing less the average eligible stock over the same sessions, open to open. shift is in sessions."""
    out = []
    for s, d, p in zip(z.symbol, z.start, z.pct):
        a = D.searchsorted(d) + shift
        if a < 1 or a + length + 1 >= n or s not in col:
            continue
        j, ok = col[s], EL[a - 1].copy()
        avg = np.nanmean(ret(a, a + length, ok))
        if not real:
            j = rng.choice(np.where(ok)[0])
        ok[j] = True
        out.append((s, D[a], p, ret(a, a + length, ok)[j] - avg - cost - (plant if p >= LARGE and not shift else 0)))
    return pd.DataFrame(out, columns=["symbol", "day", "pct", "r"]).dropna()


def t(z):
    """t of the average event, events of one calendar month counted as one group."""
    g = (z.r - z.r.mean()).groupby(z.day.dt.to_period("M")).sum()
    return z.r.mean() / (np.sqrt((g ** 2).sum() * len(g) / (len(g) - 1)) / len(z)) if len(g) > 2 else np.nan


def show(name, z):
    print(f"  {name:<52}{len(z):4d} events {z.day.dt.to_period('M').nunique():3d} months  {z.r.mean():+6.2f}%  t {t(z):+5.2f}  middle {z.r.median():+6.2f}%  below average {(z.r < 0).mean():.0%}")


print("REAL RETURNS" if real else f"RANDOM STOCKS IN PLACE OF THE LISTINGS (no result here), planted fall {plant}%", "| against the average liquid stock, open to open, before costs")
big, small = ev[ev.pct >= LARGE], ev[ev.pct < LARGE]
z, w = event(big), event(small)
print("\nDECIDES"), show(f"{LARGE}% or more of the company unlocks, 8 sessions", z)
h1, h2 = z[z.day < HALF], z[z.day >= HALF]
show(f"   before {HALF}", h1), show("   after", h2)
print("\nREFERENCE ONLY"), show(f"under {LARGE}% unlocks", w), show("20% or more unlocks", z[z.pct >= 20]), show("30% or more unlocks", z[z.pct >= 30])
show("Rs 50 crore a day or more", event(big[big.adt >= 5e8]))
show("only filings dated day 87 or later", z[z.symbol.isin(ev.symbol[ev.age >= 87])])
for k, name in ((-26, "same large group, 26 sessions earlier"), (-LENGTH, "same large group, the 8 sessions before"), (LENGTH, "same large group, the 8 sessions after"), (26, "same large group, 26 sessions later")):
    show(name, event(big, k))
show("buy when the 8 sessions end, hold 20, less 0.5%", event(big, LENGTH, 20, .5))
g = pd.concat([z.assign(k=1.0), w.assign(k=0.0)])
e = g.r - g.k.map({1.0: z.r.mean(), 0.0: w.r.mean()})
m = (e * (g.k / len(z) - (1 - g.k) / len(w))).groupby(g.day.dt.to_period("M")).sum()
print(f"  large less small: {z.r.mean() - w.r.mean():+.2f}%, t {(z.r.mean() - w.r.mean()) / np.sqrt((m ** 2).sum() * len(m) / (len(m) - 1)):+.2f}")
print("  by year", z.groupby(z.day.dt.year).r.agg(["size", "mean"]).round(2).to_dict("index"))
print("  rank correlation of the locked share with the return, listings with any locked", round(pd.concat([z, w]).query("pct > 0")[["pct", "r"]].corr("spearman").iloc[0, 1], 3))
if not real and not plant:
    q = [event(big) for _ in range(2000)]
    m, tt = np.array([v.r.mean() for v in q]), np.array([t(v) for v in q])
    print(f"  2000 random draws of the deciding line: average {m.mean():+.3f}%, spread {m.std():.2f}%; t at or below -{BAR} in {(tt <= -BAR).mean():.1%}, at or above +{BAR} in {(tt >= BAR).mean():.1%}")
T, se = t(z), abs(z.r.mean() / t(z))
ok = T <= -BAR and h1.r.mean() < 0 and h2.r.mean() < 0 and (z.r < 0).mean() >= .55 and z.r.mean() < w.r.mean()
print(f"\nVERDICT: {'PASS (avoid)' if ok else 'ROSE, a lead only' if T >= BAR else 'NO FALL OF THE 90-DAY SIZE' if z.r.mean() - 1.96 * se > -2.26 else 'NOT PROVEN'}"
      f" | 95% range {z.r.mean() - 1.96 * se:+.2f}% to {z.r.mean() + 1.96 * se:+.2f}% | large less small {z.r.mean() - w.r.mean():+.2f}% | smallest fall this sample could prove about {BAR * se:.1f}%")
