"""AF-20261217-12. Run from the repo root.

Next-day event study: does making a new high on day D predict D+1? Read-only, raw NSE EQ bhavcopy.

Pre-registered grid (written before results): 10 event cells, primary outcome = D+1 open->close excess over the
same-day liquid equal-weight universe, t over dates, Bonferroni over 10 cells (|t| >= 2.81).
"""
import sys
import numpy as np
import pandas as pd
import psycopg2

sys.path.insert(0, "src/server")
from db_compat import database_url  # noqa: E402

COST = 0.0030
BONF_T = 2.81

conn = psycopg2.connect(database_url().replace("postgresql+psycopg2://", "postgresql://"))
conn.set_session(readonly=True)
df = pd.read_sql(
    "SELECT date, symbol, prev_close, open, high, low, close, turnover_lacs, deliv_pct "
    "FROM nse_universe_history WHERE series='EQ' AND prev_close > 0 AND open > 0 AND close > 0 "
    "ORDER BY symbol, date", conn)
conn.close()
df["date"] = pd.to_datetime(df["date"])
print(f"rows {len(df):,}  symbols {df.symbol.nunique():,}  sessions {df.date.nunique()}")

sessions = np.sort(df.date.unique())
sess_idx = {d: i for i, d in enumerate(sessions)}
df["si"] = df.date.map(sess_idx)

g = df.groupby("symbol", sort=False)
df["ret"] = df.close / df.prev_close - 1
df["bad"] = df.ret.abs() > 0.35
# return index chained from NSE's own prev_close, so split/bonus seams do not fake or hide highs
df["idx"] = (1 + df.ret.where(~df.bad, 0.0)).groupby(df.symbol).cumprod()
df["idx_high"] = df.idx / df.close * df.high
df["n_prior"] = g.cumcount()
for n, name in [(20, "h20"), (250, "h250")]:
    df[f"prior_{name}"] = df.groupby("symbol").idx_high.transform(lambda s: s.shift(1).rolling(n, min_periods=n).max())
df["prior_ath"] = df.groupby("symbol").idx_high.transform(lambda s: s.shift(1).cummax())
df["adt20"] = df.groupby("symbol").turnover_lacs.transform(lambda s: s.shift(1).rolling(20, min_periods=15).mean())
df["deliv20"] = df.groupby("symbol").deliv_pct.transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
rng = (df.high - df.low).replace(0, np.nan)
df["close_loc"] = (df.close - df.low) / rng

# next session for the same symbol, only if it IS the next market session
nxt = g[["si", "open", "close", "prev_close", "bad"]].shift(-1)
nxt2 = g[["si", "open", "prev_close"]].shift(-2)
ok1 = (nxt.si == df.si + 1) & (nxt.bad == False)  # noqa: E712
ok2 = ok1 & (nxt2.si == df.si + 2)
df["oc"] = np.where(ok1, nxt.close / nxt.open - 1, np.nan)
df["cc"] = np.where(ok1, nxt.close / nxt.prev_close - 1, np.nan)
df["oo"] = np.where(ok2, (nxt.close / nxt.open) * (nxt2.open / nxt2.prev_close) - 1, np.nan)
df.loc[df.oc.abs() > 0.35, ["oc", "cc", "oo"]] = np.nan

u = df[(df.n_prior >= 250) & ~df.bad & (df.adt20 >= 500) & df.oc.notna()].copy()  # Rs 5 cr ADT floor
# upper-band close: closed at the day's high on a band-sized gain; untradeable next open in practice
u["upper_band"] = (u.close >= u.high) & (u.ret >= 0.0495)
for col in ["oc", "cc", "oo"]:
    u[f"x_{col}"] = u[col] - u.groupby("date")[col].transform("mean")
u["oc_dec"] = u.groupby("date").oc.rank(pct=True)
u["top_gainer"] = u.groupby("date").ret.rank(ascending=False, method="first") <= 20
u["vol_surge"] = u.turnover_lacs > 2 * u.adt20
u["deliv_up"] = u.deliv_pct > u.deliv20
u["new20"] = u.idx_high > u.prior_h20
u["new52"] = u.idx_high > u.prior_h250
u["newath"] = u.idx_high > u.prior_ath
u["strong_close"] = u.close_loc >= 0.9
nb = ~u.upper_band
print(f"graded universe: {len(u):,} stock-days, {u.date.nunique()} dates, {u.symbol.nunique()} symbols")

cells = {
    "new 20d high, strong close": u.new20 & u.strong_close & nb,
    "new 20d high, weak close": u.new20 & ~u.strong_close & nb,
    "new 52w high, strong close": u.new52 & u.strong_close & nb,
    "new 52w high, weak close": u.new52 & ~u.strong_close & nb,
    "all-time high, strong close": u.newath & u.strong_close & nb,
    "all-time high, weak close": u.newath & ~u.strong_close & nb,
    "new 52w high + volume >2x": u.new52 & u.vol_surge & nb,
    "new 52w high + delivery up": u.new52 & u.deliv_up & nb,
    "top-20 gainer of the day": u.top_gainer & nb,
    "upper-band close (reported apart)": u.upper_band,
}


def tstat(daily):
    daily = daily.dropna()
    return daily.mean(), daily.mean() / (daily.std(ddof=1) / np.sqrt(len(daily))), len(daily)


def grade(mask, frame):
    e = frame[mask]
    if e.empty:
        return None
    by_day = e.groupby("date")
    xm, xt, nd = tstat(by_day.x_oc.mean())
    oo_m, oo_t, _ = tstat(by_day.x_oo.mean())
    cc_m, cc_t, _ = tstat(by_day.x_cc.mean())
    raw_net = by_day.oc.mean().mean() - COST
    top, bot = (e.oc_dec > 0.9).mean(), (e.oc_dec <= 0.1).mean()
    return dict(n=len(e), days=nd, x_oc=xm * 100, t_oc=xt, x_oo=oo_m * 100, t_oo=oo_t, x_cc=cc_m * 100, t_cc=cc_t,
                raw_oc_net=raw_net * 100, top_dec=top * 100, bot_dec=bot * 100)


pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
for label, frame in [("ALL, ADT >= Rs 5 cr", u), ("ADT >= Rs 25 cr", u[u.adt20 >= 2500])]:
    rows = {k: grade(m.reindex(frame.index, fill_value=False), frame) for k, m in cells.items()}
    out = pd.DataFrame({k: v for k, v in rows.items() if v}).T
    out["bonf"] = np.where(out.t_oc.abs() >= BONF_T, "PASS", "")
    print(f"\n=== {label}: D+1 entry at open. x_* = excess over same-day universe, % per event-day ===")
    print(out.round(3).to_string())

nx = g[["open", "prev_close"]].shift(-1).reindex(u.index)
u["gap1"] = nx.open / nx.prev_close - 1   # known at the D+1 open
e = u[u.upper_band]
yr = e.date.dt.year
print("upper-band events", len(e))
for lab, f in [("all", e), ("D+1 gap < 2%", e[e.gap1 < 0.02]), ("D+1 gap 2-4.9%", e[(e.gap1 >= 0.02) & (e.gap1 < 0.049)]),
               ("D+1 gap >= 4.9%", e[e.gap1 >= 0.049]), ("ADT>=25cr, gap<4.9%", e[(e.adt20 >= 2500) & (e.gap1 < 0.049)])]:
    m, t, n = tstat(f.groupby("date").x_oo.mean())
    mo, to, _ = tstat(f.groupby("date").x_oc.mean())
    yrs = " ".join(f"{y}:{f[f.date.dt.year == y].groupby('date').x_oo.mean().mean()*100:+.2f}" for y in range(2022, 2027))
    raw = (f.groupby("date").oo.mean().mean() - COST) * 100
    print(f"{lab:22s} n={len(f):5d} days={n:4d} x_oo {m*100:+.3f}% t={t:+.2f} | x_oc {mo*100:+.3f}% t={to:+.2f} | raw_oo_net {raw:+.3f}% | {yrs}")
