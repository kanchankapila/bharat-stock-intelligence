"""AF-20261203-08: earnings_preview backtest, pre-fix code (61574aa3) vs fixed, on the same data read. Read-only."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server")); sys.path.insert(0, str(HERE))
import earnings_preview as new
import earnings_preview_old as old  # recreate: git show 61574aa3:src/server/earnings_preview.py > this folder/earnings_preview_old.py
from db_compat import connect

con = connect(); con.execute("SET default_transaction_read_only = on"); con.execute("SET statement_timeout = '300s'")
d_new = new.load(con); d_old = old.load(con)
out = {}
for name, mod, d in (("old", old, d_old), ("new", new, d_new)):
    h = mod.build_history(d)
    g = mod.growth_table(d["nff"], d["dal"])
    report = mod.run_backtest(h)[0]
    out[name] = {"growth_rows": len(g), "report": mod._jsonable(report)}
    out[name]["g"] = g
a, b = out["old"]["g"], out["new"]["g"]
j = a[["pat_yoy"]].join(b[["pat_yoy"]], how="outer", lsuffix="_old", rsuffix="_new")
x, y = j.pat_yoy_old.astype(float), j.pat_yoy_new.astype(float)
changed = (~((x.isna() & y.isna()) | ((x - y).abs() < 1e-9)))
print(f"growth table symbol-quarters old {len(a)} new {len(b)}; pat_yoy changed {int(changed.sum())} "
      f"(gained {int((x.isna() & y.notna()).sum())}, lost {int((x.notna() & y.isna()).sum())})")
for name in ("old", "new"):
    r = out[name]["report"]; eq = r["composite_equal"]["pat_yoy"]["ic"]; ln = r["composite_learned"]["pat_yoy"]["ic"]
    print(f"{name}: events {r['events_total']} liquid {r['events_liquid']} | pat_yoy IC equal {eq['mean']:+.4f} (t {eq['t']:.2f}) "
          f"learned {ln['mean']:+.4f} (t {ln['t']:.2f}) | verdict {json.dumps({k: r['verdict'][k] for k in ('forecast_ic_pass','reaction_tradeable_pass','learned_promoted','primary_score')})}")
    for o in ("abn_1d", "abn_5d"):
        c = r["composite_learned"].get(o, {}).get("ic")
        if c: print(f"     learned {o} IC {c['mean']:+.4f} (t {c['t']:.2f})")
json.dump({k: v["report"] for k, v in out.items()}, open(HERE / "preview_compare.json", "w"), default=str)
