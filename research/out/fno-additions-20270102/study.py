"""Does a share move in a usable way after it joins the F&O list, or after it goes ex-rights? Read-only.
Rules: docs/audits/2027-01-02-fno-additions-preregistration.md
    python study.py <folder> --counts          events, dates, liquidity; no return after any event is computed
    python study.py <folder> [--plant 2]       similar stocks in place of the real ones (default); --plant takes that many % off them
    python study.py <folder> --real <commit>   the result; refuses unless <commit> holds these exact files
<folder> holds px.npz (prep.py), px.npz.alias.csv and actions.json (fetch_actions.py)."""
import csv, glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
from scipy import stats
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
HERE, RULES = "research/out/fno-additions-20270102", "docs/audits/2027-01-02-fno-additions-preregistration.md"
ARCHIVE = "C:/Users/amitk/nse-bhav-archive/fo/*.csv"
HOLD, NEAR, COST, GAP, HALF, SMALL, DRAWS, PAST = 20, 20, 0.50, 60, "2019-01-01", 0.30, 1000, 130
real, counts = "--real" in sys.argv, "--counts" in sys.argv
plant = float(sys.argv[sys.argv.index("--plant") + 1]) if "--plant" in sys.argv else 0.0
T = sys.argv[1]
if real:
    for f in [f"{HERE}/{x}" for x in ("study.py", "prep.py", "fetch_actions.py")] + [RULES]:
        kept = subprocess.run(["git", "show", f"{sys.argv[sys.argv.index('--real') + 1]}:{f}"], capture_output=True).stdout.replace(b"\r\n", b"\n")
        if not kept or kept != open(f, "rb").read().replace(b"\r\n", b"\n"):
            sys.exit(f"{f} is not in that commit as it stands here; commit the rules first")
z = np.load(T + "/px.npz")
D, N = pd.DatetimeIndex(z["D"]), z["names"]
o, c, R, L, LO, adv, locked = (z[k] for k in ("o", "c", "R", "L", "LO", "adv", "locked"))
n, col = len(D), {s: j for j, s in enumerate(N)}
al = pd.read_csv(T + "/px.npz.alias.csv").set_index("old").cur
has = ~np.isnan(R)
EL = (adv >= 5e7) & (c >= 15) & has & (np.cumsum(has, axis=0) >= 60)
with np.errstate(all="ignore"):
    seam = (R > np.log(1.6)) | (R < np.log(.6))
S = np.cumsum(np.vstack([np.zeros(len(N)), seam]), axis=0)


def names_of(f):
    with open(f, encoding="latin-1", newline="") as h:
        r = csv.reader(h); next(r)
        return pd.Timestamp(os.path.basename(f)[:10]), {al.get(x[0].strip(), x[0].strip()) for x in r if x}


# an event is (test, stock, d): d is the last session whose evening data the buyer has, the purchase is at the open of d + 1
ev = []
with ThreadPoolExecutor(4) as ex:
    fo = [x for x in ex.map(names_of, sorted(glob.glob(ARCHIVE))) if x[0] in D]
last, member = {}, {}
for k, (day, names) in enumerate(fo):
    d = D.get_loc(day); member[d] = names
    for s in names & col.keys():
        if k >= GAP and (s not in last or k - last[s] > GAP):
            ev.append(("F joins F&O", s, d))
        last[s] = k
gone = [("leaves F&O", s, D.get_loc(fo[k][0])) for s, k in last.items() if k + GAP < len(fo)]
a = pd.DataFrame(json.load(open(T + "/actions.json")))
a["ex"] = pd.to_datetime(a.exDate, format="%d-%b-%Y", errors="coerce")
a["s"] = a.symbol.map(lambda x: al.get(x, x))
a = a.dropna(subset=["ex"]).drop_duplicates(["s", "ex"])
for x in a[a.subject.str.lower().str.contains("rights") & a.s.isin(col)].itertuples():
    d = D.searchsorted(x.ex)
    if 0 < d < n and D[d] == x.ex:
        ev.append(("R goes ex-rights", x.s, d))
E = pd.DataFrame(ev, columns=["test", "s", "d"])
E["j"] = E.s.map(col)
E["ok"] = [EL[d, j] and d >= PAST and d + 1 + HOLD < n for d, j in zip(E.d, E.j)]
E = E[E.ok]
MIN = {"F": 3, "R": 1}                      # events a month needs to count as one observation
E["m"] = D[np.minimum(E.d + 1, n - 1)].to_period("M")
if counts:
    print("sessions", n, D[0].date(), D[-1].date(), "| futures files", len(fo))
    for k, g in E.groupby("test"):
        w = g.groupby("m").size()
        print(f"{k}: {len(g)} events, {len(w)} months, {(w >= MIN[k[0]]).sum()} months count ({(w[w >= MIN[k[0]]].index < pd.Period(HALF, 'M')).sum()} before 2019) | middle traded value Rs {np.median([adv[d, j] for d, j in zip(g.d, g.j)]) / 1e7:.0f} crore | by year", g.groupby(D[g.d].year).size().to_dict())
    print("F dates:", {str(D[d].date()): k for d, k in E[E.test.str[0] == "F"].groupby("d").size().items()})
    print("R names:", " ".join(E[E.test.str[0] == "R"].s))
    for t, s, d, j in zip(E.test, E.s, E.d, E.j):    # events the price code will leave out, and why
        b = d + 1 + HOLD
        if S[b + 1, j] != S[d + 1, j]:
            q = [i for i in range(d + 1, b + 1) if seam[i, j]][0]
            print("  left out, price break:", t, s, D[q].date(), f"{np.expm1(R[q, j]) * 100:+.0f}% close to close, {np.expm1(R[q, j] - np.log(c[q, j] / o[q, j])) * 100:+.0f}% at the open")
        elif np.isnan(o[d + 1, j]) or locked[d + 1, j]:
            print("  left out, no purchase possible at the open:", t, s, D[d + 1].date())
    sys.exit()

LOG = np.log(np.maximum(adv, 1))
CACHE = {}
busy = {}
for t, d, j in zip(E.test, E.d, E.j):
    for q in range(d - HOLD, d + HOLD + 1):
        busy.setdefault(q, set()).add(j)           # a stock with an event of its own nearby is not a control


def day(d, at, hold, shift):
    """For one decision day d: features known on the evening of session at, and returns (open d+1+shift to open +hold, %) of all stocks that could be controls."""
    if (d, at, hold, shift) not in CACHE:
        x, b = d + 1 + shift, d + 1 + shift + hold
        with np.errstate(all="ignore"):
            r = np.expm1(np.where(np.isnan(o[b]), L[b - 1], LO[b]) - LO[x]) * 100
        r = np.where(~np.isnan(o[x]) & ~locked[x] & (S[b + 1] == S[x]), r, np.nan)   # no purchase on a day locked at one price
        f = np.array([L[at] - L[at - 5], L[at] - L[max(at - 126, 0)], np.nanstd(R[at - 19:at + 1], axis=0), LOG[at]])
        ok = EL[d] & np.isfinite(r)
        f = (f - np.nanmean(f[:, ok], 1)[:, None]) / np.nanstd(f[:, ok], 1)[:, None]
        pool = np.array([j for j in np.where(ok)[0] if j not in busy.get(d, ())])
        CACHE[d, at, hold, shift] = r, f, pool, r[ok].mean()
    return CACHE[d, at, hold, shift]


def at(k, d, shift=0):
    """Evening the similar stocks are chosen on. Ex-rights: the evening before, because the exchange's previous close still holds the rights on the ex-date. A window before the event: its own start."""
    return d + shift if shift < 0 else d - 1 if k[0] == "R" else d


def one(d, at, j, hold, shift):
    """Return less the NEAR most similar stocks, less the average eligible stock, own return, and the similar stocks themselves."""
    r, f, pool, avg = day(d, at, hold, shift)
    p = pool[pool != j]
    k = p[np.argsort(((f[:, p] - f[:, [j]]) ** 2).sum(0))[:NEAR]]
    return np.clip(r[j], -40, 60) - np.clip(r[k], -40, 60).mean(), r[j] - avg, r[j], r[j] - r[k].mean(), k


def table(e, hold=HOLD, shift=0):
    rows = []
    for t, d, j in zip(e.test, e.d, e.j):
        if d + 1 + shift + hold >= n or d + shift < PAST - 30:
            continue
        m, v, own, raw, k = one(d, at(t, d, shift), j, hold, shift)
        if np.isfinite(own):
            rows.append((t, N[j], j, d, D[d + 1 + shift].to_period("M"), m, v, own, raw, adv[d, j], k))
    return pd.DataFrame(rows, columns=["test", "s", "j", "d", "m", "x", "avg", "own", "raw", "adv", "k"])


def months(w, c="x", least=1):
    g = w.groupby("m")[c]
    return g.mean()[g.size() >= least]


def t(v):
    return v.mean() / v.std(ddof=1) * np.sqrt(len(v)) if len(v) > 2 else np.nan


def show(label, w, least):
    if len(w) < 3:
        return print(f"  {label:<44} too few")
    v, q, u = months(w, "x", least), months(w, "avg", least), months(w, "own", least)
    print(f"  {label:<44}{len(w):4d} ev {len(v):3d} mo | less similar {v.mean():+6.2f}% t {t(v):+5.2f} | less average {q.mean():+6.2f}% t {t(q):+5.2f} | own {u.mean():+6.2f}% | middle event {w.x.median():+5.2f}%, below similar {(w.x < 0).mean():.0%}")


rng = np.random.default_rng(0)
Z = {k: table(g) for k, g in E.groupby("test")}
fake = {}                                          # the same dates, a similar stock in place of the real one
for k, w in Z.items():
    fake[k] = [[one(d, at(k, d), q, HOLD, 0)[:4] for q in ks] for d, ks in zip(w.d, w.k)]
draw = lambda k: Z[k].assign(**dict(zip(("x", "avg", "own", "raw"), np.array([f[i] for f, i in zip(fake[k], rng.integers(0, NEAR, len(fake[k])))]).T)))
if not real:
    Z = {k: draw(k) for k in Z}
    for w in Z.values():
        w[["x", "avg", "own", "raw"]] -= plant
print("REAL RETURNS" if real else f"SIMILAR STOCKS IN PLACE OF THE REAL ONES (no result here), planted fall {plant}%", "| open to open,", HOLD, "sessions, before costs; one observation a month")
V = {k: months(w, "x", MIN[k[0]]) for k, w in Z.items()}
p = {k: 2 * stats.t.sf(abs(t(v)), len(v) - 1) for k, v in V.items()}
top, holm = 0, {}
for i, k in enumerate(sorted(p, key=p.get)):
    top = max(top, min(1, p[k] * (len(p) - i))); holm[k] = top
print("\nDECIDES")
for k, v in V.items():
    w, least = Z[k], MIN[k[0]]
    show(k, w, least)
    sign, half = np.sign(v.mean()), pd.Period(HALF, "M")
    h1, h2, q = v[v.index < half], v[v.index >= half], months(w, "avg", least)
    dr = [months(draw(k), "x", least) for _ in range(DRAWS)]
    sims, false = np.array([x.mean() for x in dr]), np.mean([abs(t(x)) > 1.96 for x in dr])
    lucky = (sims * sign >= v.mean() * sign).mean()
    good = holm[k] < .05 and np.sign(h1.mean()) == sign == np.sign(h2.mean()) and np.sign(q.mean()) == sign and lucky <= .025
    verdict = ("LOW-DATA" if len(v) < 20 else "VOID" if abs(sims.mean()) > .4 else "FAIL" if not good else
               ("PASS (avoid)" if v.mean() <= -SMALL else "FALLS, TOO LITTLE TO MATTER") if sign < 0 else "PASS (buy)" if t(v - COST) >= 1.96 else "RISES, DOES NOT PAY")
    se, raw = v.std(ddof=1) / np.sqrt(len(v)), months(w, "raw", least)
    print(f"      to 2018 {h1.mean():+.2f}% ({len(h1)} mo) / from 2019 {h2.mean():+.2f}% ({len(h2)} mo), p {p[k]:.4f}, after Holm {holm[k]:.4f}, after {COST}% cost {v.mean() - COST:+.2f}% (t {t(v - COST):+.2f}), after 0.3% {v.mean() - .3:+.2f}%, returns not limited {raw.mean():+.2f}% (t {t(raw):+.2f}), 95% range {v.mean() - 1.96 * se:+.2f} to {v.mean() + 1.96 * se:+.2f}%")
    print(f"      random draws of similar stocks: average {sims.mean():+.2f}%, spread {sims.std():.2f}%, as good in {lucky:.1%}, |t| over 1.96 in {false:.1%}; smallest effect with t 2.4: {2.4 * se:.1f}%  -> {verdict}")
print("\nREFERENCE ONLY, cannot pass")
G = pd.DataFrame(gone, columns=["test", "s", "d"]); G["j"] = G.s.map(col)
G = G[[d >= PAST and EL[d, j] for d, j in zip(G.d, G.j)]]
if not real:                                       # every line below runs on stand-ins first
    swap = lambda e: e.assign(j=[rng.choice(one(d, at(k, d), j, 1, 0)[4]) if d + 2 < n else j for k, d, j in zip(e.test, e.d, e.j)])
    E, G = swap(E), swap(G)
for k, g in E.groupby("test"):
    print(k); least = MIN[k[0]]; w = Z[k]
    for m in (1, 5, 10, 40, 60):
        show(f"{m} sessions", table(g, m), least)
    if k[0] == "F":
        show("the 20 sessions before", table(g, HOLD, -HOLD - 1), least)
    show("sessions 21 to 40", table(g, HOLD, HOLD), least)
    show("Rs 50 crore a day or more", w[w.adv >= 5e8], 1)
    show("every month, however few events", w, 1)
    print("   by year", w.groupby(w.m.dt.year).x.mean().round(1).to_dict())
show("F without 29 November 2024", Z["F joins F&O"][D[Z["F joins F&O"].d] != "2024-11-29"], 3)
show("leaves F&O (after its last futures day)", table(G), 1)
