"""How far MarketsMojo has restated quarters since the one-time Dalalos snapshot of the same series. Read-only."""
import sys; from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
from db_compat import connect
c = connect(); c.execute("SET default_transaction_read_only = on")
q = lambda s: pd.DataFrame([dict(r) for r in c.execute(s).fetchall()])
d = q("SELECT symbol, period_end::text p, statement_type st, revenue, eps FROM dalalos_financial_trends_history WHERE period_type='quarterly'")
for x in ("revenue", "eps"): d[x] = pd.to_numeric(d[x], errors="coerce")
d["revenue"] /= 1e7
m = q("SELECT symbol, statement st, period_label, line_item, value FROM marketsmojo_financials_history WHERE line_item IN ('Total Operating income','Earnings per share (EPS)')")
m["p"] = (pd.to_datetime(m.period_label, format="%b%y") + pd.offsets.MonthEnd(0)).dt.strftime("%Y-%m-%d")
m["value"] = pd.to_numeric(m.value, errors="coerce")
w = m.pivot_table(index=["symbol", "p", "st"], columns="line_item", values="value").reset_index()
j = d.merge(w, on=["symbol", "p", "st"])
for a, b in (("revenue", "Total Operating income"), ("eps", "Earnings per share (EPS)")):
    k = j.dropna(subset=[a, b]); diff = (k[b] - k[a]).abs() > np.maximum(k[a].abs() * 0.001, 0.011)
    r = k.p >= "2025-03-31"
    print(f"{a}: all periods {int(diff.sum())}/{len(k)} differ ({diff.mean():.2%}); since 2025-03 {int(diff[r].sum())}/{int(r.sum())} "
          f"({diff[r].mean():.2%}), symbols {k[r & diff].symbol.nunique()} of {k[r].symbol.nunique()}")
