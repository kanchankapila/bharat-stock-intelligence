"""JSON for the Swing Lab and the stock chart's structure overlay (AF-20261207-05). Read-only.

    python price_lab_report.py --symbol RELIANCE   one stock: recent bars, structure snapshot, setups fired
    python price_lab_report.py --scan              setups firing on the latest bar across the liquid universe

Setups and structure come from price_setups.py. None of them has a measured edge (AF-20261207-08:
0 of 23 pass), so this output is labelled as hypotheses, never as picks.
"""
import argparse
import json
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from db_compat import read_df
import price_setups as ps

INDEX_SYMBOL = "NIFTY50"
LOOKBACK_DAYS = 760          # calendar days: enough for the 252-day high plus the 260-bar warm-up
CHART_BARS = 250
RECENT_SETUP_BARS = 120
MIN_ADT = 5e7                # Rs 5 crore trailing 60-day mean traded value, as in the study


def _bars(symbols=None):
    sql = ("SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv "
           "WHERE date >= ? AND open > 0 AND close > 0")
    params = [date.today() - timedelta(days=LOOKBACK_DAYS)]
    if symbols:
        sql += " AND symbol = ?"
        params.append(symbols)
    df = read_df(sql + " ORDER BY symbol, date", tuple(params))
    df["date"] = pd.to_datetime(df["date"])
    return df.drop_duplicates(["symbol", "date"], keep="last")


def _nifty():
    d = _bars(INDEX_SYMBOL)
    return d.set_index("date")["close"] if len(d) else None


def _frame(g):
    return g.set_index("date").sort_index()[["open", "high", "low", "close", "volume"]].astype(float)


def symbol_report(symbol):
    g = _bars(symbol)
    if g.empty:
        return {"symbol": symbol, "error": "no stored daily bars"}
    df = _frame(g)
    dates = [d.strftime("%Y-%m-%d") for d in df.index]
    snap = ps.structure_snapshot(df)
    first = max(0, len(df) - CHART_BARS)
    setups = ps.swing_setups(df, _nifty()) if len(df) > ps.MIN_HISTORY else {}
    recent = []
    for name, (sig, stop) in setups.items():
        for i in np.nonzero(sig)[0]:
            if i >= len(df) - RECENT_SETUP_BARS:
                recent.append({"date": dates[i], "setup": name, "close": float(df["close"].iloc[i]), "stop": float(stop[i])})
    recent.sort(key=lambda r: r["date"], reverse=True)
    keep = lambda i: i >= first
    return {
        "symbol": symbol,
        "as_of": dates[-1],
        "bars_stored": len(df),
        "setups_evaluable": len(df) > ps.MIN_HISTORY,
        "bars": [{"date": dates[i], "open": float(r.open), "high": float(r.high), "low": float(r.low),
                  "close": float(r.close)} for i, r in enumerate(df.itertuples()) if keep(i)],
        "trend": snap["trend"],
        "events": [{**e, "date": dates[e["i"]]} for e in snap["events"] if keep(e["i"])],
        "pivots": [{**p, "date": dates[p["i"]]} for p in snap["pivots"] if keep(p["i"])],
        "zones": [{**z, "born_date": dates[z["born"]]} for z in snap["zones"]],
        "recent_setups": recent,
        "today": [r for r in recent if r["date"] == dates[-1]],
    }


def scan():
    bars = _bars()
    nifty = _nifty()
    latest = bars["date"].max()
    rows = []
    for sym, g in bars.groupby("symbol", sort=True):
        if sym == INDEX_SYMBOL or len(g) <= ps.MIN_HISTORY or g["date"].iloc[-1] != latest:
            continue
        df = _frame(g)
        adt = float((df["close"] * df["volume"]).tail(60).mean())
        if not np.isfinite(adt) or adt < MIN_ADT:
            continue
        fired = [{"setup": name, "stop": float(stop[-1])} for name, (sig, stop) in ps.swing_setups(df, nifty).items() if sig[-1]]
        if fired:
            c = float(df["close"].iloc[-1])
            rows.append({"symbol": sym, "close": c, "chg_pct": (c / float(df["close"].iloc[-2]) - 1) * 100,
                         "adt_cr": adt / 1e7, "setups": fired})
    rows.sort(key=lambda r: (-len(r["setups"]), -r["adt_cr"]))
    return {"as_of": latest.strftime("%Y-%m-%d") if pd.notna(latest) else None, "min_adt_cr": MIN_ADT / 1e7,
            "rows": rows}


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--symbol")
    g.add_argument("--scan", action="store_true")
    a = ap.parse_args(argv)
    out = scan() if a.scan else symbol_report(a.symbol.strip().upper())
    sys.stdout.write(json.dumps(out, default=float))


if __name__ == "__main__":
    main()
