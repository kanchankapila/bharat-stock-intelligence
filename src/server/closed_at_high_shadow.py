#!/usr/bin/env python3
"""Closed-at-the-high follow-through: forward shadow test (AF-20261217-12).

Day D: a stock closes AT its high on a gain of at least 4.95%. Buy at the D+1 open only if it opens less than 4.9%
up (a bigger gap is probably locked at the band), sell at the D+2 open. Found after the fact in a 2021-2026 study
(research/out/af-20261217-12/), so it is a hypothesis; rules, power and verdict are fixed by
docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md and hashed into app_settings['closed_at_high_shadow_protocol'].
Research only: it changes no score and no call. A session is graded once, when its D+2 open exists, and stored.

    python closed_at_high_shadow.py              # read-only report
    python closed_at_high_shadow.py --persist    # freeze the protocol, append newly gradeable sessions to app_settings
    python closed_at_high_shadow.py --json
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

PROTOCOL_KEY = "closed_at_high_shadow_protocol"
REPORT_KEY = "closed_at_high_shadow"
TIERS = ("25", "5")

PROTOCOL = {
    "version": 1,
    "preregistration": "docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md",
    "ledger": "AF-20261217-12",
    "start_date": "2026-12-17",
    "source": "nse_universe_history, series EQ; a session is a date with at least session_min_rows EQ rows",
    "session_min_rows": 1000,
    "calendar": "union of bhavcopy and stock_ohlcv dates with >= session_min_rows rows",
    "grading": {"rule": "grade D once D, D+1 and D+2 are all in the bhavcopy, or once D is max_wait_sessions old "
                        "(then a missing bar is unpriced); graded once and never recomputed",
                "max_wait_sessions": 12},
    "event": {"min_prior_rows": 250, "max_abs_return": 0.35, "min_gain": 0.0495,
              "rule": "close >= high AND close/prev_close - 1 >= min_gain AND |that| <= max_abs_return"},
    "adt": {"definition": "mean turnover_lacs over the 20 prior rows (min 15), excluding day D",
            "tier_lacs": {"25": 2500.0, "5": 500.0}},
    "entry": {"rule": "D+1 open, only when D+1 open / D+1 prev_close - 1 < max_gap", "max_gap": 0.049},
    "trade_return": "(D+1 close / D+1 open) x (D+2 open / D+2 prev_close) - 1; D+1 and D+2 must be the symbol's next "
                    "two sessions; D+1 return and D+1 open-to-close both within max_abs_return",
    "benchmark": "same-session equal-weight mean trade_return over every row with >= 250 prior rows, a valid D, "
                 "ADT >= Rs 5 cr and a valid D+1 bar",
    "cost_round_trip_pct": 0.30,
    "primary": {"tier": "25", "metric": "per event-day: mean(trade_return - cost) over entered trades minus benchmark",
                "test": "two-sided t over event-days, n-1 df", "alpha": 0.05},
    "futility_event_days": 120,
    "verdict_event_days": 500,
    "pass": "first 500 event-days: p < 0.05 AND mean > 0 AND mean net-minus-NIFTY50 > 0 AND positive in at least "
            "half of calendar years holding >= 30 event-days",
    "retire": "first 120 event-days: mean <= 0",
    "descriptive_only": ["tier 5", "gross excess", "net minus NIFTY50"],
}

# The after-the-fact study the rule came from (2021-01..2026-12-16). Not part of the frozen protocol.
IN_SAMPLE = {
    "window": "2021-01-01..2026-12-16, 1,225 graded sessions",
    "note": "found after the fact; about 16 cuts were looked at, so treat |t| below ~3.2 as unconvincing",
    "tiers": {
        "25": {"events": 1206, "event_days": 586, "symbols": 303, "gross_excess": 0.679, "t": 3.86,
               "net_vs_nifty": 0.394, "t_net_vs_nifty": 2.14, "hit_rate_after_cost": 52.9,
               "by_year": {"2022": 1.02, "2023": 0.53, "2024": 0.83, "2025": 0.46, "2026": 0.57}},
        "5": {"events": 2780, "event_days": 904, "symbols": 605, "gross_excess": 0.494, "t": 3.03,
              "net_vs_nifty": 0.229, "t_net_vs_nifty": 1.37, "hit_rate_after_cost": 52.7,
              "by_year": {"2022": 0.23, "2023": 0.37, "2024": 0.52, "2025": 0.36, "2026": 0.96}},
    },
    "context": "Every other 'made a high' event (20-day, 52-week, all-time, top-20 gainer) was slightly NEGATIVE the "
               "next day (-0.1% to -0.2% vs the universe), consistent with 1-day mean reversion.",
}


class ProtocolDrift(RuntimeError):
    pass


def sessions_of(bh: pd.DataFrame, min_rows: int) -> pd.DatetimeIndex:
    n = bh.groupby("date").symbol.nunique()
    return pd.DatetimeIndex(sorted(n[n >= min_rows].index))


def build_frame(bh: pd.DataFrame, p: dict = PROTOCOL, sessions: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """One row per (symbol, session) with the event flag, ADT tiers, D+1 gap and the D+1 open -> D+2 open return."""
    e, tiers = p["event"], p["adt"]["tier_lacs"]
    if sessions is None:
        sessions = sessions_of(bh, p["session_min_rows"])
    df = bh[bh.date.isin(sessions)].sort_values(["symbol", "date"]).reset_index(drop=True)
    df["si"] = df.date.map({d: i for i, d in enumerate(sessions)})
    g = df.groupby("symbol", sort=False)
    df["ret"] = df.close / df.prev_close - 1
    df["bad"] = df.ret.abs() > e["max_abs_return"]
    df["n_prior"] = g.cumcount()
    df["adt_lacs"] = g.turnover_lacs.transform(lambda s: s.shift(1).rolling(20, min_periods=15).mean())
    n1 = g[["si", "open", "close", "prev_close", "bad"]].shift(-1)
    n2 = g[["si", "open", "prev_close"]].shift(-2)
    oc1 = n1.close / n1.open - 1
    ok1 = (n1.si == df.si + 1) & (n1.bad == False) & (oc1.abs() <= e["max_abs_return"])  # noqa: E712
    # NSE's prev_close is raw: a split on D+2 with no recorded factor is a basis change, not a loss
    ok2 = ok1 & (n2.si == df.si + 2) & ((n2.open / n2.prev_close - 1).abs() <= e["max_abs_return"])
    df["d1_ok"] = ok1
    df["gap1"] = np.where(ok1, n1.open / n1.prev_close - 1, np.nan)
    df["oo"] = np.where(ok2, (1 + oc1) * (n2.open / n2.prev_close) - 1, np.nan)
    base = (df.n_prior >= e["min_prior_rows"]) & ~df.bad
    df["tier5"] = df.adt_lacs >= tiers["5"]
    df["tier25"] = df.adt_lacs >= tiers["25"]
    df["universe"] = base & df.tier5 & ok1
    df["event"] = base & df.tier5 & (df.close >= df.high) & (df.ret >= e["min_gain"])
    return df


def _status(r, max_gap: float) -> str:
    if not r.d1_ok:
        return "unpriced"
    if r.gap1 >= max_gap:
        return "skipped_gap"
    return "unpriced_exit" if pd.isna(r.oo) else "entered"


def grade_session(f: pd.DataFrame, d: pd.Timestamp, nifty_oo: float | None, p: dict = PROTOCOL) -> dict:
    day = f[f.date == d]
    bench = float(day.loc[day.universe, "oo"].mean())
    cost = p["cost_round_trip_pct"] / 100
    events = []
    for r in day[day.event].itertuples():
        events.append({"symbol": r.symbol, "ret_pct": round(r.ret * 100, 2), "close": float(r.close),
                       "adt_cr": round(r.adt_lacs / 100, 1), "tier": "25" if r.tier25 else "5",
                       "gap1_pct": None if pd.isna(r.gap1) else round(r.gap1 * 100, 2),
                       "oo_pct": None if pd.isna(r.oo) else round(r.oo * 100, 3),
                       "status": _status(r, p["entry"]["max_gap"])})
    tiers = {}
    for tier in TIERS:
        ent = [e for e in events if e["status"] == "entered" and (tier == "5" or e["tier"] == "25")]
        n_ev = sum(1 for e in events if tier == "5" or e["tier"] == "25")
        t = {"n_events": n_ev, "n_entered": len(ent)}
        if ent and bench == bench:
            m = float(np.mean([e["oo_pct"] for e in ent])) / 100
            t.update(gross_excess=(m - bench) * 100, net_excess=(m - cost - bench) * 100,
                     net_vs_nifty=None if nifty_oo is None or nifty_oo != nifty_oo else (m - cost - nifty_oo) * 100)
        tiers[tier] = t
    return {"session": d.date().isoformat(), "benchmark_oo_pct": None if bench != bench else bench * 100,
            "nifty_oo_pct": None if nifty_oo is None or nifty_oo != nifty_oo else nifty_oo * 100,
            "events": events, "tiers": tiers}


def sessions_to_grade(sessions: pd.DatetimeIndex, start: str, stored: set, complete: set | None = None,
                      max_wait: int = 12) -> list:
    """Sessions on or after `start`, not yet stored, whose D+2 session exists. With `complete` (sessions the bhavcopy
    holds), D, D+1 and D+2 must all be loaded, or the session must be `max_wait` sessions old (the fetcher refills a
    missed day within its 14-day look-back; after that a missing bar is graded as unpriced, never as a longer hold)."""
    s = pd.DatetimeIndex(sessions)
    return [d for i, d in enumerate(s) if d >= pd.Timestamp(start) and i + 2 < len(s)
            and d.date().isoformat() not in stored
            and (complete is None or all(x in complete for x in s[i:i + 3]) or len(s) - 1 - i >= max_wait)]


def _stats(x: np.ndarray) -> dict:
    n = len(x)
    if n < 3:
        return {"n": n, "mean": float(x.mean()) if n else None, "t": None, "p": None}
    sd = x.std(ddof=1)
    t = float(x.mean() / (sd / math.sqrt(n))) if sd > 1e-12 else float("nan")
    return {"n": n, "mean": float(x.mean()), "t": t, "p": float(2 * t_dist.sf(abs(t), n - 1)) if t == t else None}


def _tier_summary(days: list, tier: str, p: dict, primary: bool) -> dict:
    rows = [(d["session"], d["tiers"][tier]) for d in sorted(days, key=lambda d: d["session"])
            if d.get("tiers", {}).get(tier, {}).get("n_entered", 0) > 0 and "net_excess" in d["tiers"][tier]]
    x = np.array([r["net_excess"] for _, r in rows], dtype=float)
    s = _stats(x)
    s["trades"] = int(sum(r["n_entered"] for _, r in rows))
    s["gross_excess_mean"] = float(np.mean([r["gross_excess"] for _, r in rows])) if rows else None
    nv = [r["net_vs_nifty"] for _, r in rows if r.get("net_vs_nifty") is not None]
    s["net_vs_nifty_mean"] = float(np.mean(nv)) if nv else None
    years = pd.Series(x).groupby(np.array([sess[:4] for sess, _ in rows])) if rows else None
    s["by_year"] = {y: {"mean": float(v.mean()), "n": int(len(v))} for y, v in years} if rows else {}
    if not primary:
        s["status"] = "DESCRIPTIVE"
        return s
    fut, ver = p["futility_event_days"], p["verdict_event_days"]
    if s["n"] < fut:
        s["status"] = "LOW-DATA"
    elif x[:fut].mean() <= 0:
        s["status"] = f"RETIRED (futile at {fut})"
    elif s["n"] < ver:
        s["status"] = "CONTINUE"
    else:
        head = _stats(x[:ver])
        yrs = pd.Series(x[:ver]).groupby([sess[:4] for sess, _ in rows[:ver]])
        ok_years = [v.mean() > 0 for _, v in yrs if len(v) >= 30]
        nv_head = [r["net_vs_nifty"] for _, r in rows[:ver] if r.get("net_vs_nifty") is not None]
        passed = (head["p"] is not None and head["p"] < p["primary"]["alpha"] and head["mean"] > 0
                  and nv_head and float(np.mean(nv_head)) > 0 and ok_years and sum(ok_years) >= len(ok_years) / 2)
        s["status"] = "PASS" if passed else "NOT SHOWN"
    return s


def summarise(days: list, p: dict = PROTOCOL) -> dict:
    return {"primary": _tier_summary(days, "25", p, True), "tier5": _tier_summary(days, "5", p, False),
            "graded_sessions": len(days), "futility_event_days": p["futility_event_days"],
            "verdict_event_days": p["verdict_event_days"]}


def live_lists(f: pd.DataFrame, sessions: pd.DatetimeIndex, p: dict = PROTOCOL, complete: set | None = None) -> dict:
    """Events on the latest bhavcopy session (watch the next open) and on the one before (entered at the latest open).
    `calendar_latest` is the newest session on the union calendar; past `latest_session` means NSE's file for it has
    not landed yet, so the list is for an open that may already have happened."""
    calendar_latest = sessions[-1].date().isoformat()
    if complete is not None:
        sessions = pd.DatetimeIndex([d for d in sessions if d in complete])
    out = {"latest_session": sessions[-1].date().isoformat(), "calendar_latest": calendar_latest,
           "candidates": [], "in_trade": [],
           "in_trade_formed": sessions[-2].date().isoformat() if len(sessions) > 1 else None}
    for r in f[(f.date == sessions[-1]) & f.event].sort_values("adt_lacs", ascending=False).itertuples():
        out["candidates"].append({"symbol": r.symbol, "ret_pct": round(r.ret * 100, 2), "close": float(r.close),
                                  "adt_cr": round(r.adt_lacs / 100, 1), "tier": "25" if r.tier25 else "5",
                                  "max_entry_price": round(r.close * (1 + p["entry"]["max_gap"]), 2)})
    if len(sessions) > 1:
        nxt = f[f.date == sessions[-1]].set_index("symbol")
        for r in f[(f.date == sessions[-2]) & f.event].sort_values("adt_lacs", ascending=False).itertuples():
            gap = None if pd.isna(r.gap1) else round(r.gap1 * 100, 2)
            entered = r.d1_ok and r.gap1 < p["entry"]["max_gap"]
            row = {"symbol": r.symbol, "ret_pct": round(r.ret * 100, 2), "adt_cr": round(r.adt_lacs / 100, 1),
                   "tier": "25" if r.tier25 else "5", "gap1_pct": gap,
                   "status": "entered" if entered else ("skipped_gap" if r.d1_ok else "unpriced")}
            if entered and r.symbol in nxt.index:
                n = nxt.loc[r.symbol]
                row.update(entry_open=float(n.open), last_close=float(n.close),
                           open_to_close_pct=round((n.close / n.open - 1) * 100, 2))
            out["in_trade"].append(row)
    return out


def load_bhav(con, since: str) -> pd.DataFrame:
    from db_compat import iter_rows
    bh = pd.DataFrame(list(iter_rows(
        con, "SELECT u.symbol, u.date::text, CASE WHEN f.factor > 0 AND abs(ln(u.open / (u.prev_close * f.factor))) "
             "< abs(ln(u.open / u.prev_close)) THEN u.prev_close * f.factor ELSE u.prev_close END, "
             "u.open, u.high, u.low, u.close, u.turnover_lacs FROM nse_universe_history u "
             "LEFT JOIN ohlcv_adjustment_factors f ON f.symbol = u.symbol AND f.ex_date = u.date "
             "WHERE u.series = 'EQ' AND u.date >= ? AND u.prev_close > 0 AND u.open > 0 AND u.close > 0", (since,))),
        columns=["symbol", "date", "prev_close", "open", "high", "low", "close", "turnover_lacs"])
    bh["date"] = pd.to_datetime(bh["date"])
    return bh.drop_duplicates(["symbol", "date"])


def load_ohlcv_sessions(con, since: str, min_rows: int) -> set:
    """The platform's own trading calendar, so a day missing from the bhavcopy is a hole, not a skipped session."""
    rows = con.execute("SELECT date::text FROM stock_ohlcv WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 "
                       "GROUP BY date HAVING count(*) >= ?", (since, min_rows)).fetchall()
    return {pd.Timestamp(r[0]) for r in rows}


def load_nifty_open(con, since: str) -> pd.Series:
    rows = con.execute("SELECT date::text, open FROM stock_ohlcv WHERE symbol = 'NIFTY50' AND date >= ? "
                       "AND COALESCE(is_suspect, 0) = 0 AND open > 0", (since,)).fetchall()
    return pd.Series({pd.Timestamp(d): float(o) for d, o in rows}, dtype=float)


def nifty_oo_for(nifty_open: pd.Series, sessions: pd.DatetimeIndex, d: pd.Timestamp) -> float | None:
    i = sessions.get_loc(d)
    a, b = nifty_open.get(sessions[i + 1]), nifty_open.get(sessions[i + 2])
    return None if a is None or b is None else b / a - 1


def run(con, persist: bool = False, protocol: dict = PROTOCOL) -> dict:
    h, same = F.ensure_protocol(con, PROTOCOL_KEY, protocol, freeze=persist)
    if not same:
        raise ProtocolDrift(f"code hash {h} differs from the frozen protocol in app_settings['{PROTOCOL_KEY}']; "
                            "a changed rule is a new arm, not a continuation")
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (REPORT_KEY,)).fetchone()
    stored = json.loads(row[0])["sessions"] if row else []
    anchor = max([protocol["start_date"]] + [d["session"] for d in stored])
    # 800 calendar days (~550 sessions): the 250-prior-row rule then matches the full-history study
    since = (pd.Timestamp(anchor) - pd.Timedelta(days=800)).strftime("%Y-%m-%d")
    bh = load_bhav(con, since)
    complete = set(sessions_of(bh, protocol["session_min_rows"]))
    sessions = pd.DatetimeIndex(sorted(complete | load_ohlcv_sessions(con, since, protocol["session_min_rows"])))
    f = build_frame(bh, protocol, sessions)
    nifty = load_nifty_open(con, since)
    done = {d["session"] for d in stored}
    ready = sessions_to_grade(sessions, protocol["start_date"], done, complete, protocol["grading"]["max_wait_sessions"])
    new = [grade_session(f, d, nifty_oo_for(nifty, sessions, d), protocol) for d in ready]
    days = sorted(stored + new, key=lambda d: d["session"])
    pending = [d.date().isoformat() for d in sessions
               if d >= pd.Timestamp(protocol["start_date"]) and d not in ready and d.date().isoformat() not in done]
    out = {"protocol_hash": h, "protocol": protocol, "in_sample": IN_SAMPLE,
           "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "summary": summarise(days, protocol), "live": live_lists(f, sessions, protocol, complete),
           "pending": pending, "sessions": days}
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
        print(f"[closed-at-high] PROTOCOL DRIFT: {e}", file=sys.stderr)
        return 2
    finally:
        con.close()
    if a.json:
        print(json.dumps(rep, indent=2))
        return 0
    s, live = rep["summary"]["primary"], rep["live"]
    f = lambda x: "n/a" if x is None else f"{x:+.3f}"  # noqa: E731
    print(f"[closed-at-high] forward from {PROTOCOL['start_date']}: {rep['summary']['graded_sessions']} graded sessions | "
          f"Rs25cr {s['status']} event-days={s['n']} net excess {f(s['mean'])}% t {f(s['t'])} | "
          f"candidates for the open after {live['latest_session']}: {len(live['candidates'])} | "
          f"waiting {len(rep['pending'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
