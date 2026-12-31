"""Listings whose six-month lock-in end can be studied, and the share of the company locked with non-promoters just before it. No return is read.
    python events.py <shares.pkl> <folder for the filings> <past.json> <events.csv>
shares.pkl: research/out/edge-diagnosis-20261228/share_cache.py. Filings: public shareholding files on nsearchives.nseindia.in, addresses in nse_shareholding_history.
past.json: NSE's list of past issues as served by https://www.nseindia.com/api/public-past-issues on 31 December 2026 (1,540 issues, 2012 to 2026)."""
import hashlib
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import psycopg2

sys.path.insert(0, "src/server")
from db_compat import database_url  # noqa: E402

CODES = {"OLAPP": "OLAELEC", "SAATVIK": "SAATVIKGL", "DCX": "DCXINDIA"}      # the list carries a temporary code; Ola and DCX also lack the right listing date
START = 175        # calendar days after listing: about three days before allotment + 6 months, as the 90-day test did
con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=60000 -c default_transaction_read_only=on")


def sql(q):
    cur = con.cursor()
    cur.execute(q)
    return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])


def fetch(url, folder):
    p = os.path.join(folder, os.path.basename(url))
    if not os.path.exists(p):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()
        except OSError:
            return None
        open(p, "wb").write(b)
    return open(p, encoding="utf-8", errors="replace").read()


def locked(t):
    """Shares locked with public holders, and all shares, from one filing. The field names changed in late 2025; a filing that says no public share is locked counts as 0."""
    def num(tag, ctx):
        m = re.search(rf'<in-\w+-shp:{tag}\s[^>]*contextRef="{ctx}(?:_Context)?I"[^>]*>([\d.]+)<', t)
        return float(m.group(1)) if m else np.nan
    n = num("NumberOfTheLockedInShares", "PublicShareholding")
    if np.isnan(n) and re.search(r'AnySharesInLockedInForPublicShare[Hh]older\s[^>]*>false<', t):
        n = 0.0
    return n, num("NumberOfShares", "ShareholdingPattern")


def main():
    x = pd.read_pickle(sys.argv[1])[["symbol", "date", "c", "val"]]
    x["symbol"], x["date"] = x.symbol.astype(str), pd.to_datetime(x.date.astype(str))
    al = sql("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) "
             "WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol").drop_duplicates("old").set_index("old").cur
    x["symbol"] = x.symbol.map(al).fillna(x.symbol)          # renamed companies under today's symbol, as the price table in study.py
    first, days = x.groupby("symbol").date.min(), np.sort(x.date.unique())
    ld = pd.DataFrame(json.load(open(sys.argv[3], encoding="utf-8")))
    ld = ld[ld.securityType.isin(["Equity", "EQ", "BE"])]                          # mainboard shares; not SME, trusts, rights or bonds
    ld["symbol"] = ld.symbol.str.strip().replace(CODES)
    ld["symbol"] = ld.symbol.map(al).fillna(ld.symbol)
    ld["opened"], ld["d"] = (pd.to_datetime(ld[c], format="%d-%b-%Y", errors="coerce") for c in ("ipoStartDate", "listingDate"))
    ld = ld[ld.opened >= "2021-09-01"].drop_duplicates("symbol")[["symbol", "opened", "d"]].copy()      # the six-month rule is dated 13 August 2021
    ld["first"] = ld.symbol.map(first)
    print("mainboard issues", len(ld), end="; ")
    ld["d"] = ld.d.where(~ld.symbol.isin(["OLAELEC", "DCXINDIA"]), ld["first"])
    ld = ld[(ld["first"] - ld.d).dt.days.between(-7, 25)].copy()       # small issues spend their first ten sessions in a series these prices leave out
    ld["first"] = ld.d
    k = np.searchsorted(days, (ld["first"] + pd.Timedelta(days=START)).values)
    ld = ld[k + 29 < len(days)].copy()
    ld["start"] = days[k[k + 29 < len(days)]]
    x = x[x.symbol.isin(ld.symbol)].merge(ld[["symbol", "start"]], on="symbol")
    x = x[x.date < x.start].sort_values("date")
    g = x.groupby("symbol").tail(20).groupby("symbol").agg(adt=("val", "mean"), n=("val", "size"), price=("c", "last"), seen=("date", "max"))
    ld = ld.merge(g, left_on="symbol", right_index=True)
    print("listed", len(ld), end="; ")
    ld = ld[(ld.adt >= 5e7) & (ld.n >= 10) & (ld.price >= 15) & ((ld.start - ld.seen).dt.days <= 7)]
    print("traded Rs 5 crore or more before the date", len(ld), end="; ")
    h = sql("SELECT symbol, quarter_end, broadcast_ts, promoter_pct, xbrl_url FROM nse_shareholding_history WHERE xbrl_url LIKE '%xml' AND broadcast_ts IS NOT NULL")
    h["filed"] = pd.to_datetime(h.broadcast_ts, utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.normalize()
    h["quarter_end"] = pd.to_datetime(h.quarter_end)
    h = h.merge(ld[["symbol", "first", "start"]], on="symbol")
    h = h[(h.filed < h.start) & (h.filed >= h["first"] - pd.Timedelta(days=20))].sort_values(["quarter_end", "filed"]).drop_duplicates("symbol", keep="last")
    os.makedirs(sys.argv[2], exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        t = list(ex.map(lambda u: fetch(u, sys.argv[2]), h.xbrl_url))
    h["got"] = [v is not None for v in t]
    h[["locked", "shares"]] = [locked(v) if v else (np.nan, np.nan) for v in t]
    ld = ld.merge(h[["symbol", "quarter_end", "filed", "promoter_pct", "locked", "shares", "got"]], on="symbol", how="left")
    ld["pct"] = ld.locked / ld.shares * 100
    ld["age"] = (ld.quarter_end - ld["first"]).dt.days
    print("with a filing", int(ld.quarter_end.notna().sum()), "downloaded", int((ld.got == True).sum()), "with the locked share", int(ld.pct.notna().sum()))  # noqa: E712
    ld = ld.sort_values("symbol")
    ld.to_csv(sys.argv[4], index=False, float_format="%.6g", lineterminator="\n")
    print("events file sha256", hashlib.sha256(open(sys.argv[4], "rb").read()).hexdigest())
    print("filing read but not understood:", ", ".join(ld.symbol[(ld.got == True) & ld.pct.isna()]) or "none")  # noqa: E712
    z = ld.dropna(subset=["pct"])
    print("locked with non-promoters, % of the company:", z.pct.quantile([0, .1, .25, .5, .75, .9, 1]).round(1).to_dict())
    print("age of the filing's date, days after listing:", z.age.quantile([0, .1, .25, .5, .75, 1]).to_dict())
    m = z.start.dt.to_period("M")
    print("10% or more:", " ".join(f"{s}:{p:.0f}" for s, p in z[z.pct >= 10].sort_values("start")[["symbol", "pct"]].values), "| of these with a filing dated before day 87:", int(((z.pct >= 10) & (z.age < 87)).sum()))
    for lo in (5, 10, 20, 30):
        c = z[z.pct >= lo].groupby(m).size()
        print(f"at least {lo}%: events {c.sum()}, months {len(c)}, months with 3 or more {(c >= 3).sum()}, by year {z[z.pct >= lo].groupby(z.start.dt.year).size().to_dict()}")


if __name__ == "__main__":
    main()
