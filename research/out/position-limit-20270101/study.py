"""Does a share move in a usable way when its futures reach the exchange's position limit? Read-only.
Rules: docs/audits/2027-01-01-position-limit-preregistration.md
    python study.py <shares.pkl> <limits.csv> --counts           events, days and price breaks; no return after any event is computed
    python study.py <shares.pkl> <limits.csv> [--plant 1.5]      random futures stocks in place of the real ones (the default); --plant takes that many % off them
    python study.py <shares.pkl> <limits.csv> --real <commit>    the result; refuses unless <commit> holds these exact files and rules
limits.csv is written by fetch.py. Price preparation is the code of the 90-day lock-in test (research/out/edge-tests-20261229/run.py)."""
import hashlib
import os
import subprocess
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore", message="Mean of empty slice")
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
os.chdir(ROOT)
RULES, HERE = "docs/audits/2027-01-01-position-limit-preregistration.md", "research/out/position-limit-20270101"
LENGTH, QUIET, COST, NEAR, HALF, SMALL = 5, 10, 0.50, 5, "2019-01-01", 0.30   # sessions held; sessions without a ban before a new one counts; % a round trip; matched stocks; second half starts; smallest fall in % worth a warning
# moves the price code reads as a split but that were real trading: the stock opened within 11% of the last close and moved during the session.
# Checked one by one in the list --counts prints, before any result. ADANIENT 2015-06-03 also opened there but was a demerger, so it stays out.
CRASH = [("GTL", "2011-06-20"), ("GTLINFRA", "2011-06-20"), ("FINANTECH", "2013-08-01"), ("DHFL", "2018-09-21"), ("INFIBEAM", "2018-09-28"),
         ("JETAIRWAYS", "2019-06-18"), ("JETAIRWAYS", "2019-06-20"), ("YESBANK", "2020-03-06")]
real, counts = "--real" in sys.argv, "--counts" in sys.argv
plant = float(sys.argv[sys.argv.index("--plant") + 1]) if "--plant" in sys.argv else 0.0
shares, limits = sys.argv[1:3]
if real:
    if hashlib.sha256(open(limits, "rb").read()).hexdigest() not in open(RULES, encoding="utf-8").read():
        sys.exit("the limits file is not the one named in the rules")
    for f in (HERE + "/study.py", HERE + "/fetch.py", "research/out/edge-tests-20261229/run.py", RULES):
        kept = subprocess.run(["git", "show", f"{sys.argv[sys.argv.index('--real') + 1]}:{f}"], capture_output=True).stdout.replace(b"\r\n", b"\n")
        if not kept or kept != open(f, "rb").read().replace(b"\r\n", b"\n"):
            sys.exit(f"{f} is not in that commit as it stands here; commit the rules first")

lim = pd.read_csv(limits, parse_dates=["date", "inside"])
lim = lim[lim.date == lim.inside]                  # one file of 2012 holds the next session's figures
head = open("research/out/edge-tests-20261229/run.py", encoding="utf-8").read().split("# new listings")[0]
pre, post = head.split("# prices:")
env = {}
exec(pre, env)
al = env["sql"]("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) "
                "WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol").drop_duplicates("old").set_index("old").cur
lim["name"] = lim.symbol.map(al).fillna(lim.symbol)
keep = set(lim.name) | set(al.index[al.isin(set(lim.name))])
x = pd.read_pickle(shares)[["symbol", "date", "o", "c", "pc", "val"]].rename(columns={"o": "open", "c": "close"})
x = x[x.symbol.isin(keep)]
x["symbol"], x["date"] = x.symbol.astype(str), pd.to_datetime(x.date.astype(str))
tmp = f"{limits}.{os.getpid()}.pkl"
x.to_pickle(tmp)
del x
sys.argv = [sys.argv[0], tmp]
exec("# prices:" + post, env)
os.remove(tmp)
D, EL, col, n, R, L, LO, o, seam, adv, names, F = (env[k] for k in ("D", "EL", "col", "n", "R", "L", "LO", "o", "seam", "adv", "names", "F"))
breaks = [(D[i], names[j], float(np.expm1(R[i, j]) * 100)) for i, j in zip(*np.where(seam))]
for s, d in CRASH:
    seam[D.get_loc(pd.Timestamp(d)), col[s]] = False

lim = lim[lim.date.isin(D) & lim.name.isin(names)].drop_duplicates(["date", "name"])
lim["use"] = lim.fut.fillna(lim.oi) / lim.limit
M = lambda c: lim.pivot(index="date", columns="name", values=c).reindex(columns=names).reindex(D).astype("float32")
use, ban = M("use"), M("ban")
missing = use.isna().all(axis=1).values            # sessions without a file: carry the day before, two sessions at most
use[missing], ban[missing] = use.ffill(limit=2)[missing], ban.ffill(limit=2)[missing]
use, ban = use.values, ban.values
FO = ~np.isnan(use)                                # the stock has futures
OK = EL & FO


def window(length):
    """Return in %, open of session a to open of session a + length, for every a and stock."""
    out = np.full(o.shape, np.nan)
    S = np.cumsum(np.vstack([np.zeros(o.shape[1]), seam]), axis=0)
    for a in range(1, n - length):
        b = a + length
        r = np.expm1(np.where(np.isnan(o[b]), L[b - 1], LO[b]) - LO[a]) * 100
        out[a] = np.where(~np.isnan(o[a]) & (S[b + 1] == S[a]), r, np.nan)
    return out


# events: day is the session whose evening file shows it, so the first possible purchase is the next open
quiet = np.array([FO[max(0, d - QUIET):d].all(0) & (np.nan_to_num(ban[max(0, d - QUIET):d]) == 0).all(0) if d >= QUIET else np.zeros(len(names), bool) for d in range(n)])
start = (ban == 1) & quiet & OK
end = np.zeros_like(start)
end[1:] = (ban[1:] == 0) & (ban[:-1] == 1) & OK[1:]
last = np.full(len(names), -99)
for d in range(n):                                 # one end per stock in any LENGTH sessions, so that its windows do not overlap
    hit = end[d] & (d - last > LENGTH)
    end[d] = hit
    last[hit] = d
high = np.zeros_like(start)
for d in range(QUIET, n, LENGTH):                  # every LENGTH sessions: the tenth of stocks nearest their limit, none of them banned
    i = np.where(OK[d] & (ban[d] == 0))[0]
    if len(i) >= 60:
        high[d, i[np.argsort(-use[d, i])[:len(i) // 10]]] = True
TESTS = [("T1 ban starts", start), ("T2 ban ends", end), ("T3 nearest the limit, not banned", high)]

if counts:
    print("sessions", n, str(D[0].date()), "to", str(D[-1].date()), "| sessions without a file", int(missing.sum()), "| futures stocks a day, by year", pd.Series(OK.sum(1), D).groupby(D.year).median().astype(int).to_dict())
    print("names in the limit files without prices:", sorted(set(pd.read_csv(limits).symbol.map(lambda s: al.get(s, s))) - set(names)))
    for k, e in TESTS:
        d, _ = np.where(e)
        print(f"{k}: {len(d)} events, {len(set(d))} days, {D[d].to_period('M').nunique()} months, by year", pd.Series(D[d].year).value_counts().sort_index().to_dict())
    runs = []
    for d, j in zip(*np.where(start)):
        e = d
        while e < n and ban[e, j] == 1:
            e += 1
        runs.append(e - d)
    print("sessions a ban lasts:", pd.Series(runs).describe(percentiles=[.1, .25, .5, .75, .9]).round(1).to_dict())
    print("limit in use of the nearest tenth, %:", pd.Series(use[high] * 100).describe().round(1).to_dict())
    print("price breaks left after splits and bonuses, while the stock had futures:")
    for d, s, r in breaks:
        i = D.get_loc(d)
        if FO[max(0, i - 15):i + 1, col[s]].any():
            print("  ", d.date(), s, f"{r:+.1f}% close to close, from open {np.expm1(R[i, col[s]] - (LO[i, col[s]] - L[i - 1, col[s]])) * 100:+.1f}%")
    sys.exit()

rng = np.random.default_rng(0)
W = {LENGTH: window(LENGTH)}
with np.errstate(all="ignore"):
    back = lambda k: np.vstack([np.full((k, len(names)), np.nan), L[k:] - L[:-k]])
    FEAT = [back(5), back(60), pd.DataFrame(R).rolling(20, min_periods=15).std().values, np.log(adv)]


def table(e, length=LENGTH, shift=0, fake=False):
    """One row per event: return less the average futures stock, and less the NEAR most similar futures stocks (5- and 60-session return, volatility, traded value)."""
    if length not in W:
        W[length] = window(length)
    w, rows = W[length], []
    for d in np.where(e.any(1))[0]:
        a = d + 1 + shift
        if a < 1 or a >= n - length:
            continue
        r, ok = w[a], OK[d]
        ev = np.where(e[d])[0]
        pool = np.where(ok & ~e[d] & (np.nan_to_num(ban[d]) == 0) & ~np.isnan(r))[0]
        if len(pool) < 20:
            continue
        if fake:
            ev = rng.choice(pool, len(ev), replace=False)
            pool = np.setdiff1d(pool, ev)
        avg = np.nanmean(r[ok])
        f = np.array([q[d] for q in FEAT])
        f = (f - np.nanmean(f[:, ok], 1)[:, None]) / np.nanstd(f[:, ok], 1)[:, None]
        for j in ev:
            g = np.nansum((f[:, pool] - f[:, [j]]) ** 2, 0)
            m = r[pool[np.argsort(g)[:NEAR]]].mean()
            rows.append((names[j], D[a], r[j] - avg - plant, r[j] - m - plant, r[j], adv[d, j]))
    return pd.DataFrame(rows, columns=["symbol", "day", "r", "m", "own", "adv"])


def t(z, c="r", less=0.0):
    """t of the average, events of one calendar month counted as one group; and the number of months."""
    z = z.dropna(subset=[c])
    v = z[c] - less
    g = (v - v.mean()).groupby(z.day.dt.to_period("M")).sum()
    return (v.mean() / (np.sqrt((g ** 2).sum() * len(g) / (len(g) - 1)) / len(v)) if len(g) > 2 else np.nan), len(g)


def show(k, z):
    print(f"  {k:<46}{z.r.count():5d} ev {t(z)[1]:4d} mo | less average {z.r.mean():+6.2f}% t {t(z)[0]:+5.2f} | less similar {z.m.mean():+6.2f}% t {t(z, 'm')[0]:+5.2f} | own {z.own.mean():+6.2f}% | middle {z.r.median():+5.2f}%, below average {(z.r < 0).sum() / z.r.count():.0%}")


print("REAL RETURNS" if real else f"RANDOM FUTURES STOCKS IN PLACE OF THE REAL ONES (no result here), planted fall {plant}%", "| open to open,", LENGTH, "sessions, before costs")
Z = {k: table(e, fake=not real) for k, e in TESTS}
p = {k: 2 * stats.t.sf(abs(t(z)[0]), t(z)[1] - 1) for k, z in Z.items()}
order, holm, top = sorted(p, key=p.get), {}, 0
for i, k in enumerate(order):
    top = max(top, min(1, p[k] * (len(p) - i)))
    holm[k] = top
print("\nDECIDES")
for k, z in Z.items():
    show(k, z)
    T, h1, h2, y = t(z)[0], z[z.day < HALF], z[z.day >= HALF], z.groupby(z.day.dt.year).r.mean()
    sign = np.sign(z.r.mean())
    both, years, near = np.sign(h1.r.mean()) == sign == np.sign(h2.r.mean()), (np.sign(y) == sign).mean(), t(z, "m")[0] * sign
    good = holm[k] < .05 and both and years >= .6 and near >= 1.96
    net = t(z, less=COST)[0]
    v = "PASS (avoid)" if good and z.r.mean() <= -SMALL else "FALLS, TOO LITTLE TO MATTER" if good and sign < 0 else "PASS (buy)" if good and net >= 1.96 else "RISES, DOES NOT PAY" if good else "FAIL"
    se = abs(z.r.mean() / T)
    print(f"      halves {h1.r.mean():+.2f}% / {h2.r.mean():+.2f}%, years with that sign {years:.0%}, p {p[k]:.4f}, after Holm {holm[k]:.4f}, after {COST}% cost {z.r.mean() - COST:+.2f}% (t {net:+.2f}), 95% range {z.r.mean() - 1.96 * se:+.2f}% to {z.r.mean() + 1.96 * se:+.2f}%  -> {v}")
print("\nREFERENCE ONLY, cannot pass")
for k, e in TESTS:
    print(k)
    for m in (1, 3, 10, 20):
        show(f"{m} sessions", table(e, m, fake=not real))
    show("the 5 sessions before", table(e, LENGTH, -LENGTH - 1, fake=not real))
    show("sessions 6 to 10 after", table(e, LENGTH, LENGTH, fake=not real))
    show("Rs 50 crore a day or more", Z[k][Z[k].adv >= 5e8])
    show("from 2025-10 (new way of counting)", Z[k][Z[k].day >= "2025-10-01"])
    spot = D.get_indexer(Z[k].day)
    hit = np.any([(Z[k].symbol == s).values & (spot <= D.get_loc(pd.Timestamp(d))) & (D.get_loc(pd.Timestamp(d)) <= spot + LENGTH) for s, d in CRASH], axis=0)
    show(f"without the {int(hit.sum())} events over a crash in CRASH", Z[k][~hit])
    print("   by year", Z[k].groupby(Z[k].day.dt.year).r.mean().round(2).to_dict())
if not real and not plant:
    w = W[LENGTH]
    for k, e in TESTS[:2]:
        ds = [(d, int(e[d].sum()), np.where(OK[d] & (np.nan_to_num(ban[d]) == 0) & ~e[d] & ~np.isnan(w[min(d + 1, n - 1)]))[0]) for d in np.where(e.any(1))[0] if d + 1 < n - LENGTH]
        ex = w - np.nanmean(np.where(np.vstack([OK[:1], OK[:-1]]), w, np.nan), 1)[:, None]
        q = []
        for _ in range(1000):
            v = pd.DataFrame([(D[d + 1], r) for d, c, i in ds if len(i) > 20 for r in ex[d + 1, rng.choice(i, c, replace=False)]], columns=["day", "r"])
            q.append((v.r.mean(), t(v)[0]))
        q = np.array(q)
        print(f"1000 random draws, {k}: average {q[:, 0].mean():+.3f}%, spread {q[:, 0].std():.2f}%, |t| over 1.96 in {(abs(q[:, 1]) > 1.96).mean():.1%}")
