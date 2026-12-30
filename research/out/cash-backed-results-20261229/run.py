"""Runs docs/audits/2026-12-29-cash-backed-results-preregistration.md (AF-20261229-10) on the live database, read-only.
    backend-python/venv/Scripts/python.exe research/out/cash-backed-results-20261229/run.py"""
import sys
import numpy as np, pandas as pd, psycopg2
sys.path.insert(0, "src/server")
from db_compat import database_url

con = psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=90000 -c default_transaction_read_only=on")
def sql(q):
    cur = con.cursor(); cur.execute(q); return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

fin = set(sql("SELECT symbol FROM nse_stocks WHERE concat(sector, ' ', industry) ~* 'financ|bank|insur'").symbol)

# value: March years 2021-2025 from vendor history, later periods from the filing itself
cf = sql("SELECT symbol, year_ending, cfo FROM et_cashflow_history WHERE cfo IS NOT NULL"); cf["pe"] = pd.to_datetime(cf.year_ending, errors="coerce")
cf = cf[(cf.pe.dt.month == 3) & cf.pe.dt.year.between(2021, 2025)].drop_duplicates(["symbol", "pe"])
q = sql("SELECT symbol, period_end, statement_type, revenue::float8 AS revenue, net_income::float8 AS net_income FROM dalalos_financial_trends_history WHERE revenue IS NOT NULL AND net_income IS NOT NULL")
q["d"] = pd.to_datetime(q.period_end); q["pe"] = pd.to_datetime(dict(year=q.d.dt.year + (q.d.dt.month > 3), month=3, day=31))
q["cons"] = q.statement_type.str.lower().str.startswith("consol")
y = q.drop_duplicates(["symbol", "d", "cons"]).groupby(["symbol", "pe", "cons"]).agg(n=("d", "size"), rev=("revenue", "sum"), pat=("net_income", "sum")).reset_index()
y = y[y.n == 4].sort_values("cons").drop_duplicates(["symbol", "pe"], keep="last")
a = cf.merge(y, on=["symbol", "pe"]); a = a[a.rev > 0]; a["v"] = (a.cfo * 1e7 - a.pat) / a.rev
f = sql("""SELECT symbol, period_end, consolidated, cfo_ytd, pat_ytd, revenue_ytd FROM nse_filing_financials
            WHERE is_original AND cfo_ytd IS NOT NULL AND pat_ytd IS NOT NULL AND revenue_ytd > 0
              AND period_end IN ('2025-09-30', '2026-03-31', '2026-09-30') ORDER BY consolidated DESC, broadcast_ts""")
f["pe"] = pd.to_datetime(f.period_end); f = f.drop_duplicates(["symbol", "pe"]); f["v"] = (f.cfo_ytd - f.pat_ytd) / f.revenue_ytd
val = pd.concat([a[["symbol", "pe", "v"]].assign(src="vendor"), f[["symbol", "pe", "v"]].assign(src="filing")])
b = sql("SELECT symbol, period_end, min(broadcast_ts) AS b FROM nse_results_filings GROUP BY 1, 2"); b["pe"] = pd.to_datetime(b.period_end)
ev = val.merge(b[["symbol", "pe", "b"]], on=["symbol", "pe"])
ev["b"] = pd.to_datetime(ev.b, utc=True).dt.tz_convert("Asia/Kolkata")
n0 = len(ev); ev = ev[~ev.symbol.isin(fin) & np.isfinite(ev.v)]; n1 = len(ev)
ev = ev[(ev.b.dt.tz_localize(None) - ev.pe).dt.days.between(0, 75)]

px = sql("""SELECT symbol, date, open, close FROM stock_ohlcv WHERE date >= '2021-03-01' AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0""")
px["date"] = pd.to_datetime(px.date); px = px[px.symbol.isin(set(ev.symbol) | {"NIFTY50"})]
O = px.pivot(index="date", columns="symbol", values="open"); C = px.pivot(index="date", columns="symbol", values="close")
cal = C.index[C["NIFTY50"].notna() & (C.notna().sum(axis=1) > 300)]; O, C = O.loc[cal], C.loc[cal]
tv = sql("SELECT symbol, date, turnover_lacs FROM nse_universe_history WHERE date >= '2021-03-01' AND series IN ('EQ', 'BE')")
tv["date"] = pd.to_datetime(tv.date); V = tv.drop_duplicates(["date", "symbol"]).pivot(index="date", columns="symbol", values="turnover_lacs").reindex(index=cal, columns=C.columns)
ADT = V.rolling(20, min_periods=15).median() / 100
jump = (C / C.ffill().shift(1) - 1).abs() > 0.35
late = (ev.b.dt.hour * 60 + ev.b.dt.minute) > 15 * 60 + 30
day = ev.b.dt.tz_localize(None).dt.normalize()
i = cal.searchsorted(day.values, side="left"); same = (i < len(cal)) & (cal.values[np.minimum(i, len(cal) - 1)] == day.values)
ev["i"] = i + (same & late.values)
ev = ev[ev.symbol.isin(C.columns)]
col = {s: k for k, s in enumerate(C.columns)}; o, c, ad, jm = O.values, C.values, ADT.values, jump.values

def window(hold):
    e = ev[ev.i + 1 + hold < len(cal)].copy(); k = e.symbol.map(col).values; t = e.i.values
    prev = np.maximum(t - 1, 0)
    e["ret"] = (o[t + 1 + hold, k] / o[t + 1, k] - 1) * 100
    e["adt"], e["px"] = ad[prev, k], c[prev, k]
    e["bad"] = np.array([jm[a:a + hold + 2, j].any() for a, j in zip(t, k)])
    e = e[(e.adt >= 5) & (e.px >= 15) & ~e.bad & e.ret.notna()]
    e["week"] = pd.Series(cal[e.i.values], index=e.index).dt.to_period("W-FRI").dt.start_time
    return e

def cohorts(e):
    out = []
    for (w, pe), g in e.groupby(["week", "pe"]):
        if len(g) < 25: continue
        lo, hi = g.v.quantile([.2, .8]); m = g.ret.mean()
        out.append((w, pe, len(g), g.ret[g.v >= hi].mean() - m, g.ret[g.v <= lo].mean() - m, g.src.iloc[0]))
    return pd.DataFrame(out, columns=["week", "pe", "n", "H1", "H2", "src"])

def nw(x, lag=1):
    x = np.asarray(x, float); n = len(x)
    if n < 3: return np.nan
    d = x - x.mean(); s = d @ d / n + 2 * sum((1 - L / (lag + 1)) * (d[L:] @ d[:-L]) / n for L in range(1, lag + 1))
    return x.mean() / np.sqrt(s / n)

line = lambda n, k: f"{n:34s} weeks {len(k):3d} | top fifth {k.H1.mean():+.2f}% (t {nw(k.H1):+.2f}) | bottom fifth {k.H2.mean():+.2f}% (t {nw(k.H2):+.2f})"
print("values with a filing time", n0, "| without financials", n1, "| within 75 days", len(ev), "| sessions", len(cal), cal[0].date(), cal[-1].date())
e5 = window(5); k = cohorts(e5)
print("eligible events", len(e5), "by period", e5.groupby(e5.pe.dt.date).size().to_dict())
print(line("PRIMARY, 5 sessions", k))
early = k.pe.dt.year <= 2023
print(line("  2021-2023", k[early])); print(line("  2024-2026", k[~early]))
t = {"H1": nw(k.H1), "H2": -nw(k.H2)}; order = sorted(t, key=t.get, reverse=True); ok = True
for h, bar in zip(order, (1.96, 1.645)):
    s = 1 if h == "H1" else -1
    ok = ok and t[h] >= bar
    p = ok and s * k[h][early].mean() > 0 and s * k[h][~early].mean() > 0 and (h == "H2" or k.H1.mean() > 0.30)
    print(h, "LOW-DATA" if len(k) < 20 else "PASS" if p else "FAIL", f"(needs t {bar}, has {t[h]:+.2f})")
print("descriptive:")
print(f"  top fifth net of 0.30% {k.H1.mean() - .3:+.2f}%, of 0.50% {k.H1.mean() - .5:+.2f}%")
for pe, g in k.groupby("pe"): print(line(f"  period {pe.date()}", g))
print(line("  as first published only", k[k.src == "filing"])); print(line("  Rs 50 crore names", cohorts(e5[e5.adt >= 50])))
k21 = cohorts(window(21)); print(line("  21 sessions (overlapping, lag 4)", k21), f"| lag-4 t {nw(k21.H1, 4):+.2f} {nw(k21.H2, 4):+.2f}")
