"""The Shortlist: at most 10 stocks to look into, the same on every page and message (AF-20261231-03).

The ranking publishes about 200 Buys a day and none has a proven edge, so this keeps one short list a person can follow. The rules and the
test that judges it were registered before its first day: docs/audits/2026-12-31-shortlist-preregistration.md.

Who joined and who left is written down once per session and never rewritten, so a later price repair cannot reopen a place that another stock
already took. Returns are worked out again every night. It writes no label, score or plan, and is not a signal for any model.

    python shortlist.py [--blocked A,B] [--persist]   # after the ranking: who leaves, who joins
    python shortlist.py --grade [--persist]           # nightly: the running result beside the average stock and 1,000 random lists
Without --persist the run only SELECTs. The first saved run starts the test.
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
import plan_ledger as L
from call_attribution import price_basis
from plan_outcome_report import _atr_pct
from unified_ranker import HORIZON_SESSIONS

PROTOCOL = {
    "version": 1,
    "registration": "docs/audits/2026-12-31-shortlist-preregistration.md",
    "places": 10,
    "per_sector": 3,
    "min_median_cr": 20.0,
    "liquidity_days": 90,
    "windows": {k: HORIZON_SESSIONS[k] for k in ("SWING", "POSITIONAL")},
    "round_trip_cost_pct": 0.5,
    "random_lists": 1000,
    "halfway_session": 125,
    "final_session": 250,
}
PROTOCOL_KEY, KEY, POOLS_KEY, RECORD_KEY = "shortlist_protocol", "shortlist", "shortlist_pools", "shortlist_record"
EMPTY = {"session": None, "generated_at": None, "places": []}
assert L.COST_PCT == PROTOCOL["round_trip_cost_pct"], "plan_ledger's cost no longer matches the registered one"


def current(state) -> list[dict]:
    return [p for p in state["places"] if p["left"] is None]


def _number(x) -> bool:
    return x is not None and math.isfinite(x)


def _tradable(ranking, blocked) -> list[dict]:
    return [r for r in ranking["rows"] if _number(r["score"]) and (r["cr"] or 0) >= PROTOCOL["min_median_cr"]
            and r["series"] == "EQ" and r["symbol"] not in blocked]


def _buys(rows) -> list[dict]:
    return [r for r in rows if r["classification"] in ("Buy", "Strong Buy") and r["timeframe"] in PROTOCOL["windows"]
            and r["stop"] and r["target"]]


def _in_time(ranking) -> bool:
    return pd.Timestamp(ranking["generated_at"]) < pd.Timestamp(f"{ranking['session']} 09:15", tz="Asia/Kolkata")


def outcome(place, bars, sessions) -> dict:
    """The place's own plan followed on today's price scale, which every later split or bonus rewrites."""
    b = bars.get(place["symbol"], {})
    k = price_basis((b.get(place["priced_on"]) or (None,) * 4)[3], place["anchor"])
    return L.follow(place["symbol"], place["timeframe"], place["joined"], place["stop"] * k, place["target"] * k, b, sessions)


def _exit(place, bars, sessions) -> tuple[str, str] | None:
    """(session it left, why), or None while it stays. A price that is only late must not close a place for good."""
    r = outcome(place, bars, sessions)
    if r["state"] == "CLOSED":
        return r["closed"], r["reason"]
    if r["state"] == "UNGRADED":
        return (r["until"], "TIME") if sessions[-1] > r["until"] else None
    if r["state"] in ("OPEN", "NOT_YET_TRADED") or (r["state"] == "NO_ENTRY_BAR" and sessions[-1] == place["joined"]):
        return None
    return place["joined"], "NOT_BOUGHT"


def _fill(held, candidates) -> list[dict]:
    """The candidates, in their given order, that fit beside `held`."""
    sectors, names, out = Counter(p["sector"] for p in held), {p["symbol"] for p in held}, []
    for r in candidates:
        if len(held) + len(out) >= PROTOCOL["places"]:
            break
        if r["symbol"] not in names and sectors[r["sector"]] < PROTOCOL["per_sector"]:
            sectors[r["sector"]] += 1
            out.append(r)
    return out


def update(state, ranking, blocked, bars, sessions) -> dict:
    """The list for ranking['session']. A session already decided is returned as it is."""
    if state["session"] and state["session"] >= ranking["session"]:
        return state
    places = []
    for p in state["places"]:
        gone = _exit(p, bars, sessions) if p["left"] is None else None
        places.append({**p, "left": gone[0], "reason": gone[1]} if gone else p)
    new = {"session": ranking["session"], "generated_at": str(ranking["generated_at"]), "places": places}
    if not _in_time(ranking):
        return new
    ranked = sorted((r for r in ranking["rows"] if _number(r["score"])), key=lambda r: (-r["score"], r["symbol"]))
    place_of = {r["symbol"]: i for i, r in enumerate(ranked, 1)}
    priced = [r for r in _buys(_tradable(ranking, blocked)) if sessions[-1] in bars.get(r["symbol"], {})]
    for r in _fill(current(new), sorted(priced, key=lambda r: place_of[r["symbol"]])):
        places.append({"symbol": r["symbol"], "timeframe": r["timeframe"], "sector": r["sector"], "joined": ranking["session"],
                       "stop": float(r["stop"]), "target": float(r["target"]), "priced_on": sessions[-1],
                       "anchor": bars[r["symbol"]][sessions[-1]][3], "score": round(float(r["score"]), 1),
                       "rank": place_of[r["symbol"]], "of": len(ranked), "left": None, "reason": None})
    return new


def pool(ranking, blocked, bars, sessions) -> dict:
    """What a random list may draw from that evening: {sector: [symbols]}, and [timeframe, stop, target] distances in ATR units."""
    names, plans, last = defaultdict(list), [], sessions[-1]
    rows = _tradable(ranking, blocked)
    for r in sorted(rows, key=lambda r: r["symbol"]):
        names[r["sector"]].append(r["symbol"])
    for r in _buys(rows):
        b = bars.get(r["symbol"], {})
        atr = _atr_pct(b, sessions, ranking["session"]) if last in b else None
        if atr and r["stop"] < b[last][3] < r["target"]:
            plans.append([r["timeframe"], round((1 - r["stop"] / b[last][3]) / atr, 3), round((r["target"] / b[last][3] - 1) / atr, 3)])
    return {"names": dict(names), "plans": plans}


def _average_stock(pools, bars, sessions) -> dict:
    """session -> (mean open-to-close, mean close-to-close) return of every stock in that session's pool."""
    out, days, prev = {}, sorted(pools), dict(zip(sessions[1:], sessions))
    for d in sessions:
        i = bisect.bisect_right(days, d)
        if not i:
            continue
        got = [(b[d][3] / b[d][0] - 1, b[d][3] / b[prev[d]][3] - 1) for names in pools[days[i - 1]]["names"].values() for s in names
               if (b := bars.get(s, {})) and d in b and prev.get(d) in b]
        if got:
            out[d] = tuple(statistics.fmean(x) for x in zip(*got))
    return out


def _points(result, average, sessions) -> tuple[float, float]:
    """(return after costs, the average stock over the same sessions) in %, both 0 for a place that was never bought."""
    if "net_pct" not in result:
        return 0.0, 0.0
    a, z = bisect.bisect_left(sessions, result["opened"]), bisect.bisect_right(sessions, result["until"])
    growth = 1.0
    for k, d in enumerate(sessions[a:z]):
        growth *= 1 + average.get(d, (0.0, 0.0))[0 if k == 0 else 1]
    return result["net_pct"], (growth - 1) * 100


def _random_list(seed, days, pools, bars, sessions, average, atr) -> float:
    held, total = [], 0.0
    for day in days:
        held = [h for h in held if h["until"] >= day]
        names = [(s, sector) for sector, ss in pools[day]["names"].items() for s in ss]
        plans, rnd, tried = pools[day]["plans"], random.Random(f"{seed}|{day}"), set()
        while plans and len(held) < PROTOCOL["places"] and len(tried) < len(names):
            sym, sector = rnd.choice(names)
            if sym in tried:
                continue
            tried.add(sym)
            a = atr(sym, day)
            if not a or not _fill(held, [{"symbol": sym, "sector": sector}]):
                continue
            tf, down, up = rnd.choice(plans)
            i = bisect.bisect_left(sessions, day)
            before = bars[sym].get(sessions[i - 1])
            if not before:
                continue
            r = L.follow(sym, tf, day, before[3] * (1 - down * a), before[3] * (1 + up * a), bars[sym], sessions)
            held.append({"symbol": sym, "sector": sector,
                         "until": "9999" if r["state"] in ("OPEN", "NOT_YET_TRADED") else r.get("until", day)})
            own, avg = _points(r, average, sessions)
            total += own - avg
    return total / PROTOCOL["places"]


def verdict(session_no, result, first_half, second_half, random_results) -> str:
    """The registered decision at a check date. `random_results` are the random lists valued on the same session."""
    if session_no >= PROTOCOL["final_session"]:
        beaten = statistics.fmean(x < result for x in random_results)
        return "PASS" if result > 0 and beaten > 0.95 and first_half > 0 and second_half > 0 else "NOT_PROVEN"
    if session_no >= PROTOCOL["halfway_session"] and result < statistics.median(random_results):
        return "REMOVE"
    return "TOO_EARLY"


def _value(state, pools, bars, sessions, lists) -> dict:
    """The list and the random lists on the prices known at sessions[-1]."""
    days = sorted(d for d in pools if d in set(sessions))
    average, atrs = _average_stock(pools, bars, sessions), {}

    def atr(sym, day):
        if (sym, day) not in atrs:
            atrs[sym, day] = _atr_pct(bars.get(sym, {}), sessions, day)
        return atrs[sym, day]

    rows = [(p, r, *_points(r, average, sessions)) for p in state["places"] if p["joined"] <= sessions[-1]
            for r in [outcome(p, bars, sessions)]]
    session_no = sum(d >= days[0] for d in sessions)
    n = PROTOCOL["places"]
    cut = [d for d in sessions if d >= days[0]][:PROTOCOL["halfway_session"]][-1]
    result, late = (sum(own - avg for p, _, own, avg in rows if p["joined"] > since) / n for since in ("", cut))
    others = [_random_list(k, days, pools, bars, sessions, average, atr) for k in range(lists)]
    bought = [(r, own) for _, r, own, _ in rows if "net_pct" in r]
    done = [own for r, own in bought if r["state"] != "OPEN"]
    return {
        "session_no": session_no, "as_of": sessions[-1], "result": result, "own_return": sum(own for *_, own, _ in rows) / n,
        "average_stock": sum(avg for *_, avg in rows) / n, "random_middle": statistics.median(others),
        "closed": len(done), "made_money": sum(x > 0 for x in done), "open": len(bought) - len(done), "not_bought": len(rows) - len(bought),
        "status": verdict(session_no, result, result - late, late, others),
    }


def grade(state, pools, bars, sessions, lists=PROTOCOL["random_lists"]) -> dict | None:
    """Tonight's running result, and each check date valued on that session's own prices. None before the first session has traded."""
    if not pools or min(pools) > sessions[-1]:
        return None
    out = {"since": min(pools), **_value(state, pools, bars, sessions, lists)}
    start = bisect.bisect_left(sessions, min(pools))
    out["checks"] = {str(n): _value(state, pools, bars, sessions[:start + n], lists)
                     for n in (PROTOCOL["halfway_session"], PROTOCOL["final_session"]) if out["session_no"] >= n}
    if out["checks"]:
        out["status"] = out["checks"][max(out["checks"], key=int)]["status"]
    return out


def _load_bars(con, names, first) -> dict:
    bars, names = defaultdict(dict), sorted(names)
    for k in range(0, len(names), 100):
        part = names[k:k + 100]
        for s, d, o, h, l, c in con.execute(
                "SELECT symbol, CAST(date AS TEXT), open, high, low, close FROM stock_ohlcv "
                f"WHERE symbol IN ({','.join('?' * len(part))}) AND date >= ? AND COALESCE(is_suspect, 0) = 0 "
                "AND open > 0 AND high > 0 AND low > 0 AND close > 0", (*part, first)).fetchall():
            bars[s][sys.intern(d[:10])] = (float(o), float(h), float(l), float(c))
    return bars


def _load_ranking(con) -> dict:
    session, generated = con.execute(
        "SELECT LEFT(computed_at, 10), MAX(generated_at) FROM unified_recommendations "
        "WHERE computed_at = (SELECT MAX(computed_at) FROM unified_recommendations) GROUP BY 1").fetchone()
    last = con.execute("SELECT MAX(date) FROM nse_universe_history").fetchone()[0]
    since = (pd.Timestamp(last) - pd.Timedelta(days=PROTOCOL["liquidity_days"])).strftime("%Y-%m-%d")
    traded = {s: (float(cr), series) for s, cr, series in con.execute(
        "SELECT symbol, percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) / 100, "
        "(ARRAY_AGG(series ORDER BY date DESC, (series <> 'EQ')))[1] FROM nse_universe_history "
        "WHERE date >= ? AND series IN ('EQ', 'BE') AND turnover_lacs IS NOT NULL GROUP BY symbol", (since,)).fetchall()}
    rows = [{"symbol": s, "score": score, "classification": cls, "timeframe": (tf or "").upper(), "stop": stop, "target": target,
             "sector": sector or "Unknown", "cr": traded.get(s, (None, None))[0], "series": traded.get(s, (None, None))[1]}
            for s, score, cls, tf, stop, target, sector in con.execute(
                "SELECT symbol, unified_score, classification, timeframe, stop_loss, target_1, sector FROM unified_recommendations "
                "WHERE computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)").fetchall()]
    return {"session": session, "generated_at": generated, "rows": rows}


def _read(con, key, default):
    row = con.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def _write(con, key, value) -> None:
    con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"', (key, json.dumps(value)))


def _first_day(earliest) -> str:
    return (pd.Timestamp(earliest) - pd.Timedelta(days=45)).strftime("%Y-%m-%d")     # 45 days hold the 15 sessions ATR needs


def main() -> int:
    from db_compat import connect
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blocked", default="", help="comma-separated symbols marked 'do not enter' tonight (planGuard.ts fetchEntryBlocks)")
    ap.add_argument("--grade", action="store_true")
    ap.add_argument("--persist", action="store_true")
    a = ap.parse_args()
    con = connect()
    try:
        h, same = F.ensure_protocol(con, PROTOCOL_KEY, PROTOCOL, freeze=a.persist and not a.grade)
        if not same:
            print(f"[shortlist] PROTOCOL DRIFT: code hash {h} differs from the frozen rules; start a new version.", file=sys.stderr)
            return 2
        state, pools = _read(con, KEY, EMPTY), _read(con, POOLS_KEY, {})
        sessions = [d.strftime("%Y-%m-%d") for d in F.load_sessions(con)]
        if a.grade:
            if not pools:
                print("[shortlist] no list yet: nothing to grade")
                return 0
            names = {s for p in pools.values() for ss in p["names"].values() for s in ss} | {p["symbol"] for p in state["places"]}
            first = _first_day(min(pools))
            out = grade(state, pools, _load_bars(con, names, first), [d for d in sessions if d >= first])
            writes = {RECORD_KEY: {"graded_at": datetime.datetime.now().isoformat(timespec="seconds"), **out}} if out else {}
        else:
            ranking, blocked = _load_ranking(con), {s for s in a.blocked.split(",") if s}
            first = _first_day(min([ranking["session"], *(p["joined"] for p in current(state))]))
            sessions = [d for d in sessions if first <= d < ranking["session"]]
            names = {p["symbol"] for p in current(state)} | {r["symbol"] for r in _buys(_tradable(ranking, blocked))}
            bars = _load_bars(con, names, first)
            new = update(state, ranking, blocked, bars, sessions)
            if new is state:
                print(f"[shortlist] the list for {state['session']} is already decided")
                return 0
            out = {"session": new["session"], "places": current(new)}
            # One JSON value, about 8 KB a session; move it to a table if the test is ever extended past 250 sessions
            writes = {KEY: new}
            if _in_time(ranking):      # nobody could join a list made after the open, so no random list may either
                writes[POOLS_KEY] = {**pools, new["session"]: pool(ranking, blocked, bars, sessions)}
        if a.persist:
            for key, value in writes.items():
                _write(con, key, value)
            con.commit()
    finally:
        con.close()
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
