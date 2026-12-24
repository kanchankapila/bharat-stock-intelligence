"""Paper test: published Buys held 10 sessions, in names trading Rs 50 crore or more a day (AF-20261225-01).

Rules, reasons and limits: docs/audits/2026-12-25-liquid-hold-shadow-preregistration.md. Everything except the population, the
holding period and the one-look verdict is forward_test_report.py's own code. Read-only apart from its app_settings rows; it
never changes a score, a label or a size.

Usage:
    python liquid_hold_shadow.py             # print the result so far
    python liquid_hold_shadow.py --persist   # freeze the rules on first run and store app_settings['liquid_hold_shadow_report']
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys

import pandas as pd

from db_compat import connect
from forward_test_report import (LONG_CLASSES, apply_protocol_start, build_panel, ensure_protocol, latest_call_per_session,
                                 load_calls, load_sessions, selective_accuracy)

PROTOCOL = {
    "version": 1,
    "start_date": "2026-12-28",
    "calls": "Buy or Strong Buy, latest call per symbol published before the entry open",
    "min_adt": 500_000_000,
    "min_names_per_date": 30,
    "entry": "next session open",
    "exit": "open 10 sessions after entry",
    "horizon": 10,
    "cost_round_trip": 0.005,
    "benchmark": "equal-weight mean of the same names on the same dates",
    "winsorise": "per date 1/99 percentile",
    "early_stop_sessions": 100,
    "early_stop": "mean excess after cost <= 0 on the first 100 graded sessions",
    "verdict_sessions": 200,
    "pass": "first 200 graded sessions: t_eff >= 2 and hit lift above its 95% interval",
}
PROTOCOL_KEY = "liquid_hold_shadow_protocol"
REPORT_KEY = "liquid_hold_shadow_report"


def _row(panel: pd.DataFrame, ret: str, cost: float) -> dict:
    p = panel.rename(columns={"unified_score": "score", ret: "fwd"})
    return selective_accuracy(p, PROTOCOL["horizon"], cost=cost, min_per_date=PROTOCOL["min_names_per_date"], flag_col="buy")[0]


def grade(panel: pd.DataFrame) -> dict:
    d = panel.assign(buy=panel["classification"].isin(LONG_CLASSES)).dropna(subset=["fwd_10", "unified_score"])
    per_date = d.groupby("date")["buy"].agg(["size", "sum"])
    dates = sorted(per_date[(per_date["size"] >= PROTOCOL["min_names_per_date"]) & (per_date["sum"] > 0)].index)
    stop_at, final_at, cost = PROTOCOL["early_stop_sessions"], PROTOCOL["verdict_sessions"], PROTOCOL["cost_round_trip"]
    used = d[d["date"].isin(dates[:final_at])]
    primary = _row(used, "fwd_10", cost)
    verdict = "LOW-DATA"
    if len(dates) >= stop_at and _row(d[d["date"].isin(dates[:stop_at])], "fwd_10", cost)["mean_excess_pct"] <= 0:
        verdict = "STOPPED"
    elif len(dates) >= final_at:
        verdict = "PASS" if primary["verdict"] == "EDGE" else "FAIL"
    buys = used[used["buy"]]
    return {"verdict": verdict, "graded_sessions": len(dates), "primary": primary, "at_0.30%": _row(used, "fwd_10", 0.003),
            "unclipped": _row(used, "raw_fwd_10", cost),
            "long_only_net_pct": float((buys.groupby("date")["raw_fwd_10"].mean().mean() - cost) * 100) if len(buys) else None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--persist", action="store_true")
    a = ap.parse_args()
    con = connect()
    h, same = ensure_protocol(con, PROTOCOL_KEY, PROTOCOL, freeze=a.persist)
    if not same:
        print(f"[liquid-hold] PROTOCOL DRIFT: code hash {h} differs from the frozen rules in app_settings.", file=sys.stderr)
        con.close()
        return 2
    sessions = load_sessions(con)
    start = PROTOCOL["start_date"]
    calls = apply_protocol_start(latest_call_per_session(load_calls(con, start), sessions), start)
    out = {"protocol_hash": h, "generated_at": datetime.datetime.now().isoformat(timespec="seconds"), "since": start,
           "sessions_with_calls": int(calls["session"].nunique())}
    if not calls.empty:
        out |= grade(build_panel(con, calls, sessions, [PROTOCOL["horizon"]], PROTOCOL["min_adt"]))
    else:
        out |= {"verdict": "LOW-DATA", "graded_sessions": 0}
    text = json.dumps(out, default=str).replace("NaN", "null")
    print(f"[liquid-hold] forward from {start}: {out['verdict']}, {out['graded_sessions']} of {PROTOCOL['verdict_sessions']} sessions graded\n{text}")
    if a.persist:
        con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                    'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"', (REPORT_KEY, text))
        con.commit()
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
