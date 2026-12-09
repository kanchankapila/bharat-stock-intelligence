"""Amendment 2026-12-08 (descriptive; cannot change a frozen verdict).

(1) Zero-control: mean per-date excess of ALL eligible h10 bars split by struct_trend (+1 / -1 / other),
    and random entries drawn uniformly from eligible bars with the same per-date counts as the
    struct_trend=+1 events (3 seeds), through the same grade().
(2) Basis sensitivity (AF-20261208-22): the frozen pipeline re-run with every window touching a
    zero-volume bar or a >=10% basis transition removed from events AND benchmark.
Reuses run_study.py unchanged; outputs go to amendment_zero_control_basis.* only.
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd
import psycopg2

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "basis-scan-20261208"))
import run_study as R  # noqa: E402
import basis_exclusion as BX  # noqa: E402

conn = psycopg2.connect(R.database_url().replace("postgresql+psycopg2://", "postgresql://", 1))
conn.set_session(readonly=True)
df = R.load(conn)
lines = []

# (1) zero-control on the frozen panel
H = R.PRIMARY
rows, events = [], []
for sym, g in df.groupby("symbol", sort=True):
    p, e = R.per_symbol(sym, g)
    if len(p) >= R.MIN_BARS:
        st = R.ps.structure(R.prep(g))
        p["trend"] = st["struct_trend"].to_numpy()
    else:
        p["trend"] = np.nan
    rows.append(p[p[f"elig{H}"]][["date", "symbol", f"fwd{H}", "trend"]])
    events.extend(e)
el = pd.concat(rows, ignore_index=True)
uni = el.groupby("date")[f"fwd{H}"].mean()
el["x"] = el[f"fwd{H}"] - el["date"].map(uni)
zc = {}
for lab, m in (("trend=+1", el["trend"] == 1), ("trend=-1", el["trend"] == -1),
               ("other", ~el["trend"].isin([1, -1]))):
    r = R.grade(el[m].groupby("date")["x"].mean(), H)
    r["bars"] = int(m.sum())
    zc[lab] = r
ev = pd.DataFrame(events, columns=["event", "h", "symbol", "date", "fwd", "adt"])
target = ev[(ev["event"] == "struct_trend=+1") & (ev["h"] == H)].groupby("date").size()
for seed in (1, 2, 3):
    rng = np.random.default_rng(seed)
    picks = []
    by_date = dict(tuple(el.groupby("date")))
    for d, k in target.items():
        pool = by_date.get(d)
        if pool is None or not len(pool):
            continue
        picks.append(pool["x"].to_numpy()[rng.integers(0, len(pool), size=k)].mean())
    zc[f"random seed {seed}"] = R.grade(pd.Series(picks, index=target.index[:len(picks)]), H)
lines.append(f"ZERO-CONTROL h{H}: gross excess vs equal-weight eligible universe, per date, NW t")
for k, r in zc.items():
    lines.append(f"  {k:16s} {r.get('bars', ''):>8} mean {r['mean_pct']:+.3f}%  t {r['t']:+.2f}  dates {r['dates']}")

# (2) basis sensitivity: frozen main() with filtered per_symbol, outputs redirected
flags = BX.break_flags()
R.per_symbol, stats = BX.filtered(R.per_symbol, R.HORIZONS, flags)
R.load = lambda _conn: df


class _Redirect:
    def __truediv__(self, name):
        return HERE / name.replace("result.", "amendment_basis_sensitivity_result.")

    def __getattr__(self, a):
        return getattr(HERE, a)


R.check_freeze()  # frozen hashes still match PREREGISTRATION.md
real_here = R.HERE
R.HERE = _Redirect()
R.check_freeze = lambda: None  # already checked above against the real folder
try:
    R.main()
finally:
    R.HERE = real_here
lines.append(f"BASIS SENSITIVITY: events dropped {stats['events_dropped']}, kept {stats['events_kept']} "
             f"(all horizons); result in amendment_basis_sensitivity_result.txt/.json")
(HERE / "amendment_zero_control_basis.txt").write_text("\n".join(lines) + "\n")
(HERE / "amendment_zero_control_basis.json").write_text(json.dumps({"zero_control": zc, "basis": stats},
                                                                    indent=1, default=float))
print("\n".join(lines))
