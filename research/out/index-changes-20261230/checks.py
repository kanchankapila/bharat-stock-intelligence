"""Checks made AFTER the result of run.py was known. Judgement, not part of the verdict. python checks.py <events.pkl> <px.pkl>"""
import io, contextlib, pathlib, sys
src = pathlib.Path(__file__).with_name("run.py").read_text(encoding="utf8").split("\nrng = np.random")[0]
with contextlib.redirect_stdout(io.StringIO()): exec(src)
first = (~np.isnan(C.values)).argmax(0)   # first session in the price file; 0 = listed before it starts
def moved(T, da, db, anchor="a"):   # the same stocks over other sessions; features taken the session before entry
    T = T.copy(); base = T[anchor].copy(); T["a"], T["b"] = base + da, base + db; T["d"] = T.a - 1; return T[(T.a > 130) & (T.b + 1 < n)]
line = lambda name, z, cost=0: show(f"{name} ({len(z)})", by_month(z, z.own - z.match) - cost)
for h, sign in (("A2", 1), ("R2", -1), ("A1", 1)):
    T = E[E.grp == h]; z = grade(T); v = (z.own - z.match) * 1.0; s = by_month(z, v); print(f"\n{h}, before costs"); line("as run", z)
    print("  months with the expected sign %.0f%%; middle month %+.2f%%; without the best three months %+.2f%%" % ((s * sign > 0).mean() * 100, s.median(), (s * sign).sort_values()[:-3].mean() * sign))
    q = v.groupby(z.month); show("middle event of each month", q.median()[q.size() >= 3]); show("limited to +/-15% against controls", by_month(z, v.clip(-15, 15)))
    print("  all events alike %+.2f%%; without the best 5%% of events %+.2f%%" % (v.mean(), (v * sign).sort_values()[:int(len(v) * .95)].mean() * sign))
    print("  best ten:", ", ".join(f"{r.sym} {r.month} {r.own - r.match:+.0f}" for r in z.assign(k=v * sign).nlargest(10, "k").itertuples()))
    age = T.d.values - first[T.j.values]; young = (first[T.j.values] > 0) & (age < 252); line("listed under a year", grade(T[young])); line("listed longer", grade(T[~young]))
    for a, b in ((5e7, 1e8), (1e8, 2.5e8), (2.5e8, 1e13)): line(f"Rs {a/1e7:.0f} to {b/1e7:.0f} crore a day" if b < 1e13 else "Rs 25 crore and over", z[(z.adv >= a) & (z.adv < b)])
    for y0, y1 in (("2011", "2015"), ("2016", "2018"), ("2019", "2021"), ("2022", "2026")): line(f"{y0} to {y1}", z[(z.month.str[:4] >= y0) & (z.month.str[:4] <= y1)])
    print("  when it happens"); line("5 sessions from entry", grade(moved(T, 0, 5))); line("entry + 5 to effective - 5", grade(moved(T[T.len > 11], 5, 5).assign(b=T[T.len > 11].b - 5))); line("last 5 sessions before effective", grade(moved(T, -5, 0, "b"))); line("same stocks, 22 sessions ending the day before the announcement", grade(moved(T, -23, -1))); line("same stocks, 22 sessions from effective + 21", grade(moved(T, 21, 43, "b")))
