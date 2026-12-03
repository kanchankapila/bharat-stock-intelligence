#!/usr/bin/env python3
"""Combined sector-relative + delivery-trend forward shadow arm (AF-20261203-01).

Rules, power statement and verdict are fixed by docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md and
hashed into app_settings['combo_reversal_shadow_protocol']. Research only: it changes no score and no call.
A cohort is graded once, when its exit open exists, and stored; later runs never recompute it.

    python combo_reversal_shadow.py              # read-only report
    python combo_reversal_shadow.py --persist    # freeze the protocol, append newly gradeable cohorts to app_settings
    python combo_reversal_shadow.py --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

import forward_test_report as F
import signal_eval as se

PROTOCOL_KEY = "combo_reversal_shadow_protocol"
REPORT_KEY = "combo_reversal_shadow"
ARMS = ("A", "B", "C")

PROTOCOL = {
    "version": 1,
    "preregistration": "docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md",
    "start_date": "2026-12-04",
    "universe": {"min_adt_cr": 10.0, "adt_sessions": 20, "min_price": 20.0, "min_symbols_per_session": 1000,
                 "min_sector_names": 5, "lookback_calendar_days": 100},
    "signals": {"rel5": "5-session close return minus the sector median of eligible names, percent; lower is better",
                "dtrend": "mean nse_universe_history.deliv_pct over 5 sessions minus over 20; higher is better",
                "score": "mean of per-session percentile ranks of (-rel5) and dtrend, both required"},
    "cohort": {"every_sessions": 5, "entry": "next session open", "exit": "open 5 sessions after entry",
               "max_abs_return_pct": 50.0},
    "book": {"top_share": 0.10, "buffer_hold_share": 0.30},
    "arms": {"A": "rebuilt every cohort", "B": "held names stay while inside the top 30%",
             "C": "A on the score neutralised by sector, log ADT and 20-session volatility"},
    "cost_round_trip_pct": 0.30,
    "cost_basis": "charged on the share of the book that changed; the first cohort is a full build",
    "futility_cohorts": 52,
    "verdict_cohorts": 150,
    "alpha": 0.05,
    "family": "Holm over A, B, C on two-sided plain t (n-1 df) of the disjoint cohorts' net excess",
    "pass": "Holm AND mean net excess > 0 AND positive in at least half of calendar years holding >= 10 cohorts",
}


class ProtocolDrift(RuntimeError):
    pass


def formation_sessions(sessions: pd.DatetimeIndex, start: str, every: int = 5) -> list:
    """Every `every`-th session from the first session on or after `start`."""
    sessions = pd.DatetimeIndex(sessions)
    ok = np.flatnonzero(sessions >= pd.Timestamp(start))
    return [] if len(ok) == 0 else [sessions[i] for i in range(ok[0], len(sessions), every)]


def build_scores(px: pd.DataFrame, sectors: pd.DataFrame, deliv: pd.DataFrame, p: dict = PROTOCOL) -> pd.DataFrame:
    """One row per eligible (symbol, date); score and score_n are NaN where a signal is missing."""
    u = p["universe"]
    px = px.sort_values(["symbol", "date"]).copy()
    g = px.groupby("symbol")
    px["adt"] = (px.close * px.volume).groupby(px.symbol).transform(
        lambda x: x.rolling(u["adt_sessions"], min_periods=u["adt_sessions"]).median()) / 1e7
    px["ret5"] = g.close.pct_change(5)
    px["vol20"] = g.close.pct_change().groupby(px.symbol).transform(lambda x: x.rolling(20, min_periods=15).std())
    px["elig"] = (px.adt >= u["min_adt_cr"]) & (px.close >= u["min_price"])
    df = px.merge(sectors, on="symbol", how="left")

    d = deliv.sort_values(["symbol", "date"]).copy()
    gd = d.groupby("symbol").deliv_pct
    d["dtrend"] = (gd.transform(lambda x: x.rolling(5, min_periods=5).mean())
                   - gd.transform(lambda x: x.rolling(20, min_periods=20).mean()))
    df = df.merge(d[["symbol", "date", "dtrend"]], on=["symbol", "date"], how="left")

    e = df[df.elig & df.ret5.notna() & df.sector.notna()]
    cnt = e.groupby(["date", "sector"]).symbol.transform("count")
    med = e.groupby(["date", "sector"]).ret5.transform("median")
    df["rel5"] = np.nan
    ok = cnt >= u["min_sector_names"]
    df.loc[e.index[ok], "rel5"] = ((e.ret5 - med)[ok]) * 100

    # Every eligible name stays (the benchmark is all eligible names with a return); only those holding both
    # signals get a score.
    base = df[df.elig].copy().reset_index(drop=True)
    has = base.rel5.notna() & base.dtrend.notna()
    base["score"] = np.nan
    base["score_n"] = np.nan
    base["log_adt"] = np.log(base.adt)
    ra = base[has].groupby("date").rel5.rank(pct=True, ascending=False)
    rb = base[has].groupby("date").dtrend.rank(pct=True)
    base.loc[has, "score"] = (ra + rb) / 2
    base.loc[has, "score_n"] = se.neutralize(base[has], "score", groups=["sector"], controls=["log_adt", "vol20"])
    return base


def pick_books(day: pd.DataFrame, prev: dict, p: dict = PROTOCOL) -> dict:
    q, hold = p["book"]["top_share"], p["book"]["buffer_hold_share"]
    out = {}
    for arm, col, hq in (("A", "score", None), ("B", "score", hold), ("C", "score_n", None)):
        g = day.dropna(subset=[col])
        out[arm] = se.select_book(g, col, q=q, side="top", prev=prev.get(arm), hold_q=hq) if len(g) else set()
    return out


def grade_cohort(day: pd.DataFrame, ret: pd.Series, prev: dict, p: dict = PROTOCOL) -> dict:
    """day: formation-session rows (symbol, elig, score, score_n); ret: symbol -> entry-to-exit open return, percent."""
    uni = ret.reindex(day.loc[day.elig, "symbol"]).dropna()
    universe = float(uni.mean()) if len(uni) else float("nan")
    out = {}
    for arm, held in pick_books(day, prev, p).items():
        r = ret.reindex(sorted(held)).dropna()
        turnover = 1.0 if not prev.get(arm) else len(held - prev[arm]) / max(len(held), 1)
        gross = float(r.mean()) if len(r) else float("nan")
        net = gross - turnover * p["cost_round_trip_pct"]
        out[arm] = {"holdings": sorted(held), "n": len(held), "n_priced": int(len(r)), "turnover": turnover,
                    "gross": gross, "net": net, "universe": universe, "excess": net - universe}
    return out


def pending_formations(forms: list, sessions: pd.DatetimeIndex, stored: set) -> tuple[list, list]:
    """(ready to grade, waiting for the exit open). A formation at index i needs session i+6."""
    pos = {s: i for i, s in enumerate(pd.DatetimeIndex(sessions))}
    todo = [f for f in forms if f.date().isoformat() not in stored]
    return ([f for f in todo if pos[f] + 6 < len(pos)], [f for f in todo if pos[f] + 6 >= len(pos)])


def has_signals(day: pd.DataFrame) -> bool:
    return bool(day["score"].notna().any())


def last_holdings(cohorts: list) -> dict:
    """The book carried into the next cohort: the last GRADED cohort's holdings (no_signal cohorts are skipped)."""
    graded = [c for c in cohorts if "arms" in c]
    return {a: set(graded[-1]["arms"][a]["holdings"]) for a in ARMS} if graded else {}


def _arm_stats(ex: np.ndarray) -> dict:
    n = len(ex)
    if n < 3:
        return {"n": n, "mean": float(ex.mean()) if n else None, "t": None, "p": None}
    sd = ex.std(ddof=1)
    t = float(ex.mean() / (sd / math.sqrt(n))) if sd > 1e-12 else float("nan")
    return {"n": n, "mean": float(ex.mean()), "t": t, "p": float(2 * t_dist.sf(abs(t), n - 1)) if t == t else None}


def summarise(cohorts: list, p: dict = PROTOCOL) -> dict:
    fut, ver = p["futility_cohorts"], p["verdict_cohorts"]
    cohorts = sorted((c for c in cohorts if "arms" in c), key=lambda c: c["formed"])
    arms, pvals = {}, {}
    for arm in ARMS:
        ex = np.array([c["arms"][arm]["excess"] for c in cohorts], dtype=float)
        ex = ex[~np.isnan(ex)]
        s = _arm_stats(ex)
        s["futile_at_52"] = bool(len(ex) >= fut and ex[:fut].mean() <= 0)
        s["n_verdict"] = min(len(ex), ver)
        head = _arm_stats(ex[:ver]) if len(ex) >= ver else None
        pvals[arm] = head["p"] if head and head["p"] is not None else 1.0
        years = pd.Series(ex[:ver]).groupby(pd.to_datetime([c["formed"] for c in cohorts][: len(ex)][:ver]).year)
        yrs = [(v.mean() > 0) for _, v in years if len(v) >= 10]
        s["years_positive"] = f"{sum(yrs)}/{len(yrs)}"
        s["_years_ok"] = bool(yrs) and sum(yrs) >= len(yrs) / 2
        arms[arm] = s
    holm = dict(zip(ARMS, se.holm([pvals[a] for a in ARMS], alpha=p["alpha"])))
    for arm, s in arms.items():
        if s["n"] < fut:
            s["status"] = "LOW-DATA"
        elif s["futile_at_52"]:
            s["status"] = "RETIRED (futile at 52)"
        elif s["n"] < ver:
            s["status"] = "CONTINUE"
        else:
            head = _arm_stats(np.array([c["arms"][arm]["excess"] for c in cohorts][:ver], dtype=float))
            s["status"] = "PASS" if (holm[arm] and head["mean"] > 0 and s["_years_ok"]) else "NOT SHOWN"
        s.pop("_years_ok")
    return {"cohorts": len(cohorts), "futility_cohorts": fut, "verdict_cohorts": ver, "arms": arms}


def load_inputs(con, p: dict = PROTOCOL):
    u = p["universe"]
    since = (pd.Timestamp(p["start_date"]) - pd.Timedelta(days=u["lookback_calendar_days"])).strftime("%Y-%m-%d")
    px = pd.DataFrame([tuple(r) for r in con.execute(
        "SELECT symbol, date::text, open, close, volume FROM stock_ohlcv "
        "WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0", (since,)).fetchall()],
        columns=["symbol", "date", "open", "close", "volume"])
    px["date"] = pd.to_datetime(px["date"])
    n = px.groupby("date").symbol.nunique()
    px = px[px.date.isin(n[n >= u["min_symbols_per_session"]].index)]
    sectors = pd.DataFrame([tuple(r) for r in con.execute(
        "SELECT symbol, sector FROM nse_stocks WHERE sector IS NOT NULL").fetchall()], columns=["symbol", "sector"])
    deliv = pd.DataFrame([tuple(r) for r in con.execute(
        "SELECT symbol, date::text, deliv_pct FROM nse_universe_history WHERE date >= ? AND deliv_pct IS NOT NULL",
        (since,)).fetchall()], columns=["symbol", "date", "deliv_pct"])
    deliv["date"] = pd.to_datetime(deliv["date"])
    deliv = deliv.drop_duplicates(["symbol", "date"])
    return px, sectors, deliv


def run(con, persist: bool = False, protocol: dict = PROTOCOL) -> dict:
    h, same = F.ensure_protocol(con, PROTOCOL_KEY, protocol, freeze=persist)
    if not same:
        raise ProtocolDrift(f"code hash {h} differs from the frozen protocol in app_settings['{PROTOCOL_KEY}']; "
                            "a changed rule is a new arm, not a continuation")
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (REPORT_KEY,)).fetchone()
    stored = json.loads(row[0])["cohorts"] if row else []
    px, sectors, deliv = load_inputs(con, protocol)
    sessions = pd.DatetimeIndex(sorted(px.date.unique()))
    forms = formation_sessions(sessions, protocol["start_date"], protocol["cohort"]["every_sessions"])
    ready, waiting = pending_formations(forms, sessions, {c["formed"] for c in stored})
    new = []
    if ready:
        scores = build_scores(px, sectors, deliv, protocol)
        opens = px.pivot(index="date", columns="symbol", values="open")
        pos = {s: i for i, s in enumerate(sessions)}
        prev = last_holdings(stored)
        cap = protocol["cohort"]["max_abs_return_pct"]
        for f in ready:
            entry, exit_ = sessions[pos[f] + 1], sessions[pos[f] + 6]
            ret = (opens.loc[exit_] / opens.loc[entry] - 1) * 100
            ret = ret.where(ret.abs() <= cap)
            day = scores[scores.date == f]
            if day.empty or not has_signals(day):
                new.append({"formed": f.date().isoformat(), "status": "no_signal"})
                continue
            arms = grade_cohort(day, ret, prev, protocol)
            new.append({"formed": f.date().isoformat(), "entry": entry.date().isoformat(),
                        "exit": exit_.date().isoformat(), "arms": arms})
            prev = {a: set(arms[a]["holdings"]) for a in ARMS}
    cohorts = sorted(stored + new, key=lambda c: c["formed"])
    graded = [c for c in cohorts if "arms" in c]
    out = {"protocol_hash": h, "start_date": protocol["start_date"],
           "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
           "no_signal_cohorts": len(cohorts) - len(graded),
           "summary": summarise(graded, protocol) if graded else {"cohorts": 0, "arms": {}},
           "pending": [f.date().isoformat() for f in waiting], "cohorts": cohorts}
    if persist:
        con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                    'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"',
                    (REPORT_KEY, json.dumps(out)))
    con.commit()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--persist", action="store_true", help=f"upsert app_settings['{REPORT_KEY}']")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    from db_compat import connect
    con = connect()
    try:
        rep = run(con, a.persist)
    except ProtocolDrift as e:
        print(f"[combo-shadow] PROTOCOL DRIFT: {e}", file=sys.stderr)
        return 2
    finally:
        con.close()
    if a.json:
        print(json.dumps(rep, indent=2))
        return 0
    s = rep["summary"]
    f = lambda x: "n/a" if x is None else f"{x:+.3f}"
    parts = [f"{arm} {v['status']} n={v['n']} mean {f(v['mean'])}% t {f(v['t'])}" for arm, v in s["arms"].items()]
    print(f"[combo-shadow] forward from {rep['start_date']}: {s['cohorts']} graded cohorts | "
          + " | ".join(parts) + f" | waiting {len(rep['pending'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
