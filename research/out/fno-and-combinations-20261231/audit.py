"""After-the-fact checks on the two passes, C1 and C2. Not a test: nothing here can turn a FAIL into a PASS; it can only weaken a PASS. Read-only.
    python audit.py <cache> <shares.pkl> audit"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from study import *  # noqa: E402,F403
import study  # noqa: E402

s = Study()
s.shuffle = False
D, days = s.D, s.days
G = np.isfinite(s.growth)
UP = np.broadcast_to(s.up[None, :], s.trend.shape)
C1, C2 = s.trend, s.trend & (s.growth >= .25) & s.upvol & UP
s.effect = 0


def outcome(h, ok, entry="open", back=None):
    p = lead(s.O, 1) if entry == "open" else lead(s.Cl, 1)
    y = lead(s.last, h) / p - 1
    if back is not None:
        y = (1 + y) * np.exp(lead(back, h) - lead(back, 1)) - 1
    y[~np.isfinite(y) | ~(ok & s.buy) | (np.abs(y) > 3)] = np.nan
    return y


def line(nm, flag, y, ok, first, mn=5, phase=0, quiet=False):
    cols = list(range(int(np.searchsorted(days, first)) + phase, D - 21, 20))
    b = flag_book(flag, y, ok, cols, mn)
    c = calibrated_nw(b.net, 1)
    if not quiet:
        print(f"  {nm:<78} net {c['mean']:+.2%}  t {c['t_nw']:+.2f}  own {b.own.mean():+.2%}  periods {len(b)}  held {b.n.mean():.0f}")
    return b


# unexplained overnight moves that the price chain leaves out (a real crash or jump may hide among them)
x = pd.read_pickle(SHARES)[["date", "symbol", "o", "pc"]]
z = s.adj & np.isfinite(s.O) & (np.abs(s.O / s.pc - 1) < 1e-5)
i, j = np.where(z)
k = pd.DataFrame({"symbol": s.syms[i], "date": days[j], "i": i, "j": j})
x = x[x.symbol.isin(set(k.symbol)) & x.date.isin(set(k.date))]
k = k.merge(x.astype({"symbol": str, "date": str}), on=["symbol", "date"])
gap = np.zeros(s.Cl.shape)
gap[k.i, k.j] = np.log(k.o / k.pc)
gap = f4(np.cumsum(np.nan_to_num(gap, posinf=0, neginf=0), axis=1))

for nm, flag, ok, first in (("C1", C1, s.trend_ok, "2012-01-01"), ("C2", C2, s.trend_ok & G, "2016-06-01")):
    y = outcome(20, ok)
    print(f"\n{nm}")
    b = line("as registered", flag, y, ok, first)
    line("left-out overnight moves put back", flag, outcome(20, ok, back=gap), ok, first)
    line("bought at the next CLOSE instead of the open", flag, outcome(20, ok, "close"), ok, first)
    w = y.copy()
    for t in range(D):
        v = w[:, t]
        if np.isfinite(v).sum() > 50:
            w[:, t] = np.clip(v, *np.nanquantile(v, [.02, .98]))
    line("best and worst 2% of trades each day capped", flag, w, ok, first)
    ph = [line("", flag, y, ok, first, phase=p, quiet=True) for p in range(20)]
    m = np.array([q.net.mean() for q in ph])
    print(f"  all 20 possible starting days: net mean {m.mean():+.2%}, lowest {m.min():+.2%}, highest {m.max():+.2%}, median t {np.median([calibrated_nw(q.net, 1)['t_nw'] for q in ph]):+.2f}")
    col = [int(t) for t in b.index]
    mk = np.array([np.nanmean(y[:, t]) for t in col])
    A = np.column_stack([np.ones(len(mk)), mk])
    co, *_ = np.linalg.lstsq(A, b.net.values, rcond=None)
    e = b.net.values - A @ co
    se = np.sqrt(np.linalg.inv(A.T @ A)[0, 0] * e @ e / (len(mk) - 2))
    print(f"  after removing market exposure: net {co[0]:+.2%} (t {co[0] / se:+.2f}), extra market exposure {co[1]:+.2f}; when the market fell {b.net.values[mk < 0].mean():+.2%} ({(mk < 0).sum()}), rose {b.net.values[mk >= 0].mean():+.2%}")
    f = flag & np.isfinite(y)
    ev = np.concatenate([y[f[:, t], t] - np.nanmean(y[:, t]) for t in col])
    own = np.concatenate([y[f[:, t], t] for t in col]) - COST
    print(f"  single trades {len(ev)}: beat the average share {np.mean(ev > 0):.1%}, made money after costs {np.mean(own > 0):.1%} (any share {np.mean(np.concatenate([y[np.isfinite(y[:, t]), t] for t in col]) - COST > 0):.1%}), median against the average {np.median(ev):+.2%}")
    yr = pd.Series([days[t][:4] for t in col], index=b.index)
    print("  net by year:", {a: f"{v:+.1%}" for a, v in b.net.groupby(yr).mean().items()})
    c = (1 + b.own).cumprod()
    print(f"  list on its own: {c.iloc[-1] ** (12.5 / len(c)) - 1:+.1%} a year of time held, deepest fall {(c / c.cummax() - 1).min():.0%}; average share, no cost: {np.prod(1 + mk) ** (12.5 / len(mk)) - 1:+.1%}")

print("\nIs C2 made by its data or by its rule? (all from 2016-06, market up, same dates unless said)")
A, B = s.trend_ok, s.trend_ok & G
ya, yb = outcome(20, A), outcome(20, B)
cols = [int(t) for t in line("", C2, yb, B, "2016-06-01", quiet=True).index]
u = lambda y: np.mean([np.nanmean(y[:, t]) for t in cols])
yn = np.where(G, np.nan, ya)
print(f"  average share with profit data {u(yb):+.2%}, without {u(yn):+.2%} per 20 sessions")
line("trend template, shares WITH profit data, against each other", C1 & UP, yb, B, "2016-06-01")
line("trend template, shares WITHOUT profit data, against each other", C1 & UP, yn, A & ~G, "2016-06-01")
line("trend template, all shares, market up", C1 & UP, ya, A, "2016-06-01")
line("trend template and profit growth under 25%", C1 & UP & (s.growth < .25), yb, B, "2016-06-01")
line("trend template and profit growth 25% or more, no volume rule", C1 & UP & (s.growth >= .25), yb, B, "2016-06-01")
line("profit growth 25% or more alone", UP & (s.growth >= .25), yb, B, "2016-06-01")
line("C2 against ALL liquid shares", C2, ya, A, "2016-06-01")
line("C2 rule in a falling market (left out by the rule)", s.trend & (s.growth >= .25) & s.upvol & ~UP, yb, B, "2016-06-01")
line("C2, 2021 on", C2, yb, B, "2021-01-01")

# the same rule with ANOTHER vendor's profits (MarketsMojo), standalone, known 60 days after the quarter, 93 of its companies no longer active
q = pd.read_csv(C + "/mojo.csv")
q = q[q.cons == "standalone"]
q["q"] = pd.PeriodIndex(q.p, freq="Q").astype("int64")
q = q.drop_duplicates(["symbol", "q"])
q = q.merge(q[["symbol", "q", "pat"]].assign(q=lambda t: t.q + 4).rename(columns={"pat": "old"}), on=["symbol", "q"])
q["j"] = np.searchsorted(days, (pd.to_datetime(q.p) + pd.Timedelta(days=60)).dt.strftime("%Y-%m-%d"))
g2 = np.full(s.Cl.shape, np.nan, "float32")
for sy, j_, a, o in q.sort_values("j")[["symbol", "j", "pat", "old"]].itertuples(index=False):
    if sy in s.SI and j_ < D and o > 0:
        g2[s.SI[sy], j_:j_ + 95] = a / o - 1
H = np.isfinite(g2)
B2 = s.trend_ok & H
F2 = s.trend & (g2 >= .25) & s.upvol & UP
y2 = outcome(20, B2)
for first in ("2013-06-01", "2016-06-01", "2021-01-01"):
    a = int(np.searchsorted(days, first))
    print(f"\nC2 rule with the second vendor's profits, from {first}: {B2[:, a:].sum(0).mean():.0f} shares a day with them, {(s.trend_ok & ~H)[:, a:].sum(0).mean():.0f} liquid shares without")
    line("C2 rule, second vendor", F2, y2, B2, first)
    line("C2 rule, second vendor, against ALL liquid shares", F2, ya, A, first)
    line("trend template alone, same shares, market up", C1 & UP, y2, B2, first)
    line("C2 rule, second vendor, only shares the first vendor lacks", F2, np.where(G, np.nan, y2), B2 & ~G, first, mn=3)
line("C2 rule, second vendor, 2013-06 to 2016-05 (years the registered test did not use)", F2 & (np.arange(D) < int(np.searchsorted(days, "2016-06-01")))[None, :], y2, B2, "2013-06-01")
