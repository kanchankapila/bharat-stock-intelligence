"""Harness gate for combo_reversal_shadow: replay R7's window read-only and compare with R7's book A.
Tolerance declared before running: A mean net excess in [0.05, 0.25]%, A mean turnover in [80%, 94%]."""
import sys
sys.path.insert(0, "src/server")
import numpy as np
from db_compat import connect
import combo_reversal_shadow as crs

p = dict(crs.PROTOCOL, start_date="2024-01-02")
con = connect()
con.execute("SET TRANSACTION READ ONLY")
rep = crs.run(con, persist=False, protocol=p)
con.rollback(); con.close()
c = [x for x in rep["cohorts"] if "arms" in x]; print("no_signal cohorts:", rep.get("no_signal_cohorts"))
print("cohorts", len(c), c[0]["formed"], "..", c[-1]["formed"])
for arm in "ABC":
    ex = np.array([x["arms"][arm]["excess"] for x in c]); tn = np.array([x["arms"][arm]["turnover"] for x in c[1:]])
    gr = np.array([x["arms"][arm]["gross"] - x["arms"][arm]["universe"] for x in c])
    print(f"arm {arm}: net excess {ex.mean():+.3f}% (t {ex.mean()/(ex.std(ddof=1)/np.sqrt(len(ex))):+.2f}), gross {gr.mean():+.3f}%, turnover {tn.mean():.0%}")
a = np.array([x["arms"]["A"]["excess"] for x in c]); ta = np.array([x["arms"]["A"]["turnover"] for x in c[1:]])
ok = 0.05 <= a.mean() <= 0.25 and 0.80 <= ta.mean() <= 0.94
print("HARNESS GATE:", "PASS" if ok else "FAIL")
