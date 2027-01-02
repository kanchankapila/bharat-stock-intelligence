"""Download NSE's daily market-wide position limit files and write one table. Public files, read-only, four at a time.
    python fetch.py <folder for the files> <limits.csv>
Rules: docs/audits/2027-01-01-position-limit-preregistration.md"""
import concurrent.futures as cf
import io
import os
import sys
import time
import zipfile

import pandas as pd
import requests

folder, out = sys.argv[1:3]
os.makedirs(folder, exist_ok=True)
URL = "https://nsearchives.nseindia.com/archives/nsccl/mwpl/combineoi_{:%d%m%Y}.zip"
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0"


def get(d):
    f = os.path.join(folder, f"{d:%Y-%m-%d}.zip")
    if os.path.exists(f):
        return d, "kept"
    for wait in (0, 3, 10):
        time.sleep(wait)
        try:
            r = S.get(URL.format(d), timeout=25)
        except requests.RequestException:
            continue
        if r.status_code == 404:
            return d, "404"
        if r.ok and r.content[:2] == b"PK":
            open(f, "wb").write(r.content)
            time.sleep(.1)
            return d, "new"
    return d, "failed"


def ok(path):
    try:
        return zipfile.ZipFile(path).testzip() is None
    except zipfile.BadZipFile:
        return False


def read(f):
    z = zipfile.ZipFile(os.path.join(folder, f))
    c = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]
    i = next((i for i in c if f"{pd.Timestamp(f[:10]):%d%m%Y}" in i.filename), c[0])      # two files of July 2025 also hold earlier days
    x = pd.read_csv(io.BytesIO(z.read(i)), skipinitialspace=True, encoding="latin-1", index_col=False)
    x.columns = [c.strip() for c in x.columns]
    x = x.dropna(subset=["NSE Symbol", "MWPL"])
    fut = "Future Equivalent Open Interest"
    return pd.DataFrame({"date": f[:10], "inside": pd.to_datetime(x["Date"], format="mixed", dayfirst=True).dt.strftime("%Y-%m-%d"), "stamp": "%d-%02d-%02d %02d:%02d" % i.date_time[:5],
                         "isin": x["ISIN"].str.strip(), "symbol": x["NSE Symbol"].str.strip(), "limit": x["MWPL"], "oi": x["Open Interest"],
                         "fut": x[fut] if fut in x else None, "ban": x["Limit for Next Day"].astype(str).str.contains("No Fresh").astype(int)})


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(4) as ex:
        res = pd.Series(dict(ex.map(get, pd.bdate_range("2010-10-01", "2026-12-31"))))
    print(res.value_counts().to_dict())
    print("failed:", [str(d.date()) for d in res.index[res == "failed"]])
    files = sorted(f for f in os.listdir(folder) if f.endswith(".zip"))
    broken = [f for f in files if not ok(os.path.join(folder, f))]
    print("damaged at the exchange, left out:", [f[:10] for f in broken])
    x = pd.concat([read(f) for f in files if f not in broken])
    x.to_csv(out, index=False)
    print(len(x), "rows", x.date.nunique(), "days", x.date.min(), "to", x.date.max(), "| date in the file differs from its name:", x.loc[x.inside != x.date, "date"].nunique())
