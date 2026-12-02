"""N1 news next-day, N2 sector-relative 5d return, N3 delivery trend. Pre-registered:
docs/audits/2026-12-02-retest-preregistration.md. Read-only. Run from the repo root."""
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import psycopg2

sys.path.insert(0, os.path.join("src", "server"))
from db_compat import database_url  # noqa: E402

COST = 0.30  # % round trip
T_BAR = 2.5
TAG_RE = re.compile(r"^[A-Z][A-Z0-9&\-]{1,19}$")


def q(sql, params=None):
    dsn = database_url().replace("postgresql+psycopg2://", "postgresql://", 1)
    with psycopg2.connect(dsn, options="-c default_transaction_read_only=on -c statement_timeout=900000",
                          application_name="claude-retest-20261202") as c:
        return pd.read_sql(sql, c, params=params)


def panel():
    px = q("""SELECT symbol, date, open, close, volume FROM stock_ohlcv
              WHERE date >= '2023-11-01' AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0""")
    px["date"] = pd.to_datetime(px["date"])
    n = px.groupby("date").symbol.nunique()
    px = px[px.date.isin(n[n >= 1000].index)].sort_values(["symbol", "date"])
    g = px.groupby("symbol")
    px["adt"] = (px.close * px.volume).groupby(px.symbol).transform(lambda x: x.rolling(20, min_periods=20).median()) / 1e7
    px["o1"], px["c1"], px["o2"], px["o6"] = g.open.shift(-1), g.close.shift(-1), g.open.shift(-2), g.open.shift(-6)
    px["r_h1"] = (px.c1 / px.o1 - 1) * 100
    px["r_oo"] = (px.o2 / px.o1 - 1) * 100
    px["r_h5"] = (px.o6 / px.o1 - 1) * 100
    for c in ("r_h1", "r_oo", "r_h5"):
        px.loc[px[c].abs() > 50, c] = np.nan
    px["ret5"] = g.close.pct_change(5)
    px["elig"] = (px.adt >= 10) & (px.close >= 20)
    return px


def grade(df, sig, ret, step=1, label=""):
    d = df[df.elig & df[sig].notna() & df[ret].notna()]
    dates = sorted(d.date.unique())[::step]
    rows = []
    for dt in dates:
        x = d[d.date == dt]
        if len(x) < 30:
            continue
        ic = x[sig].rank().corr(x[ret].rank())
        k = max(len(x) // 10, 1)
        s = x.sort_values(sig)
        rows.append((dt, ic, s[ret].tail(k).mean(), s[ret].head(k).mean(), x[ret].mean(), len(x)))
    r = pd.DataFrame(rows, columns=["date", "ic", "top", "bot", "uni", "n"])
    if len(r) < 10:
        return f"{label}: only {len(r)} dates, NOT EVALUABLE"

    def t(v):
        v = v.dropna()
        return v.mean() / (v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 2 and v.std() > 0 else float("nan")
    h = len(r) // 2
    ic, tic = r.ic.mean(), t(r.ic)
    a, b = r.ic[:h].mean(), r.ic[h:].mean()
    tail = "top" if ic > 0 else "bot"
    ex = r[tail] - COST - r.uni
    order = abs(tic) >= T_BAR and np.sign(a) == np.sign(b) == np.sign(ic)
    book = ex.mean() > 0 and t(ex) >= 2
    return (f"{label}: dates {len(r)} ({str(r.date.iloc[0])[:10]}..{str(r.date.iloc[-1])[:10]}), median n {int(r.n.median())}\n"
            f"  IC {ic:+.4f} (t {tic:+.2f}), halves {a:+.4f} / {b:+.4f}, positive {int((r.ic > 0).sum())}/{len(r)}\n"
            f"  {tail}-decile long net {COST}% minus universe {ex.mean():+.3f}% (t {t(ex):+.2f}); gross tail {r[tail].mean():+.3f}% vs uni {r.uni.mean():+.3f}%\n"
            f"  ORDERING {'PASS' if order else 'FAIL'} | BOOK {'PASS' if book else 'FAIL'}")


def news_signal(px, source):
    if source == "items":
        raw = q("""SELECT symbols_json, sentiment_score,
                          (GREATEST(published_at, fetched_at) AT TIME ZONE 'Asia/Kolkata')::date AS d
                   FROM news_sentiment_items
                   WHERE symbols_json IS NOT NULL AND symbols_json NOT IN ('', '[]') AND sentiment_score IS NOT NULL
                     AND GREATEST(published_at, fetched_at) >= '2026-08-01' AND GREATEST(published_at, fetched_at) < '2026-12-02'""")
        known = set(q("SELECT symbol FROM nse_stocks").symbol)
        out = []
        for sj, sc, d in raw.itertuples(index=False):
            try:
                syms = json.loads(sj) if isinstance(sj, str) else sj
            except Exception:
                continue
            if not isinstance(syms, list):
                continue
            for s in syms:
                if isinstance(s, str):
                    u = s.strip().upper()
                    if TAG_RE.match(u) and u in known:
                        out.append((u, d, sc))
        n = pd.DataFrame(out, columns=["symbol", "d", "sent"])
    else:
        n = q("""SELECT symbol, (published_at AT TIME ZONE 'Asia/Kolkata')::date AS d, sentiment_score AS sent
                 FROM news_symbol_link WHERE published_at >= '2026-08-01' AND published_at < '2026-12-02'
                   AND sentiment_score IS NOT NULL""")
    n = n.groupby(["symbol", "d"]).sent.mean().reset_index()
    n["d"] = pd.to_datetime(n.d)
    sessions = pd.Series(sorted(px.date.unique()))
    idx = np.searchsorted(sessions.values, n.d.values, side="right") - 1
    n = n[idx >= 0].copy()
    n["date"] = sessions.values[idx[idx >= 0]]
    n = n.groupby(["symbol", "date"]).sent.mean().reset_index()
    return px.merge(n, on=["symbol", "date"], how="inner")


def main():
    px = panel()
    print(f"panel rows {len(px):,}, sessions {px.date.nunique()}, last {px.date.max().date()}")

    print("\n===== N1 news next-day (corrected tags, news_sentiment_items) =====")
    nn = news_signal(px, "items")
    print(grade(nn, "sent", "r_h1", label="N1 next open-to-close"))
    print(grade(nn, "sent", "r_oo", label="N1 next open-to-open"))
    print("\n----- secondary, not graded: old news_symbol_link tags -----")
    nl = news_signal(px, "link")
    print(grade(nl, "sent", "r_h1", label="link next open-to-close"))
    print(grade(nl, "sent", "r_oo", label="link next open-to-open"))

    w = px[px.date >= "2024-01-01"].copy()
    sec = q("SELECT symbol, sector FROM nse_stocks WHERE sector IS NOT NULL")
    w = w.merge(sec, on="symbol", how="left")
    e = w[w.elig & w.ret5.notna() & w.sector.notna()]
    cnt = e.groupby(["date", "sector"]).symbol.transform("count")
    med = e.groupby(["date", "sector"]).ret5.transform("median")
    w.loc[e.index[cnt >= 5], "rel5"] = (e.ret5 - med)[cnt >= 5] * 100
    print("\n===== N2 sector-relative 5d return =====")
    print(grade(w, "rel5", "r_h1", label="N2 h1 open-to-close"))
    print(grade(w, "rel5", "r_h5", step=5, label="N2 h5 open-to-open, non-overlapping"))

    dv = q("SELECT symbol, date, deliv_pct FROM nse_universe_history WHERE date >= '2023-11-01' AND deliv_pct IS NOT NULL")
    dv["date"] = pd.to_datetime(dv.date)
    dv = dv.drop_duplicates(["symbol", "date"]).sort_values(["symbol", "date"])
    gg = dv.groupby("symbol").deliv_pct
    dv["dtrend"] = gg.transform(lambda x: x.rolling(5, min_periods=5).mean()) - gg.transform(lambda x: x.rolling(20, min_periods=20).mean())
    w = w.merge(dv[["symbol", "date", "dtrend"]], on=["symbol", "date"], how="left")
    print("\n===== N3 delivery trend (5d minus 20d deliv_pct) =====")
    print(grade(w, "dtrend", "r_h1", label="N3 h1 open-to-close"))
    print(grade(w, "dtrend", "r_h5", step=5, label="N3 h5 open-to-open, non-overlapping"))


if __name__ == "__main__":
    main()
