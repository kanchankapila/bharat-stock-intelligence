"""Read-only Newey-West companion to the frozen forward test (AF-20261202-16).

`forward_test_report.py` is the arbiter: its protocol is hash-frozen and it counts dates / horizon
independent windows. This script changes none of that. It runs the same frozen calls through the same
`selective_accuracy`, then prints, beside each frozen verdict, a Newey-West t of the same per-date net-excess
series using ALL dates (lag max(h-1, bandwidth)), with a p-value read off a simulated null because the raw
HAC t over-rejects in samples this short. The HAC t is a diagnostic and is never a verdict: switching
the arbiter to it would be a new protocol version and an owner decision.

    python src/server/forward_test_hac.py
"""
import sys

import pandas as pd

import forward_test_report as ftr
from signal_eval import calibrated_nw


def hac_rows(series_out: list, frozen: list[dict], horizon: int) -> list[dict]:
    """One row per tier: the frozen verdict and effective dates, with the HAC t of the same excess series."""
    rows = []
    for (label, dates, per_date), f in zip(series_out, frozen):
        ex = pd.Series([r[0] for r in per_date], index=pd.to_datetime(dates)).sort_index()
        c = calibrated_nw(ex, horizon)
        rows.append({"tier": label, "dates": c["n"], "eff_frozen": f["eff_dates"], "frozen_verdict": f["verdict"],
                     "mean_excess_pct": c["mean"] * 100 if c["mean"] == c["mean"] else float("nan"),
                     "t_frozen": f["t_eff"], "t_nw": c["t_nw"], "crit95": c["crit95"], "p_cal": c["p_cal"],
                     "evaluable": c["evaluable"]})
    return rows


def main() -> int:
    con = ftr.connect()
    h, same = ftr.ensure_protocol(con, freeze=False)
    if not same:
        print(f"[forward_test_hac] PROTOCOL DRIFT: code hash {h} differs from the frozen protocol; not comparable.",
              file=sys.stderr)
        con.close()
        return 2
    sessions = ftr.load_sessions(con)
    start = ftr.PROTOCOL["start_date"]
    calls = ftr.apply_protocol_start(ftr.latest_call_per_session(ftr.load_calls(con, start), sessions), start)
    if calls.empty:
        print("[forward_test_hac] no frozen-protocol calls yet")
        con.close()
        return 0
    panel = ftr.build_panel(con, calls, sessions, ftr.PROTOCOL["horizons"], ftr.PROTOCOL["min_adt"])
    con.close()
    print(f"frozen forward test since {start}, protocol {h}; HAC t is a diagnostic, the verdict stays the frozen one")
    for hz in ftr.PROTOCOL["horizons"]:
        p = panel.rename(columns={"unified_score": "score", f"fwd_{hz}": "fwd"})
        p["buy"] = p["classification"].isin(["Buy", "Strong Buy"])
        cost = 2 * ftr.PROTOCOL["cost_per_side"]
        captured: list = []
        frozen = ftr.selective_accuracy(p, hz, cost=cost, series_out=captured)
        frozen += ftr.selective_accuracy(p, hz, cost=cost, flag_col="buy", series_out=captured)
        print(f"\nhorizon {hz}d")
        print(f"  {'tier':>10} {'dates':>6} {'eff':>6} {'excess%':>8} {'t_frozen':>9} {'t_NW':>7} {'crit95':>7} {'p_cal':>7}  frozen verdict")
        fmt = lambda x, s: "n/a" if x != x else format(x, s)
        for r in hac_rows(captured, frozen, hz):
            print(f"  {str(r['tier']):>10} {r['dates']:6d} {r['eff_frozen']:6.1f} {fmt(r['mean_excess_pct'], '+8.3f'):>8} "
                  f"{fmt(r['t_frozen'], '9.2f'):>9} {fmt(r['t_nw'], '7.2f'):>7} {fmt(r['crit95'], '7.2f'):>7} "
                  f"{fmt(r['p_cal'], '7.3f'):>7}  {r['frozen_verdict']}" + ("" if r["evaluable"] else "  (HAC not evaluable)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
