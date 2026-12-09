"""Amendment 2026-12-08 (descriptive only, cannot change a frozen verdict): re-centre each event's h10/h5 gross excess
on a benchmark restricted to eligible bars with bar index >= price_setups.MIN_HISTORY, the same bars an event may fire on.
Reuses run_study.py's frozen functions unchanged."""
import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd
import psycopg2

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_study as R  # noqa: E402

conn = psycopg2.connect(R.database_url().replace("postgresql+psycopg2://", "postgresql://", 1))
conn.set_session(readonly=True)
df = R.load(conn)
panels, events = [], []
for sym, g in df.groupby("symbol", sort=True):
    p, e = R.per_symbol(sym, g)
    p["bar"] = np.arange(len(p))
    panels.append(p)
    events.extend(e)
panel = pd.concat(panels, ignore_index=True)
ev = pd.DataFrame(events, columns=["event", "h", "symbol", "date", "fwd", "adt"])
out, lines = {}, ["AMENDMENT (descriptive): gross excess vs eligible bars with bar index >= 260 (matched) vs all eligible (frozen)"]
share = {}
for h in R.HORIZONS:
    el = panel[panel[f"elig{h}"]]
    uni_all = el.groupby("date")[f"fwd{h}"].mean()
    uni_m = el[el["bar"] >= R.ps.MIN_HISTORY].groupby("date")[f"fwd{h}"].mean()
    d = (uni_all - uni_m).dropna()
    share[h] = float(d.mean() * 100)
    lines.append(f"h{h}: mean(all-eligible minus matched) benchmark = {share[h]:+.3f}% per window")
    for name in R.NAMES:
        e = ev[(ev["event"] == name) & (ev["h"] == h)]
        x = (e["fwd"] - e["date"].map(uni_m)).groupby(e["date"]).mean()
        r = R.grade(x, h)
        out[f"{name}|h{h}"] = r
for name in R.NAMES:
    a, b = out[f"{name}|h10"], out[f"{name}|h5"]
    lines.append(f"{name:20s} h10 matched gross {a['mean_pct']:7.3f} (t {a['t']:5.2f}, p {a['p']:.4f})   "
                 f"h5 {b['mean_pct']:7.3f} (t {b['t']:5.2f})")
(HERE / "amendment_matched_benchmark.json").write_text(json.dumps({"benchmark_gap_pct": share, "results": out},
                                                                 indent=1, default=float))
print("\n".join(lines))
