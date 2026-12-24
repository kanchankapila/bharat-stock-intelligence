"""Close every published Buy at the first of its stop, its target or its deadline, and count wins from that.

`forward_test_report` holds a call for a fixed number of sessions whatever its stop did, and the live check only
warns, so no published pick was ever recorded as closed (AF-20261224-95). This rebuilds the list of positions
every night from the published plans and `stock_ohlcv`: nothing is stamped on a row, so a bar repaired
later corrects the closing too. It stands beside the frozen forward test and changes no score.

The rules are PROTOCOL below, frozen in app_settings. Three of them keep the win rate honest:
  * it counts only positions whose whole window has passed, including those closed early. Counting each one as it
    closes would show mostly whichever level sits nearer until the slower ones catch up;
  * a stock republished while its position is open is the same position, not another trade;
  * the comparator is a random ranked stock bought the same morning with the same stop and target in ATR units.

    python plan_ledger.py [--since 2026-10-06] [--json] [--persist]
--persist writes app_settings['plan_ledger']; without it the run only SELECTs.
"""
from __future__ import annotations

import argparse
import bisect
import datetime
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict

import pandas as pd

import forward_test_report as F
from call_attribution import price_basis
from factor_edge import MIN_DATES_RELIABLE, _effective_dates
from plan_outcome_report import _atr_pct, _window, plan_valid_at_open, single_price_entry
from signal_lifecycle import close_swing
from unified_ranker import HORIZON_SESSIONS

PROTOCOL = {
    "version": 1,
    "start_date": F.PROTOCOL["start_date"],
    "plans": "unified_recommendations Buy / Strong Buy with a stop, a target and a timeframe, published before 09:15 IST "
             "of the session they are for (computed_at)",
    "entry": "that session's open; no position when the open is already outside stop..target or the bar has one price",
    "exit": "first touch of the stop or the target, else the close of the last session of the window",
    "same_bar": "a daily bar that touches both levels is a stop; a bar that opens through a level fills at its open",
    "windows": dict(HORIZON_SESSIONS),
    "position": "one open position per symbol; plans published while it is open are the same position",
    "win_rate": "net return above zero, over positions whose whole window has passed",
    "cost_per_side": F.TRADE_PNL_PROTOCOL["long"]["cost_per_side"],
    "min_adt": F.PROTOCOL["min_adt"],
    "series": "EQ on the previous session where it is known (trade-to-trade series cannot exit on the entry day)",
    "random_pick": "5 random ranked names at the same open, stop and target at the same multiples of their own ATR",
}
PROTOCOL_KEY = "plan_ledger_protocol"
REPORT_KEY = "plan_ledger"
COST_PCT = 2 * PROTOCOL["cost_per_side"] * 100
CONTROLS = 5
ADT_SESSIONS = 20
LISTED = 50


def follow(sym, tf, day, stop, target, bars_by_day, sessions) -> dict:
    """One plan from its entry open: state CLOSED / OPEN / UNGRADED, or why no position was opened."""
    h = HORIZON_SESSIONS[tf]
    i0 = bisect.bisect_left(sessions, day)
    if i0 == len(sessions):
        return {"state": "NOT_YET_TRADED"}
    if sessions[i0] != day:
        return {"state": "NO_SESSION"}
    if day not in bars_by_day:
        return {"state": "NO_ENTRY_BAR"}
    if single_price_entry((day, *bars_by_day[day])):
        return {"state": "ONE_PRICE_ENTRY"}
    entry = bars_by_day[day][0]
    if not plan_valid_at_open(entry, stop, target):
        return {"state": "OUTSIDE_PLAN_AT_OPEN"}
    window = sessions[i0:i0 + h]
    rows, complete = _window(bars_by_day, sessions, day, h)
    pos = {"symbol": sym, "timeframe": tf, "opened": day, "entry": entry, "stop": stop, "target": target,
           "window_over": len(window) == h}
    hit = close_swing(rows, entry, target, stop, complete)
    if hit is None:
        state = "UNGRADED" if pos["window_over"] else "OPEN"
        return {**pos, "state": state, "until": window[-1], "last": rows[-1][4],
                "net_pct": (rows[-1][4] / entry - 1) * 100 - COST_PCT}
    _, closed, px, reason = hit
    _, o, hi, lo, c = next(r for r in rows if r[0] == closed)
    return {**pos, "state": "CLOSED", "until": closed, "closed": closed, "exit": px,
            "reason": {"TARGET": "TARGET", "STOP": "STOP"}.get(reason, "TIME"),
            "net_pct": (px / entry - 1) * 100 - COST_PCT,
            "both_touched": stop < o < target and lo <= stop and hi >= target,
            "one_price_exit": o == hi == lo == c}


def build_positions(plans, bars, sessions):
    """plans: dicts of symbol, day, timeframe, stop, target. Returns (positions, counts of plans that opened none)."""
    positions, skipped = [], Counter()
    by_symbol = defaultdict(list)
    for p in plans:
        by_symbol[p["symbol"]].append(p)
    for sym, own in sorted(by_symbol.items()):
        busy_until = ""
        for p in sorted(own, key=lambda x: x["day"]):
            if p["day"] <= busy_until:
                skipped["REPEAT_OF_OPEN_POSITION"] += 1
                continue
            r = follow(sym, p["timeframe"], p["day"], p["stop"], p["target"], bars.get(sym, {}), sessions)
            if "entry" not in r:
                skipped[r["state"]] += 1
                continue
            positions.append(r)
            busy_until = "9999" if r["state"] == "OPEN" else r["until"]
    return positions, dict(skipped)


def random_picks(pos, candidates, bars, sessions, atr=_atr_pct) -> list[float]:
    """Net returns of CONTROLS random names bought at the same open with the same levels in ATR units."""
    day, entry = pos["opened"], pos["entry"]
    own = atr(bars[pos["symbol"]], sessions, day)
    pool = sorted(s for s in candidates if s != pos["symbol"])
    if not own or not pool:
        return []
    down, up = (1 - pos["stop"] / entry) / own, (pos["target"] / entry - 1) / own
    # Seeded per position so tonight's comparator is the same one tomorrow.
    rnd = random.Random(f'{pos["symbol"]}|{day}')
    out = []
    for s in rnd.sample(pool, len(pool)):
        a = atr(bars.get(s, {}), sessions, day)
        if not a or day not in bars[s]:
            continue
        o = bars[s][day][0]
        r = follow(s, pos["timeframe"], day, o * (1 - down * a), o * (1 + up * a), bars[s], sessions)
        if r["state"] == "CLOSED":
            out.append(r["net_pct"])
        if len(out) == CONTROLS:
            break
    return out


def _mean(xs):
    return float(statistics.fmean(xs)) if xs else None


def summarise(positions, controls, horizon) -> dict:
    """controls: (symbol, opened) -> list of random-pick net returns."""
    closed = [p for p in positions if p["state"] == "CLOSED"]
    done = [p for p in closed if p["window_over"]]
    reasons = Counter(p["reason"] for p in done)
    net = [p["net_pct"] for p in done]
    base = [r for p in done for r in controls.get((p["symbol"], p["opened"]), [])]
    by_day = defaultdict(lambda: ([], []))
    for p in done:
        own, rnd = by_day[p["opened"]]
        own.append(p["net_pct"] > 0)
        rnd.extend(r > 0 for r in controls.get((p["symbol"], p["opened"]), []))
    lifts = [_mean(o) - _mean(r) for o, r in by_day.values() if r]
    eff = float(_effective_dates(len(by_day), horizon))
    rate, base_rate = _mean([x > 0 for x in net]), _mean([x > 0 for x in base])
    return {
        "opened": len(positions),
        "open": sum(p["state"] == "OPEN" for p in positions),
        "closed": len(closed),
        "closed_window_running": len(closed) - len(done),
        "ungraded": sum(p["state"] == "UNGRADED" for p in positions),
        "trades": len(done),
        "wins": sum(x > 0 for x in net),
        "win_rate": rate,
        "base_win_rate": base_rate,
        "win_rate_lift": rate - base_rate if rate is not None and base_rate is not None else None,
        "win_rate_lift_ci95": 1.96 * statistics.stdev(lifts) / math.sqrt(max(eff, 1.0)) if len(lifts) > 1 else None,
        "target": reasons["TARGET"], "stop": reasons["STOP"], "time": reasons["TIME"],
        "avg_net_pct": _mean(net),
        "base_avg_net_pct": _mean(base),
        "avg_win_pct": _mean([x for x in net if x > 0]),
        "avg_loss_pct": _mean([x for x in net if x <= 0]),
        "both_touched": sum(p["both_touched"] for p in done),
        "one_price_exits": sum(p["one_price_exit"] for p in done),
        "dates": len(by_day),
        "eff_dates": eff,
        "low_data": eff < MIN_DATES_RELIABLE,
    }


def eligible_plans(rows, bars, volumes, sessions, listed) -> tuple[list[dict], Counter]:
    """rows: (symbol, computed_at, generated_at, timeframe, stop, target). listed: (symbol, day) -> (series, raw close).
    Moves the published levels onto the price scale of the bars, which every later split or bonus rewrites."""
    plans, dropped = [], Counter()
    for sym, day, generated, tf, stop, target in rows:
        day = str(day)[:10]
        opens = pd.Timestamp(f"{day} 09:15", tz="Asia/Kolkata")
        if generated is None or pd.Timestamp(generated) >= opens:
            dropped["PUBLISHED_AFTER_THE_OPEN"] += 1
            continue
        i = bisect.bisect_left(sessions, day)
        before = sessions[i - 1] if i else None
        if not is_liquid(sym, i, bars, volumes, sessions):
            dropped["ILLIQUID"] += 1
            continue
        series, raw = listed.get((sym, before), (None, None))
        if series not in (None, "EQ"):
            dropped["NOT_EQ_SERIES"] += 1
            continue
        adjusted = bars.get(sym, {}).get(before)
        k = price_basis(adjusted and adjusted[3], raw)
        plans.append({"symbol": sym, "day": day, "timeframe": tf, "stop": float(stop) * k, "target": float(target) * k})
    return plans, dropped


def is_liquid(sym, i, bars, volumes, sessions) -> bool:
    """Mean traded value over the 20 sessions before session index `i`, at least 15 of them known."""
    b, v = bars.get(sym, {}), volumes.get(sym, {})
    value = [b[d][3] * v[d] for d in sessions[max(0, i - ADT_SESSIONS):i] if d in b and d in v]
    return len(value) >= 15 and statistics.fmean(value) >= PROTOCOL["min_adt"]


def load(con, since):
    sessions = [d.strftime("%Y-%m-%d") for d in F.load_sessions(con)]
    first = (pd.Timestamp(since) - pd.Timedelta(days=45)).strftime("%Y-%m-%d")
    sessions = [d for d in sessions if d >= first]
    marks = ",".join("?" * len(HORIZON_SESSIONS))
    rows = con.execute(
        "SELECT symbol, computed_at, generated_at, timeframe, stop_loss, target_1 FROM unified_recommendations "
        "WHERE classification IN ('Buy', 'Strong Buy') AND stop_loss > 0 AND target_1 > 0 "
        f"AND timeframe IN ({marks}) AND CAST(computed_at AS TEXT) >= ?", (*HORIZON_SESSIONS, since)).fetchall()
    ranked = defaultdict(set)
    for sym, day in con.execute(
            "SELECT DISTINCT symbol, LEFT(CAST(computed_at AS TEXT), 10) FROM unified_recommendations_history "
            "WHERE CAST(computed_at AS TEXT) >= ? AND unified_score IS NOT NULL", (since,)).fetchall():
        ranked[day].add(sys.intern(sym))
    names = {r[0] for r in rows}.union(*ranked.values())
    bars, volumes = defaultdict(dict), defaultdict(dict)
    # Ten sessions at a time: this runs on a machine short of memory, and one read of every bar doubled the peak.
    for k in range(0, len(sessions), 10):
        part = sessions[k:k + 10]
        for s, d, o, h, l, c, v in con.execute(
                "SELECT symbol, CAST(date AS TEXT), open, high, low, close, volume FROM stock_ohlcv WHERE date >= ? AND date <= ? "
                "AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND high > 0 AND low > 0 AND close > 0",
                (part[0], part[-1])).fetchall():
            if s in names:
                d = sys.intern(d[:10])
                bars[s][d] = (float(o), float(h), float(l), float(c))
                if v is not None:
                    volumes[s][d] = float(v)
    buys = sorted({r[0] for r in rows})
    listed = {}
    if buys:
        for s, d, series, c in con.execute(
                "SELECT DISTINCT ON (symbol, date) symbol, CAST(date AS TEXT), series, close FROM nse_universe_history "
                f"WHERE symbol IN ({','.join('?' * len(buys))}) AND date >= ? AND close > 0 "
                "ORDER BY symbol, date, (series <> 'EQ'), series", (*buys, first)).fetchall():
            listed[(s, d[:10])] = (series, float(c))
    return rows, ranked, bars, volumes, sessions, listed


def report(con, since) -> dict:
    rows, ranked, bars, volumes, sessions, listed = load(con, since)
    plans, dropped = eligible_plans(rows, bars, volumes, sessions, listed)
    positions, skipped = build_positions(plans, bars, sessions)
    pools, controls = {}, {}
    for p in positions:
        if p["state"] != "CLOSED" or not p["window_over"]:
            continue
        day = p["opened"]
        if day not in pools:
            i = bisect.bisect_left(sessions, day)
            pools[day] = {s for s in ranked.get(day, ()) if is_liquid(s, i, bars, volumes, sessions)}
        controls[(p["symbol"], day)] = random_picks(p, pools[day], bars, sessions)
    groups = {tf: [p for p in positions if p["timeframe"] == tf] for tf in HORIZON_SESSIONS}
    summary = {tf: summarise(g, controls, HORIZON_SESSIONS[tf]) for tf, g in groups.items() if g}
    if positions:
        longest = max(HORIZON_SESSIONS[p["timeframe"]] for p in positions)
        summary["ALL"] = summarise(positions, controls, longest)
    closed = sorted((p for p in positions if p["state"] == "CLOSED"),
                    key=lambda p: (p["closed"], p["opened"], p["symbol"]), reverse=True)
    still_open = sorted((p for p in positions if p["state"] == "OPEN"),
                        key=lambda p: (p["opened"], p["symbol"]), reverse=True)
    return {"since": since, "prices_through": sessions[-1] if sessions else None, "plans": len(rows),
            "cost_round_trip_pct": COST_PCT, "summary": summary, "not_opened": {**dropped, **skipped},
            "recent_closed": closed[:LISTED], "open_positions": still_open[:LISTED]}


def render(out) -> str:
    pct = lambda x: "n/a" if x is None else f"{x * 100:.1f}%"  # noqa: E731
    num = lambda x: "n/a" if x is None else f"{x:+.2f}%"  # noqa: E731
    lines = [f"Published Buys closed at stop, target or deadline since {out['since']}, prices through {out['prices_through']}"]
    for k, s in out["summary"].items():
        lines.append(f"{k:11s} opened {s['opened']:5d} open {s['open']:4d} closed {s['closed']:5d} | whole window passed "
                     f"{s['trades']:5d}: win {pct(s['win_rate'])} random {pct(s['base_win_rate'])} | target {s['target']} "
                     f"stop {s['stop']} time {s['time']} | net {num(s['avg_net_pct'])} random {num(s['base_avg_net_pct'])} | "
                     f"{s['eff_dates']:.1f} independent windows{' LOW-DATA' if s['low_data'] else ''} | "
                     f"both touched {s['both_touched']} one-price exits {s['one_price_exits']} ungraded {s['ungraded']}")
    lines.append(f"plans that opened no position: {out['not_opened']} of {out['plans']}")
    return "\n".join(lines)


def main() -> int:
    from db_compat import connect
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default=PROTOCOL["start_date"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--persist", action="store_true")
    a = ap.parse_args()
    if a.persist and a.since != PROTOCOL["start_date"]:
        ap.error("--persist stores the frozen start date only")
    con = connect()
    try:
        h, same = F.ensure_protocol(con, PROTOCOL_KEY, PROTOCOL, freeze=a.persist)
        if not same:
            print(f"[plan_ledger] PROTOCOL DRIFT: code hash {h} differs from the frozen rules; start a new version.",
                  file=sys.stderr)
            return 2
        out = {"protocol_hash": h, "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
               **report(con, a.since)}
        if a.persist:
            con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                        'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"',
                        (REPORT_KEY, json.dumps(out)))
            con.commit()
    finally:
        con.close()
    print(json.dumps(out, indent=2) if a.json else render(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
