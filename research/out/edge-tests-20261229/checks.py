"""Checks made AFTER the result of run.py was known (AF-20261229-18): is it the lock-in date, or any young listing? Not part of the verdict.
    python checks.py <price pickle>"""
exec(open("research/out/edge-tests-20261229/run.py", encoding="utf-8").read().split("h1, h2 = ev[")[0].replace('if "--coverage" in sys.argv: sys.exit()', ""))
import contextlib, io
def at(days, length, since="2011", until="2027", cost=0.0, big=False, band=False, raw=False):
    """Same event code at another age: start on the first session on or after listing + days."""
    rows = []
    for s, d0 in zip(ld.symbol, ld["first"]):
        if not pd.Timestamp(since) <= d0 < pd.Timestamp(until): continue
        j = col[s]; i0 = D.get_loc(d0); a = D.searchsorted(d0 + pd.Timedelta(days=days))
        if a + length + 1 >= n: continue
        w = v[max(i0, a - 60):a, j]; w = w[~np.isnan(w)]
        if len(w) < 5 or w.mean() < (5e8 if big else 5e7) or not c[a - 1, j] >= 15: continue
        if band and o[a, j] / pc[a, j] > 1.045: continue
        ok = EL[a - 1].copy(); mean = np.nanmean(ret(a, a + length, ok)); ok[j] = True; rows.append((D[a].to_period("M").to_timestamp(), ret(a, a + length, ok)[j] - mean - cost, s))
    z = pd.DataFrame(rows, columns=["m", "r", "s"]).dropna(subset=["r"])
    if raw: return z
    lo, hi = np.percentile(z.r, [.5, 99.5]); z["r"] = z.r.clip(lo, hi); g = z.groupby("m").r; k = g.mean()[g.size() >= 3]; return len(z), len(k), k.mean(), t(k), z.r.mean(), z.r.median(), (z.r > 0).mean()
def row(name, x): print(f"{name:46s} events {x[0]:4d} months {x[1]:3d} | by month {x[2]:+.2f}% (t {x[3]:+.2f}) | by event {x[4]:+.2f}% median {x[5]:+.2f}% up {x[6]:.0%}")
print("8 sessions from listing + N calendar days, against the average stock, before costs")
for since, until in (("2011", "2022-04-15"), ("2022-04-15", "2027")):
    print(" listed", since, "to", until)
    for d in (10, 16, 23, 32, 41, 50, 60, 70, 83, 92, 101, 115, 130, 150, 180, 220, 260): row(f"  day {d}", at(d, 8, since, until))
print("H3-like: 20 sessions, less 0.5%")
for d in (16, 23, 34, 45, 60, 75, 95, 120, 150, 180): row(f"  day {d}", at(d, 20, cost=.5))
print("H3 at day 34"); row("  not bought when it opens 4.5% or more up", at(34, 20, cost=.5, band=True)); row("  Rs 50 crore a day", at(34, 20, cost=.5, big=True))
z = at(34, 20, cost=.5, raw=True); print("  largest", z.sort_values("r").tail(6)[["m", "s", "r"]].round(0).values.tolist()); print("  mean without the best 5% and worst 5% of events", round(z.r[(z.r < z.r.quantile(.95)) & (z.r > z.r.quantile(.05))].mean(), 2))
print("2026 listings, day 83, 8 sessions: real IPO in nse_ipo_calendar or not")
ipo = set(sql("SELECT DISTINCT symbol FROM nse_ipo_calendar WHERE phase = 'past'").symbol); z = at(83, 8, "2026", raw=True); z["ipo"] = z.s.isin(ipo)
print(z.groupby("ipo").r.agg(["size", "mean", "median"]).round(2).to_string())
