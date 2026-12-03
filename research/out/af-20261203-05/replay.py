"""AF-20261203-05/-08: old (HEAD) vs new _merge_deep_history growth columns. Read-only."""
import random, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server")); sys.path.insert(0, str(HERE))
import feature_engineering as new
import feature_engineering_before as old  # recreate: git show 61574aa3:src/server/feature_engineering.py > this folder/feature_engineering_before.py
from db_compat import connect, read_df

c = connect(); c.execute("SET default_transaction_read_only = on")
syms = [r[0] for r in c.execute("SELECT symbol FROM feature_store WHERE timeframe='D' AND date=(SELECT MAX(date) FROM feature_store) ORDER BY symbol").fetchall()]
sample = random.Random(20261203).sample(syms, int(sys.argv[1]) if len(sys.argv) > 1 else 200)
idx = pd.DatetimeIndex(pd.to_datetime([r[0] for r in c.execute(
    "SELECT DISTINCT date FROM stock_ohlcv WHERE symbol='NIFTY50' AND date >= CURRENT_DATE - 504 ORDER BY date").fetchall()]), name="date")
COLS = ("trailing_pe", "earnings_yield", "price_to_book", "rev_growth", "eps_growth", "delivery_pct", "insider_buy_pct_90d")
def deduped(q, col):  # the old one-row-per-period rule applied to the new source, to separate source from basis
    m = q.assign(_c=(q.statement != "consolidate").astype(int)).sort_values(["period_end", "_c"]).drop_duplicates("period_end")
    return new._quarterly_yoy(m, col) if m[col].notna().any() else pd.DataFrame(columns=["period_end", "growth"])

fixed = new._same_basis_yoy
parts = []
for s in sample:
    base = pd.DataFrame(np.nan, index=idx, columns=list(COLS))
    a = old.FeatureEngineer()._merge_deep_history(base.copy(), s)
    b = new.FeatureEngineer()._merge_deep_history(base.copy(), s)
    new._same_basis_yoy = deduped
    m = new.FeatureEngineer()._merge_deep_history(base.copy(), s)
    new._same_basis_yoy = fixed
    for col in COLS:
        x, y, z = (pd.to_numeric(f[col]).astype(float) for f in (a, b, m))
        parts.append(pd.DataFrame({"symbol": s, "date": idx, "col": col, "old": x.values, "new": y.values,
                                   "source_only": z.values}))
d = pd.concat(parts)
d["same"] = np.isclose(d.old, d.new, rtol=1e-3, atol=1e-6, equal_nan=True)
d["period"] = np.where(d.date < "2026-11-29", "before 11-29", "from 11-29")
t = d.groupby(["col", "period"]).apply(lambda g: pd.Series({
    "cells": len(g), "changed": int((~g.same).sum()), "gained": int((g.old.isna() & g.new.notna()).sum()),
    "lost": int((g.old.notna() & g.new.isna()).sum()), "old_filled": round(g.old.notna().mean(), 4),
    "new_filled": round(g.new.notna().mean(), 4)}), include_groups=False)
print(f"{len(sample)} symbols, {len(idx)} sessions to {idx.max().date()}"); print(t.to_string())
last = d[(d.date == idx.max()) & d.col.isin(["rev_growth", "eps_growth"])]
print("latest session changed:", last.groupby("col").apply(lambda g: int((~g.same).sum()), include_groups=False).to_dict())
eq = lambda p, q: np.isclose(p, q, rtol=1e-3, atol=1e-6, equal_nan=True)
ch = d[~d.same].copy()
ch["cause"] = np.where(ch.date >= "2026-11-29", "new quarter window",
              np.where(~eq(ch.old, ch.source_only), "source (Dalalos vs MarketsMojo)", "same-basis fix"))
print("--- cause of changed cells ---"); print(ch.groupby(["col", "cause"]).size().to_string() if len(ch) else "none")
g = d[d.col.isin(["rev_growth", "eps_growth"])]
print("symbols with any change before 11-29:", ch[ch.date < "2026-11-29"].symbol.nunique(), "of", len(sample))
ch.to_csv(HERE / "replay_changes.csv", index=False)
