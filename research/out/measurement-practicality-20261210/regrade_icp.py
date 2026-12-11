"""AF-20261210-15 follow-up: every powered reading of perdate_auc.py re-graded under the IC-significance
USABLE rule (|IC| >= 0.03 and calibrated NW p < 0.05). Read-only. Compares with the old pooled-AUC verdict
stored in perdate_auc_result.csv. Run from src/server."""
from pathlib import Path
import pandas as pd
import factor_edge as fe
from db_compat import connect
from perdate_auc import SPECS, MIN_PER_DATE, MIN_N

here = Path(__file__).parent
old = pd.read_csv(here / "perdate_auc_result.csv")
con = connect()
rows = []
for table, date_col, entry, horizons, scores in SPECS:
    df = fe._load(con, table, "symbol", date_col, scores)
    lo = (df["date"].min() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    oh = fe._forward_returns(con, lo, horizons, entry=entry)
    m = df.merge(oh[["symbol", "date"] + [f"fwd_{N}" for N in horizons]], on=["symbol", "date"])
    for N in horizons:
        m[f"xs_{N}"] = m.groupby("date")[f"fwd_{N}"].transform(lambda x: x - x.median())
    for s in scores:
        for N in horizons:
            res = fe._metrics(m, s, N, MIN_PER_DATE, MIN_N)
            if res is None:
                continue
            mic, auc, n, dates, syms, ic_p = res
            rows.append(dict(table=table, entry=entry, score=s, h=N, ic=round(mic, 4), ic_p=round(ic_p, 4),
                             auc=round(auc, 4), dates=dates, syms=syms,
                             verdict_new=fe._verdict(mic, ic_p, dates, syms, N)))
out = pd.DataFrame(rows).merge(old[["table", "entry", "score", "h", "verdict_pooled"]],
                               on=["table", "entry", "score", "h"], how="left")
out.to_csv(here / "regrade_icp_result.csv", index=False)
print(out.to_string(index=False))
ch = out[out.verdict_pooled != out.verdict_new]
print(f"\n{len(out)} readings; verdict changed: {len(ch)}; USABLE now: {(out.verdict_new == 'USABLE').sum()}")
