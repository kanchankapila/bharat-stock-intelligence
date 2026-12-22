"""Grade the 15-minute Telegram plan alerts. Read-only.

Protocol: docs/audits/2026-12-22-telegram-plan-alerts-preregistration.md
Usage (repo root): backend-python/venv/Scripts/python.exe research/out/telegram-alerts-20261222/study.py [--since 2026-08-10] [--out result.json]
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "server"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import psycopg2  # noqa: E402
from db_compat import database_url  # noqa: E402
from signal_eval import calibrated_nw, holm  # noqa: E402

IST = dt.timezone(dt.timedelta(minutes=330))
KINDS = ("STOP", "TARGET", "GAP_ABOVE", "NEWS")
MIN_ADT, CLIP, MIN_CONTROLS = 5e7, 0.20, 5
OPEN_MIN = 9 * 60 + 15
LABELS = (("Opened below the stop", "STOP"), ("Stop touched", "STOP"), ("Stop and target both", "BOTH"),
          ("Target touched", "TARGET"), ("Opened above the entry", "GAP_ABOVE"), ("news since plan", "NEWS"))
MACRO = ("gold import", "anti-drone missile", "supermoon", "gta 6", "marathon", "nitish setu")
ROUNDUP = re.compile(r"\b(stock picks|stocks to watch|top picks|buzzing stocks|stocks in news|market wrap|sector wrap|gainers\b.*\blosers)\b"
                     r"|\bnifty\s*(?:500|50)\s*:", re.I)


def price_event(bars, plan, current):
    """(kind, index of the bar that shows it) for the first alert state in a session, or None. bars: (minute, o, h, l, c)."""
    stop, target, hi_zone = plan["stop"], plan["target"], plan["entry_high"]
    for i, (_, _o, h, l, _c) in enumerate(bars):
        s, t = stop is not None and l <= stop, target is not None and h >= target
        if s and t:
            return "BOTH", i
        if s:
            return "STOP", i
        if t:
            return "TARGET", i
        if i == 0 and current and hi_zone is not None and bars[0][1] > hi_zone and l > hi_zone:
            return "GAP_ABOVE", 0
    return None


def names_stock(title, symbols, sym):
    if sym not in symbols:
        return False
    if re.search(rf"\b{re.escape(sym)}\b", title, re.I):
        return True
    return not (any(m in title.lower() for m in MACRO) or ROUNDUP.search(title) or len(symbols) >= 3)


def news_known_minute(ts):
    """Minute of day at which the first 15-minute run after `ts` sees it; earliest 09:30."""
    m = ts.hour * 60 + ts.minute
    return max(-(-m // 15) * 15, OPEN_MIN + 15)


def summarise(daily, horizon):
    x = pd.Series(daily, dtype=float).sort_index().dropna()
    n = len(x)
    if n < 6:
        return {"dates": n, "verdict": "LOW-DATA"}
    r = calibrated_nw(x, horizon)
    if not r["evaluable"]:
        return {"dates": n, "verdict": "LOW-DATA"}
    half = n // 2
    return {"dates": n, "eff_dates": round(n / horizon, 1), "mean_pct": round(x.mean() * 100, 3),
            "t": round(r["t_nw"], 2), "p": round(r["p_cal"], 4),
            "half1_pct": round(x.iloc[:half].mean() * 100, 3), "half2_pct": round(x.iloc[half:].mean() * 100, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-08-10")
    ap.add_argument("--out")
    a = ap.parse_args()
    conn = psycopg2.connect(database_url().replace("postgresql+psycopg2://", "postgresql://", 1),
                            options="-c default_transaction_read_only=on -c statement_timeout=120000",
                            application_name="telegram-alert-study")
    info = conn.get_dsn_parameters()
    print(f"[db] {info.get('host')}:{info.get('port')}/{info.get('dbname')} read-only", file=sys.stderr)

    def q(sql, args=()):
        with conn.cursor() as c:
            c.execute(sql, args)
            return c.fetchall()

    # ── plans ────────────────────────────────────────────────────────────────
    runs = defaultdict(list)
    for r in q("""SELECT substring(computed_at,1,10), symbol, generated_at, valid_until, entry_zone_high, stop_loss, target_1
                    FROM (SELECT *, row_number() OVER (PARTITION BY computed_at ORDER BY unified_score DESC) rn
                            FROM unified_recommendations
                           WHERE computed_at >= %s AND classification IN ('Buy','Strong Buy')
                             AND conviction_level IN ('S_ELITE','A_HIGH')) t WHERE rn <= 60""", (a.since,)):
        runs[r[0]].append(dict(run=r[0], symbol=r[1], gen=r[2] and r[2].astimezone(IST), valid=r[3] and r[3].astimezone(IST),
                               entry_high=r[4], stop=r[5], target=r[6]))
    syms = sorted({p["symbol"] for ps in runs.values() for p in ps})
    sessions = [str(d) for (d,) in q("SELECT date FROM stock_ohlcv WHERE symbol='NIFTY50' AND date >= %s::date - 60 ORDER BY 1", (a.since,))]
    daily = defaultdict(dict)
    for s, d, c, v in q("SELECT symbol, date, close, volume FROM stock_ohlcv WHERE symbol = ANY(%s) AND date >= %s::date - 60 "
                        "AND COALESCE(is_suspect,0)=0 AND close > 0", (syms, a.since)):
        daily[s][str(d)] = (float(c), float(v or 0))
    news = []
    for title, pub, fet, sj in q("SELECT title, published_at, fetched_at, symbols_json FROM news_sentiment_items WHERE impact='HIGH' "
                                 "AND sentiment='BEARISH' AND published_at >= %s ORDER BY published_at", (a.since,)):
        try:
            sy = json.loads(sj or "[]")
        except ValueError:
            continue
        if sy and pub:
            news.append((title, pub.astimezone(IST), max(pub, fet or pub).astimezone(IST), sy))
    by_sym_news = defaultdict(list)
    for item in news:
        for s in item[3]:
            by_sym_news[s].append(item)

    def liquid(sym, prior):
        v = [daily[sym][d][0] * daily[sym][d][1] for d in prior[-20:] if d in daily[sym]]
        return len(v) >= 10 and np.median(v) >= MIN_ADT

    # ── replay ───────────────────────────────────────────────────────────────
    closed, stopped_on = set(), {}
    excess = {h: {k: {} for k in KINDS + ("PLACEBO",)} for h in (1, 5)}
    raw1 = {k: [] for k in KINDS}
    counts, replay, watched_on, republished, skipped = Counter(), {}, {}, {}, Counter()
    rng = np.random.default_rng(20261222)
    for si, day in enumerate(sessions):
        if day < a.since:
            continue
        opened = dt.datetime.fromisoformat(f"{day}T09:15:00").replace(tzinfo=IST)
        floor = (dt.date.fromisoformat(day) - dt.timedelta(days=30)).isoformat()
        live_runs = [d for d in runs if floor <= d <= day and any(p["gen"] and p["gen"] < opened for p in runs[d])]
        if not live_runs:
            skipped["no plans"] += 1
            continue
        newest, plans = max(live_runs), {}
        for d in sorted(live_runs):
            for p in runs[d]:
                if p["gen"] and p["gen"] < opened:
                    plans[p["symbol"]] = p
        plans = {s: p for s, p in plans.items() if (s, p["run"]) not in closed and (p["valid"] is None or p["valid"] >= opened)}
        watched_on[day] = set(plans)
        bars = defaultdict(list)
        for s, t, o, h, l, c in q("SELECT symbol, datetime, open, high, low, close FROM intraday_ohlcv WHERE interval='15m' AND symbol = ANY(%s) "
                                  "AND datetime >= %s AND datetime < %s ORDER BY symbol, datetime",
                                  (sorted(plans), opened, opened + dt.timedelta(minutes=375))):
            t = t.astimezone(IST)
            if None not in (o, h, l, c) and min(o, h, l, c) > 0:
                bars[s].append((t.hour * 60 + t.minute, float(o), float(h), float(l), float(c)))
        if len(bars) < 10:
            skipped["no bars"] += 1
            continue
        prior = sessions[max(0, si - 20):si]
        prev_cut = dt.datetime.fromisoformat(f"{sessions[si - 1]}T15:15:00").replace(tzinfo=IST)
        day_cut = dt.datetime.fromisoformat(f"{day}T14:45:00").replace(tzinfo=IST)

        def ret(sym, minute, h):
            """Return from the open of the bar at `minute` to the close h sessions on; daily closes are put on the bars' price basis."""
            if si + h >= len(sessions):
                return None
            b = next((x for x in bars[sym] if x[0] == minute), None)
            d0, d1 = daily[sym].get(day), daily[sym].get(sessions[si + h])
            if not b or not d0 or not d1:
                return None
            basis = bars[sym][-1][4] / d0[0]
            if abs(basis - 1) < 0.05:  # the closing auction, not a split
                basis = 1.0
            return d1[0] * basis / b[1] - 1

        events, first_at = [], {}
        for s, p in plans.items():
            if not bars[s] or bars[s][0][0] != OPEN_MIN:
                continue
            ev = price_event(bars[s], p, p["run"] == newest)
            if ev:
                kind, i = ev
                events.append((kind, s, bars[s][i][0] + 15))
                replay[(day, s)] = kind
            # A later touch still ends the plan even when the first alert was a gap above entry.
            touch = price_event(bars[s], p, False)
            if touch:
                closed.add((s, p["run"]))
                if touch[0] in ("STOP", "BOTH"):
                    stopped_on[s] = si
            for title, pub, known, sy in by_sym_news.get(s, ()):
                if pub > p["gen"] and prev_cut < known <= day_cut and names_stock(title, sy, s):
                    events.append(("NEWS", s, news_known_minute(known) if known > opened else OPEN_MIN + 15))
                    break
        for _, s, m in events:
            first_at[s] = min(first_at.get(s, 9999), m)
        ok = {s for s in plans if bars[s] and bars[s][0][0] == OPEN_MIN and liquid(s, prior)}
        per = {h: defaultdict(list) for h in (1, 5)}
        for kind, s, known in events:
            counts[kind] += 1
            if kind not in KINDS or s not in ok:
                continue
            fill = known + 15
            controls = [c for c in ok if c != s and first_at.get(c, 9999) > known]
            for h in (1, 5):
                r = ret(s, fill, h)
                cr = {c: x for c in controls if (x := ret(c, fill, h)) is not None}
                if r is None or len(cr) < MIN_CONTROLS:
                    continue
                clipped = {c: float(np.clip(x, -CLIP, CLIP)) for c, x in cr.items()}
                per[h][kind].append(float(np.clip(r, -CLIP, CLIP)) - np.mean(list(clipped.values())))
                if h == 1:
                    raw1[kind].append(r - np.mean(list(cr.values())))
                pick = sorted(clipped)[rng.integers(len(clipped))]
                per[h]["PLACEBO"].append(clipped[pick] - np.mean([x for c, x in clipped.items() if c != pick]))
        for h in per:
            for k, v in per[h].items():
                excess[h][k][day] = float(np.mean(v))
        if newest == day:
            cur = {s: ret(s, OPEN_MIN, 5) for s in ok if plans[s]["run"] == newest}
            again = [np.clip(r, -CLIP, CLIP) for s, r in cur.items() if r is not None and si - stopped_on.get(s, -99) in range(1, 6)]
            rest = [np.clip(r, -CLIP, CLIP) for s, r in cur.items() if r is not None and si - stopped_on.get(s, -99) not in range(1, 6)]
            if again and len(rest) >= MIN_CONTROLS:
                republished[day] = float(np.mean(again) - np.mean(rest))

    # ── what was really sent ─────────────────────────────────────────────────
    sent, failed, lines_by_kind, msg_days, headlines = {}, 0, Counter(), Counter(), Counter()
    for at, ok_, text in q("SELECT sent_at, ok, text FROM telegram_report_log WHERE text LIKE '%%Published plans changed%%' "
                           "AND sent_at >= %s ORDER BY sent_at", (a.since,)):
        if not ok_:
            failed += 1
        day = at.astimezone(IST).date().isoformat()
        msg_days[day] += 1
        for line in text.split("\n"):
            m = re.match(r"^• \*(.+?)\*(.*)$", line.replace("\\", ""))
            if not m:
                continue
            kind = next((k for lab, k in LABELS if lab in m[2]), None)
            lines_by_kind[kind] += 1
            if kind == "NEWS":
                headlines[(m[1], m[2].split("news since plan:")[-1].strip())] += 1
            elif kind in ("STOP", "TARGET", "BOTH"):
                sent.setdefault((day, m[1]), kind)
    comparable = {k: v for k, v in sent.items() if k[1] in watched_on.get(k[0], ())}
    touched = {"STOP", "TARGET", "BOTH"}
    # A gap above entry can be followed by a touch the same day; only the first event is replayed, so count it as found.
    found = sum(1 for k in comparable if replay.get(k) in touched | {"GAP_ABOVE"})
    match = found / len(comparable) if comparable else None

    out = {"since": a.since, "sessions": len(watched_on), "skipped": dict(skipped), "events_replayed": dict(counts),
           "sent": {"messages": sum(msg_days.values()), "days": len(msg_days), "first": min(msg_days, default=None), "failed_sends": failed,
                    "lines": {str(k): v for k, v in lines_by_kind.items()}, "news_headlines": len(headlines),
                    "news_lines_repeating_an_earlier_one": sum(v - 1 for v in headlines.values())},
           "sent_touches": len(sent), "sent_touches_comparable": len(comparable), "replay_match": match,
           "primary_1_session": {k: summarise(excess[1][k], 2) | {"events": len(raw1[k]), "raw_mean_pct": round(float(np.mean(raw1[k])) * 100, 3) if raw1[k] else None}
                                 for k in KINDS},
           "placebo_1_session": summarise(excess[1]["PLACEBO"], 2),
           "secondary_5_sessions": {k: summarise(excess[5][k], 6) for k in KINDS},
           "secondary_republished_after_stop_5_sessions": summarise(republished, 5)}
    tested = [k for k in KINDS if "p" in out["primary_1_session"][k]]
    passes = dict(zip(tested, holm([out["primary_1_session"][k]["p"] for k in tested]))) if tested else {}
    placebo_t = out["placebo_1_session"].get("t")
    out["valid"] = bool(match is not None and match >= 0.80 and placebo_t is not None and abs(placebo_t) < 2)
    for k in KINDS:
        r = out["primary_1_session"][k]
        if r.get("eff_dates", 0) < 20:
            r["verdict"] = "LOW-DATA"
        else:
            good = passes[k] and abs(r["mean_pct"]) >= 0.30 and r["half1_pct"] * r["half2_pct"] > 0
            r["verdict"] = "CANDIDATE" if good else "NOT PROVEN"
    text = json.dumps(out, indent=2, default=str)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
