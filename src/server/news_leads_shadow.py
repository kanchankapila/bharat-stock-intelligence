#!/usr/bin/env python3
"""Two leads from the 2026-12-28 news study, tested forward (AF-20261228-10).

results_fall: a stock that falls 3% or more against the market on its results keeps lagging for 10 sessions (an avoid
rule, not a short). mf_futures: the week after domestic institutions raise their long share of index futures is better
for NIFTY 50. Both were found after the fact in research/out/news-combinations-20261228/, so both are hypotheses. The
rules, sample sizes and bars are fixed by docs/audits/2026-12-28-news-leads-shadow-preregistration.md and hashed into
app_settings['news_leads_shadow_protocol']. Research only: no score and no call reads this.

    python news_leads_shadow.py              # read-only report
    python news_leads_shadow.py --persist    # freeze the protocol, append newly closed windows to app_settings
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

import numpy as np
import pandas as pd
from scipy.stats import ttest_ind

import forward_test_report as F
from signal_eval import calibrated_nw

PROTOCOL_KEY = "news_leads_shadow_protocol"
REPORT_KEY = "news_leads_shadow"

PROTOCOL = {
    "version": 1,
    "preregistration": "docs/audits/2026-12-28-news-leads-shadow-preregistration.md",
    "ledger": "AF-20261228-10",
    "start_date": "2026-12-29",
    "min_symbols": 1000,
    "max_wait_sessions": 12,
    "results_fall": {
        "event": "first NSE results filing of a (symbol, period) with period_end within 100 days before it; a broadcast at "
                 "or after 15:30 IST or on a closed day belongs to the next session",
        "max_period_age_days": 100, "max_reaction": -0.03, "adt_floor": 5e7, "adt_sessions": 20, "adt_min_sessions": 15,
        "hold_sessions": 10, "max_abs_day": 0.35, "max_abs_return": 0.60, "locked_gap": 0.045,
        "return": "open of the next session to the close 10 sessions after the event, minus the mean of every stock with "
                  "median 20-session traded value of Rs 5 cr or more; stocks locked at the entry open are left out",
        "test": "mean per ISO week of entry, calibrated Newey-West with 2 lagged weeks, one-sided (below zero)",
        "futility_weeks": 30, "verdict_weeks": 80, "alpha": 0.05},
    "mf_futures": {
        "signal": "change over 5 published files in DII fut_idx_long / (fut_idx_long + fut_idx_short), kind 'oi', newest "
                  "file dated before the entry session", "change_files": 5, "max_file_age_days": 7,
        "hold_sessions": 5,
        "return": "NIFTY 50 open of the entry session to the close 4 sessions later, one window every 5 sessions",
        "test": "mean after a rise above the threshold minus mean after the rest, Welch, one-sided (above zero)",
        # median of the 1,225 changes in the files of 2021-01 to 2026-12-24
        "threshold": 0.0014994, "futility_windows": 100, "verdict_windows": 250, "min_side": 20, "alpha": 0.05},
}


class ProtocolDrift(RuntimeError):
    pass


def event_index(broadcast_ist: pd.Timestamp, sessions: pd.DatetimeIndex) -> int:
    """The session whose close first contains the news; len(sessions) when it has not happened yet."""
    day = broadcast_ist.normalize()
    i = int(sessions.searchsorted(day))
    late = broadcast_ist.hour * 60 + broadcast_ist.minute >= 930
    return i + 1 if late and i < len(sessions) and sessions[i] == day else i


def grade_results(symbols, k: int, bars: dict[str, pd.DataFrame], r: dict) -> dict:
    """One event session. `bars` holds session-by-symbol frames of open, high, low, close and volume."""
    o, h, l, c, v = (bars[x] for x in ("open", "high", "low", "close", "volume"))
    n = r["hold_sessions"]
    lo = k - r["adt_sessions"] + 1
    adt = (c.iloc[lo:k + 1] * v.iloc[lo:k + 1]).median().where(c.iloc[lo:k + 1].count() >= r["adt_min_sessions"])
    liquid = adt >= r["adt_floor"]
    day = c.iloc[k] / c.iloc[k - 1] - 1
    day = day.where(day.abs() <= r["max_abs_day"])
    reaction = day - day[liquid].mean()
    fwd = c.iloc[k + n] / o.iloc[k + 1] - 1
    fwd = fwd.where(fwd.abs() <= r["max_abs_return"])
    gap = o.iloc[k + 1] / c.iloc[k] - 1
    locked = (h.iloc[k + 1] == l.iloc[k + 1]) | ((gap >= r["locked_gap"]) & (o.iloc[k + 1] >= h.iloc[k + 1] * 0.9999))
    market = float(fwd[liquid].mean())
    out = {"session": c.index[k].date().isoformat(), "entry": c.index[k + 1].date().isoformat(),
           "market_pct": None if market != market else round(market * 100, 3), "filers": 0, "events": [], "unpriced": 0, "locked": 0}
    for s in sorted(symbols):
        if s not in c.columns or not liquid[s]:
            continue
        out["filers"] += 1
        if not reaction[s] <= r["max_reaction"]:
            continue
        if locked[s]:
            out["locked"] += 1
        elif pd.isna(fwd[s]):
            out["unpriced"] += 1
        else:
            out["events"].append({"symbol": s, "reaction_pct": round(float(reaction[s]) * 100, 2),
                                  "excess_pct": round((float(fwd[s]) - market) * 100, 3)})
    return out


def summarise_results(days: list[dict], r: dict) -> dict:
    rows = [(d["entry"], e["excess_pct"]) for d in sorted(days, key=lambda d: d["entry"]) for e in d["events"]]
    out = {"events": len(rows), "weeks": 0, "mean_pct": None, "t": None, "p_one_sided": None, "verdict": "LOW-DATA"}
    if not rows:
        return out
    f = pd.DataFrame(rows, columns=["entry", "x"])
    weekly = f.groupby(pd.to_datetime(f.entry).dt.to_period("W")).x.mean()
    out.update(weeks=len(weekly), mean_pct=float(weekly.mean()), lagged_pct=float((f.x < 0).mean() * 100))
    if len(weekly) >= r["futility_weeks"] and weekly.iloc[:r["futility_weeks"]].mean() >= 0:
        out["verdict"] = "RETIRED (futile)"
    elif len(weekly) >= r["verdict_weeks"]:
        s = calibrated_nw(weekly.iloc[:r["verdict_weeks"]], 2)
        p = s["p_cal"] / 2 if s["mean"] < 0 else 1 - s["p_cal"] / 2
        out.update(t=s["t_nw"], p_one_sided=p, verdict="PASS" if p < r["alpha"] else "NOT SHOWN")
    return out


def signal_series(long_share: pd.Series, r: dict) -> pd.Series:
    return long_share.sort_index().diff(r["change_files"]).dropna()


def grade_window(k: int, sessions: pd.DatetimeIndex, nifty: pd.DataFrame, signal: pd.Series, r: dict) -> dict:
    out = {"entry": sessions[k].date().isoformat(), "change": None, "rising": None, "ret_pct": None}
    j = int(signal.index.searchsorted(sessions[k])) - 1
    if j < 0 or (sessions[k] - signal.index[j]).days > r["max_file_age_days"]:
        return out | {"skipped": "no recent file"}
    change = float(signal.iloc[j])
    exit_ = nifty.close.iloc[k + r["hold_sessions"] - 1]
    return out | {"file": signal.index[j].date().isoformat(), "change": round(change, 5), "rising": change > r["threshold"],
                  "ret_pct": round(float(exit_ / nifty.open.iloc[k] - 1) * 100, 3)}


def summarise_windows(windows: list[dict], r: dict) -> dict:
    w = [x for x in sorted(windows, key=lambda x: x["entry"]) if x["ret_pct"] is not None]

    def split(rows):
        return [x["ret_pct"] for x in rows if x["rising"]], [x["ret_pct"] for x in rows if not x["rising"]]
    up, rest = split(w)
    out = {"windows": len(w), "rising": len(up), "diff_pct": float(np.mean(up) - np.mean(rest)) if up and rest else None,
           "p_one_sided": None, "verdict": "LOW-DATA"}
    a, b = split(w[:r["futility_windows"]])
    if len(w) >= r["futility_windows"] and a and b and np.mean(a) <= np.mean(b):
        out["verdict"] = "RETIRED (futile)"
    elif len(w) >= r["verdict_windows"]:
        a, b = split(w[:r["verdict_windows"]])
        if min(len(a), len(b)) < r["min_side"]:
            out["verdict"] = "NOT EVALUABLE (one side too small)"
        else:
            p = float(ttest_ind(a, b, equal_var=False, alternative="greater").pvalue)
            out.update(p_one_sided=p, verdict="PASS" if p < r["alpha"] else "NOT SHOWN")
    return out


def _ts(values) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime([str(v)[:10] for v in values]))


def load_bars(con, since: pd.Timestamp) -> dict[str, pd.DataFrame]:
    cols = ("open", "high", "low", "close", "volume")
    rows = con.execute(
        "SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 "
        "AND open > 0 AND low > 0 AND close > 0 AND symbol NOT LIKE '%NIFTY%' AND symbol NOT LIKE '%BEES'",
        (since.date().isoformat(),)).fetchall()
    f = pd.DataFrame([tuple(x) for x in rows], columns=["symbol", "date", *cols])
    f["date"] = _ts(f.date)
    f[list(cols)] = f[list(cols)].astype(float)
    return {c: f.pivot(index="date", columns="symbol", values=c) for c in cols}


def load_filings(con, since: pd.Timestamp, r: dict) -> pd.DataFrame:
    rows = con.execute(
        "SELECT symbol, period_end, min(broadcast_ts) FROM nse_results_filings WHERE symbol IS NOT NULL "
        "AND broadcast_ts IS NOT NULL GROUP BY symbol, period_end HAVING min(broadcast_ts) >= ?",
        ((since - pd.Timedelta(days=10)).date().isoformat(),)).fetchall()
    f = pd.DataFrame([tuple(x) for x in rows], columns=["symbol", "period_end", "ts"])
    f["ts"] = pd.to_datetime(f.ts, utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    age = (f.ts - pd.to_datetime(f.period_end.astype(str))).dt.days
    return f[(age >= 0) & (age <= r["max_period_age_days"])]


def grade(con, p: dict, stored: dict) -> dict:
    start = pd.Timestamp(p["start_date"])
    sessions = F.load_sessions(con)
    r, m = p["results_fall"], p["mf_futures"]
    first = int(sessions.searchsorted(start))
    days, windows = list(stored.get("days", [])), list(stored.get("windows", []))

    done = {d["session"] for d in days}
    todo = [k for k in range(first, len(sessions) - r["hold_sessions"]) if sessions[k].date().isoformat() not in done]
    if todo:
        since = sessions[max(todo[0] - r["adt_sessions"] - 1, 0)]
        bars = {c: x.reindex(sessions[sessions >= since]) for c, x in load_bars(con, since).items()}
        offset = len(sessions) - len(bars["close"])
        full = bars["close"].count(axis=1) >= p["min_symbols"]
        filings = load_filings(con, since, r)
        at = {}
        for f in filings.itertuples():
            at.setdefault(event_index(f.ts, sessions), set()).add(f.symbol)
        for k in todo:
            i = k - offset
            waited = len(sessions) - 1 - (k + r["hold_sessions"]) >= p["max_wait_sessions"]
            if not waited and not full.iloc[[i - 1, i, i + 1, i + r["hold_sessions"]]].all():
                continue
            days.append(grade_results(at.get(k, ()), i, bars, r))

    done = {w["entry"] for w in windows}
    entries = [k for k in range(first, len(sessions) - m["hold_sessions"] + 1, m["hold_sessions"])
               if sessions[k].date().isoformat() not in done]
    if entries:
        n = pd.DataFrame([tuple(x) for x in con.execute(
            "SELECT date, open, close FROM stock_ohlcv WHERE symbol = 'NIFTY50' AND date >= ? ORDER BY date",
            (p["start_date"],)).fetchall()], columns=["date", "open", "close"])
        nifty = n.set_index(_ts(n.date))[["open", "close"]].astype(float).reindex(sessions)
        s = con.execute("SELECT trade_date, fut_idx_long, fut_idx_short FROM nse_participant_positions WHERE kind = 'oi' "
                        "AND client_type = 'DII' AND fut_idx_long + fut_idx_short > 0 ORDER BY trade_date").fetchall()
        share = pd.Series([float(x[1]) / (float(x[1]) + float(x[2])) for x in s], index=_ts([x[0] for x in s]))
        signal = signal_series(share, m)
        for k in entries:
            w = grade_window(k, sessions, nifty, signal, m)
            if w["ret_pct"] == w["ret_pct"]:
                windows.append(w)
    return {"days": sorted(days, key=lambda d: d["session"]), "windows": sorted(windows, key=lambda w: w["entry"])}


def run(con, persist: bool = False, protocol: dict = PROTOCOL) -> dict:
    h, same = F.ensure_protocol(con, PROTOCOL_KEY, protocol, freeze=persist)
    if not same:
        raise ProtocolDrift(f"code hash {h} differs from the frozen protocol in app_settings['{PROTOCOL_KEY}']; "
                            "a changed rule is a new test, not a continuation")
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (REPORT_KEY,)).fetchone()
    data = grade(con, protocol, json.loads(row[0]) if row else {})
    out = {"protocol_hash": h, "start_date": protocol["start_date"],
           "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "summary": {"results_fall": summarise_results(data["days"], protocol["results_fall"]),
                       "mf_futures": summarise_windows(data["windows"], protocol["mf_futures"])}, **data}
    if persist:
        con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                    'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"',
                    (REPORT_KEY, json.dumps(out, allow_nan=False)))
    con.commit()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--persist", action="store_true", help=f"upsert app_settings['{REPORT_KEY}']")
    a = ap.parse_args(argv)
    from db_compat import connect
    con = connect()
    try:
        rep = run(con, a.persist)
    except ProtocolDrift as e:
        print(f"[news-leads] PROTOCOL DRIFT: {e}", file=sys.stderr)
        return 2
    finally:
        con.close()
    print(f"[news-leads] forward from {rep['start_date']}: {json.dumps(rep['summary'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
