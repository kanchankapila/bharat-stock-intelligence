#!/usr/bin/env python3
"""Read-only. Does a corrected technical score rank stocks any worse, or better, than the live one?

Input: the CSV from technical_score_arms.ts. Protocol and pass rules, fixed before the first run:
docs/audits/2026-12-25-technical-score-replay-2-preregistration.md

    backend-python/venv/Scripts/python.exe scripts/research/technical_score_replay.py <arms.csv> [--returns]

Without --returns it prints only how well BASE reproduces the stored scores, and reads no price after the score.
With it, it stops before reading a return when that agreement is under MIN_FIDELITY.
"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from blend_walkforward import _blend_row, _normalize_to_100_series  # noqa: E402
from measure_blend_arms import tstat  # noqa: E402
from unified_ranker import ENGINE_TO_SCORE_COL, REGIME_WEIGHTS  # noqa: E402

ARMS = ["BASE", "FIX"]
MIN_ADT_CR = 5
MIN_FIDELITY = 0.90
MIN_NAMES = 50
HORIZONS = (5, 10, 21)


def recent_mean(arms: pd.DataFrame, sessions: int) -> pd.DataFrame:
    """_get_technical_scores averages signal_score from the third session before today on, over the rows present."""
    out = {a: arms.pivot(index="date", columns="symbol", values=a).sort_index()
           .rolling(sessions, min_periods=1).mean().stack() for a in ARMS}
    return pd.DataFrame(out).rename_axis(["date", "symbol"])


def blend(day: pd.DataFrame, technical: pd.Series, regime: str) -> pd.Series:
    weights = REGIME_WEIGHTS.get(str(regime).upper(), REGIME_WEIGHTS["SIDEWAYS"])
    norm = {e: _normalize_to_100_series(day[c]) for e, c in ENGINE_TO_SCORE_COL.items() if weights.get(e)}
    norm["technical"] = _normalize_to_100_series(technical)
    return pd.Series([_blend_row({e: s.loc[i] for e, s in norm.items()}, weights) for i in day.index], index=day.index)


def per_date(day: pd.DataFrame, tech: pd.DataFrame) -> dict:
    row = {}
    for arm in ARMS:
        t = tech[arm].reindex(day["symbol"]).set_axis(day.index)
        for name, score in (("alone", t), ("blend", blend(day, t, day["regime"].iloc[0]))):
            for h in HORIZONS:
                x = pd.DataFrame({"s": score, "r": day[f"r{h}"], "adt": day["adt"]}).dropna()
                x = x[x["adt"] >= MIN_ADT_CR]
                row[(name, h, arm)] = (x["s"].rank().corr(x["r"].rank())
                                       if len(x) >= MIN_NAMES and x["s"].nunique() > 3 else np.nan)
    return row


def report(ic: pd.DataFrame) -> pd.DataFrame:
    half = ic.index[len(ic) // 2]
    lines = []
    for name in ("alone", "blend"):
        for h in HORIZONS:
            for arm in ARMS[1:]:
                ref = "BASE"
                d = (ic[(name, h, arm)] - ic[(name, h, ref)]).dropna()
                parts = {"all": d, "first": d[d.index < half], "second": d[d.index >= half]}
                line = {"score": name, "h": h, "arm": arm, "versus": ref, "ic_arm": ic[(name, h, arm)].mean(),
                        "ic_ref": ic[(name, h, ref)].mean(), "dates": len(d)}
                for k, v in parts.items():
                    line[f"delta_{k}"] = v.mean()
                    # Every h-th date only, so the return windows do not overlap.
                    line[f"t_{k}"] = tstat(v.values[::h])
                lines.append(line)
    return pd.DataFrame(lines)


def fidelity(con, arms: pd.DataFrame) -> float:
    """Share of rows since 2026-12-22, not both zero, where BASE equals the stored score."""
    stored = pd.DataFrame([dict(r) for r in con.execute(
        "SELECT symbol, date, signal_score FROM technical_signals WHERE date >= '2026-12-22'").fetchall()],
        columns=["symbol", "date", "signal_score"])
    stored["date"] = pd.to_datetime(stored["date"])
    m = stored.merge(arms, on=["date", "symbol"])
    nz = m[(m["signal_score"].fillna(0) != 0) | (m["BASE"] != 0)]
    share = float((nz["signal_score"] == nz["BASE"]).mean())
    print(f"fidelity since 2026-12-22: {(m['signal_score'] == m['BASE']).mean():.1%} of {len(m):,} rows equal, "
          f"{share:.1%} of the {len(nz):,} that are not both zero")
    print(nz[nz["signal_score"] != nz["BASE"]].head(40)[["date", "symbol", "signal_score", "BASE"]].to_string(index=False))
    for a in ARMS:
        print(f"{a:5s} non-zero {(arms[a] != 0).mean():.1%}  negative {(arms[a] < 0).mean():.1%}")
    print(f"FIX differs from BASE on {(arms['BASE'] != arms['FIX']).mean():.2%} of {len(arms):,} rows")
    return share


def main():
    from db_compat import connect
    arms = pd.read_csv(sys.argv[1])
    arms["date"] = pd.to_datetime(arms["date"])
    con = connect()
    con.execute("SET TRANSACTION READ ONLY")
    con.execute("SET LOCAL statement_timeout = '180s'")
    since = str(arms["date"].min().date())

    share = fidelity(con, arms)
    if "--returns" not in sys.argv:
        return
    if not share >= MIN_FIDELITY:
        raise SystemExit("INVALID: BASE does not reproduce the stored scores, so no return is read")

    cols = [c for e, c in ENGINE_TO_SCORE_COL.items()]
    ur = pd.DataFrame([dict(r) for r in con.execute(
        "SELECT symbol, (generated_at AT TIME ZONE 'Asia/Kolkata')::date AS d, generated_at, regime, "
        + ", ".join(cols) + " FROM unified_recommendations_history WHERE generated_at >= ?", (since,)).fetchall()])
    last = ur.groupby("d")["generated_at"].transform("max")
    ur = ur[ur["generated_at"] == last].copy()
    ur["d"] = pd.to_datetime(ur["d"])
    ur[cols] = ur[cols].apply(pd.to_numeric, errors="coerce")

    px = pd.DataFrame([dict(r) for r in con.execute(
        "SELECT symbol, date, open, close, volume FROM stock_ohlcv WHERE date >= CAST(? AS date) - 45 "
        "AND COALESCE(is_suspect,0)=0 AND open > 0 AND close > 0 ORDER BY symbol, date", (since,)).fetchall()])
    px["date"] = pd.to_datetime(px["date"])
    opens = px.pivot(index="date", columns="symbol", values="open").astype(float)
    closes = px.pivot(index="date", columns="symbol", values="close").astype(float)
    value = (closes * px.pivot(index="date", columns="symbol", values="volume").astype(float)) / 1e7
    adt = value.rolling(20, min_periods=10).mean()
    fwd = {h: (closes.shift(-h) / opens.shift(-1) - 1).clip(-0.4, 0.4) for h in HORIZONS}

    # An evening ranking on a session reads that session and the three before it; on a closed day, three.
    tech = {True: recent_mean(arms, 4), False: recent_mean(arms, 3)}
    rows = {}
    for d, day in ur.groupby("d"):
        # An evening ranking reads the last session on or before its own date.
        s = [x for x in closes.index if x <= d]
        if not s or s[-1] not in tech[True].index.get_level_values(0):
            continue
        s = s[-1]
        day = day.reset_index(drop=True)
        for h in HORIZONS:
            day[f"r{h}"] = fwd[h].loc[s].reindex(day["symbol"]).values
        day["adt"] = adt.loc[s].reindex(day["symbol"]).values
        rows[d] = per_date(day, tech[s == d].loc[s])
    ic = pd.DataFrame(rows).T.sort_index()
    print(f"{len(ic)} ranking dates {ic.index[0].date()}..{ic.index[-1].date()}")
    with pd.option_context("display.width", 220, "display.max_columns", 30, "display.float_format", "{:+.4f}".format):
        print(report(ic).to_string(index=False))


if __name__ == "__main__":
    main()
