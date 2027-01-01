"""Checks of the rights result made AFTER it was read; they cannot change the verdict. python checks.py <folder> <old panel shares.pkl>"""
import contextlib, io, sys
import numpy as np, pandas as pd
T, panel = sys.argv[1:3]
src = open("research/out/fno-additions-20270102/study.py", encoding="utf-8").read().replace("os.path.abspath(__file__)", "os.path.abspath('research/out/fno-additions-20270102/study.py')")
sys.argv = ["study.py", T]
g = {"__name__": "x"}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src.split("rng = np.random.default_rng(0)")[0], g)
D, N, E, table, months, t, HOLD = (g[k] for k in ("D", "N", "E", "table", "months", "t", "HOLD"))
w = table(E[E.test.str[0] == "R"])
# 1. own return from the exchange's raw opening prices, no adjustment of any kind
raw = pd.read_pickle(panel)[["symbol", "date", "o"]]
raw["symbol"] = raw.symbol.astype(str).map(lambda s: g["al"].get(s, s)); raw = raw[raw.symbol.isin(set(w.s))]
raw["date"] = pd.to_datetime(raw.date.astype(str)); raw = raw.drop_duplicates(["symbol", "date"]).set_index(["symbol", "date"]).o
w["rawown"] = [(raw.get((s, D[d + 1 + HOLD]), np.nan) / raw.get((s, D[d + 1]), np.nan) - 1) * 100 for s, d in zip(w.s, w.d)]
q = w[(w.rawown - w.own).abs() > .1]
print(f"raw exchange opens: own return {w.rawown.mean():+.2f}% an event against {w.own.mean():+.2f}% used; {len(q)} of {len(w)} events differ by more than 0.1:")
print(q[["s", "m", "own", "rawown"]].round(1).to_string(index=False))
ok = w.drop(q.index)
def line(k, x):
    v = months(x); print(f"{k:<58}{len(x):4d} ev {len(v):3d} mo {v.mean():+6.2f}% t {t(v):+5.2f} | per event {x.x.mean():+.2f}%, middle {x.x.median():+.2f}%")
line("as registered", w); line("without those events", ok)
s = w.sort_values("x"); k = max(1, round(len(w) * .05))
line(f"without the {k} worst events", s.iloc[k:]); line(f"without the {k} best events", s.iloc[:-k])
line("first event of a company only", w.sort_values("d").drop_duplicates("s"))
line("to 2019, before rights were traded on the exchange", w[w.m < "2020-01"]); line("from 2020", w[w.m >= "2020-01"]); line("from 2024", w[w.m >= "2024-01"])
r = w.assign(h=w.m.dt.year * 10 + (w.m.dt.month > 6)); v = r.groupby("h").x.mean(); print(f"half-years instead of months: {len(v)}, {v.mean():+.2f}% t {t(v):+.2f}, below zero {(v < 0).mean():.0%}")
yr = w.groupby(w.m.dt.year).x.mean(); print(f"years with a fall: {(yr < 0).sum()} of {len(yr)}")
