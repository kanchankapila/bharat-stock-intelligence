"""Part D of docs/audits/2026-11-26-rerun-and-opportunities-preregistration.md. Read-only.
Rebuilds screener_combo_finder.run_tier1's `tradeable` frame with the harness's own functions, then decomposes the
capitulation triple by year, liquidity tier and return definition."""
import datetime
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
os.chdir(os.path.join(ROOT, "src", "server"))
import screener_combo_finder as C  # noqa: E402
from db_compat import read_df  # noqa: E402

COST = 0.30


def tradeable_frame():
    cutoff = (datetime.date.today() - datetime.timedelta(days=C.TRAIN_LOOKBACK_DAYS)).isoformat()
    ohlcv = C._load_ohlcv(cutoff)
    close = ohlcv.pivot_table(index="date", columns="symbol", values="close").sort_index()
    volume = ohlcv.pivot_table(index="date", columns="symbol", values="volume").sort_index()
    labels = C.build_flyer_labels(close, volume)
    pre = C.compute_tier1_precursors(ohlcv)
    prev_of = C._prev_trading_day_map(list(close.index))
    labels = labels[labels["date"].isin(prev_of)].copy()
    labels["feat_date"] = labels["date"].map(prev_of)
    df = labels.merge(pre.rename(columns={"date": "feat_date"}), on=["symbol", "feat_date"], how="inner")
    oc, adtv = C._load_open_close_adtv(ohlcv)
    df = df.merge(oc[["symbol", "date", "oc_ret"]], on=["symbol", "date"], how="inner")
    df = df.merge(adtv, left_on=["symbol", "feat_date"], right_on=["symbol", "date"], how="left", suffixes=("", "_adtv"))
    px = oc.rename(columns={"date": "feat_date", "close": "feat_close"})[["symbol", "feat_date", "feat_close"]]
    df = df.merge(px, on=["symbol", "feat_date"], how="left")
    return df[(df["adtv"] >= C.MIN_ADTV) & (df["feat_close"] >= C.MIN_PRICE)].dropna(subset=["oc_ret"])


def t(x):
    x = pd.Series(x).dropna()
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 else float("nan")


def summarise(sub, uni, nifty, label):
    b = sub.groupby("date").oc_ret.mean() * 100
    mu = uni.groupby("date").oc_ret.mean().reindex(b.index) * 100
    nf = nifty.reindex(b.index)
    harness = b - C.COST_PCT - mu
    absn = b - COST
    hedged = (b - nf - COST).dropna()
    return (f"{label:<22} days {len(b):>4} sig {len(sub):>5} | harness spread {harness.mean():+.3f} (t {t(harness):+.2f})"
            f" | absolute net30 {absn.mean():+.3f} (t {t(absn):+.2f}) | minus NIFTY net30 {hedged.mean():+.3f}"
            f" (t {t(hedged):+.2f})")


def main():
    tr = tradeable_frame()
    tr["date"] = pd.to_datetime(tr["date"])
    nf = read_df("SELECT date, open, close FROM stock_ohlcv WHERE symbol = 'NIFTY50' AND open > 0")
    nf["date"] = pd.to_datetime(nf["date"])
    nifty = (nf.set_index("date").close / nf.set_index("date").open - 1) * 100
    m = tr.gap_down.astype(bool) & tr.open_eq_low.astype(bool) & tr.top_loser.astype(bool)
    sig = tr[m]
    print(f"tradeable rows {len(tr)}, days {tr.date.nunique()}, NIFTY50 days {len(nifty)}")
    print(summarise(sig, tr, nifty, "ALL"))
    for y in sorted(sig.date.dt.year.unique()):
        print(summarise(sig[sig.date.dt.year == y], tr, nifty, f"year {y}"))
    for lo, hi in [(5e7, 1e8), (1e8, 2.5e8), (2.5e8, np.inf)]:
        print(summarise(sig[(sig.adtv >= lo) & (sig.adtv < hi)], tr, nifty, f"ADTV {lo/1e7:.0f}-{hi/1e7:.0f}cr"))


if __name__ == "__main__":
    main()
