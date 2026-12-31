"""Second and last after-the-fact pass on C1 and C2 (stale exits, left-out moves, paired differences). It can only weaken a PASS. Read-only.
    python audit2.py <cache> <shares.pkl> audit"""
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
with contextlib.redirect_stdout(io.StringIO()):
    from audit import *  # noqa: E402,F403

R1 = "2012-01-01", "2016-06-01"
o = pd.read_csv(C + "/other_series.csv").drop_duplicates(["symbol", "date"])
alt = np.full(s.Cl.shape, np.nan, "float32")
i, j = o.symbol.map(s.SI), o.date.map(s.DI)
k_ = i.notna() & j.notna()
alt[i[k_].astype(int), j[k_].astype(int)] = o.close[k_]
x = pd.read_pickle(SHARES)[["date", "symbol", "c"]]
raw = np.full(s.Cl.shape, np.nan, "float32")
i, j = (np.array([m.get(str(v), -1) for v in c.cat.categories])[c.cat.codes] for c, m in ((x.symbol, s.SI), (x.date, s.DI)))
q_ = (i >= 0) & (j >= 0)
raw[i[q_], j[q_]] = x.c.values[q_]
full = np.where(np.isfinite(s.Cl), s.Cl, alt * (f4(pd.DataFrame((s.Cl / raw).T).ffill(limit=21).values.T)))    # restricted-series closes on the same price basis
last2 = f4(pd.DataFrame(full.T).ffill(limit=21).values.T)


def outcome2(h, ok, back=None):
    y = lead(last2, h) / lead(s.O, 1) - 1
    if back is not None:
        y = (1 + y) * np.exp(lead(back, h) - lead(back, 1)) - 1
    y[~np.isfinite(y) | ~(ok & s.buy) | (np.abs(y) > 3)] = np.nan
    return y


mom = lag(s.Cl, 20) / lag(s.Cl, 250) - 1
cuts = k.copy()
cuts["ratio"] = cuts.o / cuts.pc
for nm, flag, ok, first in (("C1", C1, s.trend_ok, R1[0]), ("C2", C2, s.trend_ok & G, R1[1])):
    y, y2 = outcome(20, ok), outcome2(20, ok)
    b = line("", flag, y, ok, first, quiet=True)
    cols = [int(t) for t in b.index]
    tr = [(a, t) for t in cols for a in np.where(flag[:, t] & np.isfinite(y[:, t]))[0]]
    miss = [(a, t) for a, t in tr if not np.isfinite(s.Cl[a, t + 20])]
    fixed = [(a, t) for a, t in miss if np.isfinite(full[a, t + 20])]
    print(f"\n{nm}: trades {len(tr)}; no normal-series close on the selling day {len(miss)}, of which priced from the restricted series {len(fixed)}, average change {np.mean([y2[a, t] - y[a, t] for a, t in fixed]) if fixed else 0:+.2%}")
    line("as registered", flag, y, ok, first)
    line("sold at the restricted-series price", flag, y2, ok, first)
    T = set(tr)
    near = {(a, t): r for a, t, r in ((r.i, t, r) for r in cuts.itertuples() for t in cols if t + 1 < r.j <= t + 20)}
    hit = [(key, r) for key, r in near.items() if key in T]
    uni = [(key, r) for key, r in near.items() if ok[key[0], key[1]]]
    print(f"  left-out overnight moves inside held trades {len(hit)}, inside the compared group {len(uni)}")
    for (a, t), r in hit:
        print(f"    {r.symbol:<12}{r.date}  open {r.o:.2f} after {r.pc:.2f}  x{r.ratio:.3f}")
    # paired differences on the same dates
    kk = pct(mom, ok) >= .7
    m = line("", kk, y2, ok, first, quiet=True)
    e = (b.assign(net=line("", flag, y2, ok, first, quiet=True).net).net - m.net).dropna()
    c = calibrated_nw(e, 1)
    print(f"  minus plain 12-1 momentum (best 30%), same dates: {c['mean']:+.2%} t {c['t_nw']:+.2f} ({len(e)})")

for nm, g in (("first vendor", s.growth), ("second vendor", g2)):
    for first in ("2016-06-01", "2021-01-01"):
        ok = s.trend_ok & np.isfinite(g)
        y = outcome2(20, ok)
        a, t = line("", C1 & (g >= .25) & s.upvol & UP, y, ok, first, quiet=True), line("", C1 & UP, y, ok, first, quiet=True)
        m = line("", (pct(mom, ok) >= .7) & UP, y, ok, first, quiet=True)
        e, e2 = (a.net - t.net).dropna(), (a.net - m.net).dropna()
        c, c2 = calibrated_nw(e, 1), calibrated_nw(e2, 1)
        print(f"C2 {nm} from {first[:4]}: net {a.net.mean():+.2%}; minus the trend template on the same shares {c['mean']:+.2%} t {c['t_nw']:+.2f}; minus momentum {c2['mean']:+.2%} t {c2['t_nw']:+.2f}")
ok = s.trend_ok & H
y = outcome2(20, ok)
b = line("C2 second vendor from 2013-06, restricted prices", F2, y, ok, "2013-06-01")
sd = b.net.std()
for mean in (b.net.mean(), b.net.mean() / 2):
    n = ((1.645 + .84) * sd / mean) ** 2
    print(f"forward run to confirm {mean:+.2%} a period (one-sided 5%, 80% power): {n:.0f} periods held, about {n * 20 / 250 / .73:.1f} years")
eq = np.zeros(len(range(int(np.searchsorted(days, '2013-06-01')), D - 21, 20)))
eq[:len(b)] = b.own.values
print(f"C2 second vendor, cash when out: {np.prod(1 + eq) ** (12.5 / len(eq)) - 1:+.1%} a calendar year")
