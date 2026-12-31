"""Extra inputs for audit.py and audit2.py. Read-only. Usage: python load_audit.py <cache>   (from the repository root)"""
import glob
import io
import os
import sys
import zipfile

import pandas as pd
import psycopg2
from dotenv import dotenv_values

C = sys.argv[1]
k = psycopg2.connect(dotenv_values(".env")["POSTGRES_URL"])
k.set_session(readonly=True)
c = k.cursor()
c.execute("SET statement_timeout='110s'")
c.execute("SELECT symbol,statement,period_label,value::float8 FROM marketsmojo_financials_history WHERE line_item='Net Profit'")
q = pd.DataFrame(c.fetchall(), columns=["symbol", "cons", "p", "pat"])
q["p"] = pd.to_datetime(q.p, format="%b%y", errors="coerce") + pd.offsets.MonthEnd(0)
q.dropna().to_csv(C + "/mojo.csv", index=False)
c.execute("SELECT symbol,date::text,series,close FROM nse_universe_history WHERE series IN ('BE','BZ','SM','ST') AND close>0")
r = [pd.DataFrame(c.fetchall(), columns=["symbol", "date", "series", "close"])]
for f in sorted(glob.glob(os.path.expanduser("~/nse-bhav-archive/20*.zip"))):
    d = os.path.basename(f)[:10]
    if "2011-12" < d <= "2020-12-31":
        z = zipfile.ZipFile(f)
        t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
        t.columns = t.columns.str.strip()
        t = t[t.SERIES.astype(str).str.strip().isin(["BE", "BZ"])]
        r.append(pd.DataFrame({"symbol": t.SYMBOL.str.strip(), "date": d, "series": t.SERIES.str.strip(), "close": t.CLOSE}))
r = pd.concat(r, ignore_index=True)
r.to_csv(C + "/other_series.csv", index=False)
print(len(r), r.series.value_counts().to_dict(), r.date.min(), r.date.max())
