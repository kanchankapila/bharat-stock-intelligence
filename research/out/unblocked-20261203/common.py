"""Shared panel + harness gate. Pre-registered: docs/audits/2026-12-03-unblocked-measurements-preregistration.md.
Read-only. Run from the repo root."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join("src", "server"))
import signal_eval as se  # noqa: E402,F401
from db_compat import connect  # noqa: E402

COST = 0.30
con = connect()
con.execute("SET TRANSACTION READ ONLY")
con.execute("SET LOCAL statement_timeout = '600s'")


def q(sql, params=()):
    return pd.DataFrame([dict(r) for r in con.execute(sql, params).fetchall()])


def load_px(start):
    px = q("SELECT symbol, date::text AS date, open, close, volume FROM stock_ohlcv "
           "WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0", (start,))
    px["date"] = pd.to_datetime(px["date"])
    for c in ("open", "close", "volume"):
        px[c] = px[c].astype(float)
    n = px.groupby("date").symbol.nunique()
    px = px[px.date.isin(n[n >= 1000].index)].sort_values(["symbol", "date"]).reset_index(drop=True)
    px["adt"] = (px.close * px.volume).groupby(px.symbol).transform(lambda x: x.rolling(20, min_periods=20).median()) / 1e7
    px["elig"] = (px.adt >= 10) & (px.close >= 20)
    return px


def add_forward(px, hs=(1, 5)):
    g = px.groupby("symbol")
    px["o1"] = g.open.shift(-1)
    for h in hs:
        px[f"r_h{h}"] = (g.open.shift(-(1 + h)) / px.o1 - 1) * 100
        px.loc[px[f"r_h{h}"].abs() > 50, f"r_h{h}"] = np.nan
    return px


def harness_gate(px, start, h=5):
    rng = np.random.default_rng(0)
    cand = px[px[f"r_h{h}"].notna() & (px.date >= "2026-07-01") & (px.date <= "2026-11-20")]
    sample = cand.iloc[rng.choice(len(cand), 30, replace=False)]
    bad = 0
    for r in sample.itertuples():
        rows = con.execute("SELECT open FROM stock_ohlcv WHERE symbol = ? AND date > ? AND COALESCE(is_suspect, 0) = 0 "
                           "AND open > 0 AND close > 0 AND date IN (SELECT date FROM stock_ohlcv WHERE date >= ? "
                           "GROUP BY date HAVING count(*) >= 1000) ORDER BY date LIMIT ?",
                           (r.symbol, r.date.strftime("%Y-%m-%d"), start, h + 1)).fetchall()
        exp = (float(rows[h][0]) / float(rows[0][0]) - 1) * 100 if len(rows) == h + 1 else np.nan
        if not (abs(exp - getattr(r, f"r_h{h}")) < 1e-9):
            bad += 1
    print(f"HARNESS GATE: {30 - bad}/30 panel forward returns equal independent SQL -> {'PASS' if bad == 0 else 'FAIL'}")
    if bad:
        sys.exit("harness gate failed; candidates not read")
