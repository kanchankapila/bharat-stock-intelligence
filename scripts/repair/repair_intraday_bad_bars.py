"""AF-20261221-05: repair 15m bars in intraday_ohlcv that are zero-priced, test-fixture rows on 2026-06-15,
or more than 2% outside the exchange's day range; then re-grade the outcomes graded on them.

Steps (--step):
  plan     find the bad symbol-days, export their rows, fetch replacements (--sources), print counts.
           Reads only.
  apply    replace a bad day with a source that passes the exchange gate; where none passes, delete only the
           zero-priced and fixture rows. Needs a previous `plan` (rows export + fetch cache).
  regrade, regrade-reclog, regrade-intraday
           re-grade unified_signal_outcomes / recommendation_log / intraday_recommendation_outcomes rows that used
           a changed day, with the graders' own code. Dry-run unless --apply.

    python scripts/repair/repair_intraday_bad_bars.py --step plan --dir backups/af-20261221-05
"""
from __future__ import annotations

import argparse
import bisect
import contextlib
import csv
import datetime as dt
import io
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402,F401  (puts src/server on sys.path)
from db_compat import connect  # noqa: E402
from hypertable_safe_write import _in_transaction  # noqa: E402
import intraday_fetcher as F  # noqa: E402

IST = F._IST
# ET only by name: many of its sessions have open and close exchanged and part of the volume (AF-20261224-91).
DEFAULT_SOURCES = ("UPSTOX", "MC")
FIXTURE_DAY = "2026-06-15"
# (UTC time, open, high, low, close, volume) as test_intraday_fetcher.py's payload wrote them.
FIXTURE = [("03:45", 100, 105, 98, 103, 10000), ("04:00", 101, 106, 99, 104, 11000), ("04:15", 102, 107, 100, 105, 12000)]
FIXTURE_SQL = "(" + " OR ".join(
    f"(datetime = TIMESTAMPTZ '{FIXTURE_DAY} {t}+00' AND open = {o} AND high = {h} AND low = {lo} AND close = {c} "
    f"AND volume = {v})" for t, o, h, lo, c, v in FIXTURE) + ")"
ZERO_SQL = "(open <= 0 OR high <= 0 OR low <= 0 OR close <= 0)"
COLS = ["symbol", "datetime", "open", "high", "low", "close", "volume", "vwap", "interval"]
ET_URL = "https://etapi.indiatimes.com/charts/mrkts/history?symbol={sym}&resolution=15&from={f}&to={t}&countback=0"
# Keyless. One calendar month at most per request, newest bar first, split- and bonus-adjusted (passes() rejects those).
UPSTOX_URL = "https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{isin}/minutes/15/{t}/{f}"


def day_bounds(d: str):
    a = dt.datetime.fromisoformat(d).replace(tzinfo=IST)
    return a.isoformat(), (a + dt.timedelta(days=1)).isoformat()


def find_targets(conn) -> list:
    today = dt.datetime.now(IST).date()
    lo, last = conn.execute("SELECT min(datetime), max(datetime) FROM intraday_ohlcv WHERE interval = '15m'").fetchone()
    month = str(lo)[:7]
    out = []
    while month <= str(last)[:7]:
        y, m = int(month[:4]), int(month[5:])
        nxt = f"{y + m // 12}-{m % 12 + 1:02d}"
        a = f"{month}-01T00:00:00+05:30"
        b = min(f"{nxt}-01T00:00:00+05:30", f"{today.isoformat()}T00:00:00+05:30")   # never today's session
        ok = f"NOT {ZERO_SQL} AND NOT {FIXTURE_SQL}"
        rows = conn.execute(f"""
            WITH b AS (
              SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata')::date AS d,
                     max(high) FILTER (WHERE {ok}) AS hi, min(low) FILTER (WHERE {ok}) AS lo,
                     count(*) FILTER (WHERE {ZERO_SQL}) AS z, count(*) FILTER (WHERE {FIXTURE_SQL}) AS fx,
                     count(*) FILTER (WHERE {ok}) AS n_valid
              FROM intraday_ohlcv WHERE interval = '15m' AND datetime >= ? AND datetime < ?
              GROUP BY 1, 2)
            SELECT b.symbol, CAST(b.d AS text), b.z, b.fx, b.n_valid, b.hi, b.lo, u.high, u.low, u.close, u.volume
            FROM b LEFT JOIN nse_universe_history u ON u.symbol = b.symbol AND u.date = b.d
            WHERE b.z > 0 OR b.fx > 0 OR b.hi > u.high * 1.02 OR b.lo < u.low * 0.98
        """, (a, b)).fetchall()
        for r in rows:
            out.append(dict(zip(["symbol", "d", "z", "fx", "n_valid", "hi", "lo", "uh", "ul", "uc", "uv"], tuple(r))))
        print(f"  scanned {month}: {len(rows)} bad symbol-days", file=sys.stderr, flush=True)
        month = nxt
    seen = {}
    for t in out:
        seen.setdefault((t["symbol"], t["d"]), t)
    return list(seen.values())


def export_rows(conn, targets, path) -> int:
    by_sym = defaultdict(set)
    for t in targets:
        by_sym[t["symbol"]].add(t["d"])
    n = 0
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for sym in sorted(by_sym):
            days = sorted(by_sym[sym])
            rows = conn.execute(
                f"SELECT {', '.join(COLS)} FROM intraday_ohlcv WHERE symbol = ? AND datetime >= ? AND datetime < ? "
                "ORDER BY datetime, interval", (sym, day_bounds(days[0])[0], day_bounds(days[-1])[1])).fetchall()
            for r in rows:
                r = tuple(r)
                if r[1].astimezone(IST).date().isoformat() in by_sym[sym]:
                    w.writerow([r[0], r[1].isoformat(), *r[2:]])
                    n += 1
    return n


def upstox_payload(candles) -> dict:
    """Upstox candle rows as the column payload F.parse_bars reads."""
    rows = [(int(dt.datetime.fromisoformat(c[0]).timestamp()), *c[1:6]) for c in candles]
    return dict(zip("tohlcv", map(list, zip(*rows)))) if rows else {}


def fetch_upstox(isin, days) -> dict:
    months = defaultdict(list)
    for d in days:
        months[d[:7]].append(d)
    candles = []
    for ds in months.values():
        resp = F._http_get(UPSTOX_URL.format(isin=isin, f=ds[0], t=ds[-1]))
        time.sleep(0.15)
        if resp.status_code in (403, 429):
            raise PermissionError(f"UPSTOX refused with HTTP {resp.status_code} at {isin}")
        if resp.status_code == 400 and "Invalid Instrument key" in resp.text:
            continue
        resp.raise_for_status()
        candles += resp.json()["data"]["candles"]
    return upstox_payload(candles)


def fetch(source, sym, days, cache, isin=None) -> dict:
    """{day: [bar, ...]} for `days`, parsed by the fetcher's own parser. Cached per symbol and source."""
    path = os.path.join(cache, f"{source}_{sym}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    if source == "UPSTOX":
        return _by_day(fetch_upstox(isin, sorted(days)) if isin else None, sym, days, path)
    f_ts = int(dt.datetime.fromisoformat(day_bounds(days[0])[0]).timestamp())
    t_ts = int(dt.datetime.fromisoformat(day_bounds(days[-1])[1]).timestamp())
    if source == "ET":
        url = ET_URL.format(sym=sym.replace("&", "%26") + "EQ", f=f_ts, t=t_ts)
    else:
        sessions = (dt.date.fromisoformat(days[-1]) - dt.date.fromisoformat(days[0])).days * 5 // 7 + 2
        url = F._URL.format(scId=sym.replace("&", "%26"), from_ts=f_ts, to_ts=t_ts, countback=min(5000, sessions * 27))
    resp = F._http_get(url)
    time.sleep(0.4)
    if resp.status_code in (403, 429):
        raise PermissionError(f"{source} refused with HTTP {resp.status_code} at {sym}")
    try:
        data = resp.json()
    except ValueError:
        data = None
    return _by_day(data, sym, days, path)


def _by_day(data, sym, days, path) -> dict:
    out = defaultdict(list)
    want = set(days)
    for b in F.parse_bars(data if isinstance(data, dict) else None, sym, "15m"):
        if b["datetime"][:10] in want:
            out[b["datetime"][:10]].append(b)
    with open(path, "w") as f:
        json.dump(out, f)
    return out


def open_close_swapped(bars) -> bool:
    """A bar opens near the last bar's close. ET sends many 15m sessions with the two fields exchanged, which the
    range and last-close tests cannot see (AF-20261224-91)."""
    pairs = list(zip(bars, bars[1:]))
    as_sent = sum(abs(b["open"] - a["close"]) for a, b in pairs)
    exchanged = sum(abs(b["close"] - a["open"]) for a, b in pairs)
    return exchanged < 0.8 * as_sent


def passes(bars, t) -> bool:
    """Do a vendor's bars for one session agree with the exchange's raw day?"""
    if not bars or t["uh"] is None or not t["uc"]:
        return False
    if any(None in (b["open"], b["high"], b["low"], b["close"]) or b["high"] > t["uh"] * 1.01 or b["low"] < t["ul"] * 0.99 for b in bars):
        return False
    if abs(bars[-1]["close"] / t["uc"] - 1) > 0.02:   # the official close is a last-30-minutes average
        return False
    if len(bars) < math.ceil(0.8 * t["n_valid"]):
        return False
    if open_close_swapped(bars):
        return False
    volume = sum(b["volume"] or 0 for b in bars)
    return volume >= 0.7 * t["uv"] if t["uv"] else len(bars) >= 20


def klass(t) -> str:
    if t["fx"]:
        return "test-fixture rows"
    if t["z"]:
        return "zero-priced"
    return "outside exchange range >2%"


def step_plan(conn, d, sources=DEFAULT_SOURCES) -> None:
    os.makedirs(os.path.join(d, "fetch"), exist_ok=True)
    targets_path, rows_path = os.path.join(d, "targets.json"), os.path.join(d, "intraday_original.csv")
    if os.path.exists(targets_path):
        with open(targets_path) as f:
            targets = json.load(f)
        print(f"reusing {targets_path} ({len(targets)} symbol-days)")
    else:
        targets = find_targets(conn)
    if not os.path.exists(rows_path):   # also when targets.json was supplied: apply must have a rollback file
        n = export_rows(conn, targets, rows_path)
        with open(rows_path, newline="") as f:
            read_back = sum(1 for _ in csv.reader(f)) - 1
        assert read_back == n, f"export read back {read_back} of {n} rows"
        with open(targets_path, "w") as f:
            json.dump(targets, f)
        print(f"{len(targets)} bad symbol-days; {n} rows exported to {rows_path}")
    conn.rollback()
    by_sym = defaultdict(list)
    for t in targets:
        by_sym[t["symbol"]].append(t)
    isins = dict(tuple(r) for r in conn.execute("SELECT symbol, isin FROM nse_stocks").fetchall())
    conn.rollback()
    chosen, errors = {}, Counter()
    for i, (sym, ts) in enumerate(sorted(by_sym.items())):
        pending = [t for t in ts if t["uh"] is not None]
        for source in sources:
            if not pending:
                break
            try:
                got = fetch(source, sym, sorted(t["d"] for t in pending), os.path.join(d, "fetch"), isins.get(sym))
            except PermissionError:
                raise
            except Exception as exc:
                errors[f"{source} {type(exc).__name__}"] += 1
                if sum(errors.values()) > 100:
                    raise RuntimeError(f"too many fetch errors: {dict(errors)}") from exc
                continue
            for t in pending:
                if passes(got.get(t["d"]), t):
                    chosen[f"{sym}|{t['d']}"] = source
            pending = [t for t in pending if f"{sym}|{t['d']}" not in chosen]
        if i % 200 == 0:
            print(f"  fetched {i + 1}/{len(by_sym)} symbols, {len(chosen)} days matched", file=sys.stderr, flush=True)
    with open(os.path.join(d, "chosen.json"), "w") as f:
        json.dump(chosen, f)
    summary = Counter()
    for t in targets:
        src = chosen.get(f"{t['symbol']}|{t['d']}")
        how = (f"replace from {src}" if src else
               "delete bad rows, no source passed" if (t["z"] or t["fx"]) else "LEFT AS IS, no source passed")
        summary[(klass(t), how)] += 1
    for (c, how), n in sorted(summary.items()):
        print(f"{c}: {how}: {n} symbol-days")
    print(f"fetch errors: {dict(errors) or 'none'}")


def step_apply(conn, d) -> None:
    with open(os.path.join(d, "targets.json")) as f:
        targets = json.load(f)
    with open(os.path.join(d, "chosen.json")) as f:
        chosen = json.load(f)
    done, changed = Counter(), []
    insert = (f"INSERT INTO intraday_ohlcv ({', '.join(COLS)}) VALUES ({','.join('?' * len(COLS))}) "
              "ON CONFLICT (symbol, datetime, interval) DO NOTHING")
    cache: dict = {}
    for i, t in enumerate(sorted(targets, key=lambda t: (t["symbol"], t["d"]))):
        sym, day = t["symbol"], t["d"]
        src = chosen.get(f"{sym}|{day}")
        key = (sym, *day_bounds(day))
        where = "symbol = ? AND datetime >= ? AND datetime < ? AND interval = '15m'"
        if src:
            if (src, sym) not in cache:
                cache = {(src, sym): fetch(src, sym, [day], os.path.join(d, "fetch"))}
            bars = cache[(src, sym)][day]

            def work(bars=bars, key=key):
                conn.execute(f"DELETE FROM intraday_ohlcv WHERE {where}", key)
                for b in bars:
                    conn.execute(insert, tuple(b[c] for c in COLS))
            done[f"replaced from {src}"] += 1
        elif t["z"] or t["fx"]:
            def work(key=key):
                conn.execute(f"DELETE FROM intraday_ohlcv WHERE {where} AND ({ZERO_SQL} OR {FIXTURE_SQL})", key)
            done["bad rows deleted"] += 1
        else:
            done["left as is"] += 1
            continue
        _in_transaction(conn, work)
        changed.append([sym, day])
        if i % 500 == 0:
            print(f"  applied {i + 1}/{len(targets)}", file=sys.stderr, flush=True)
    with open(os.path.join(d, "changed.json"), "w") as f:
        json.dump(changed, f)
    print(dict(done))


def regrade_context(d):
    """-> ({symbol: sorted changed days}, context manager serving the grader the 15m bars as they were before)."""
    with open(os.path.join(d, "changed.json")) as f:
        changed = defaultdict(list)
        for sym, day in json.load(f):
            changed[sym].append(day)
    for v in changed.values():
        v.sort()
    original = defaultdict(list)
    with open(os.path.join(d, "intraday_original.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if r["interval"] == "15m" and all(r[k] for k in ("high", "low", "close")):
                original[r["symbol"]].append(
                    (dt.datetime.fromisoformat(r["datetime"]), float(r["high"]), float(r["low"]), float(r["close"])))
    import outcome_resolver as R

    @contextlib.contextmanager
    def before_repair():
        current = R._intraday_bars

        def old(sym, start, end):
            a, b = dt.datetime.fromisoformat(start), dt.datetime.fromisoformat(end)
            days = set(changed.get(sym, ()))
            rows = [tuple(r) for r in current(sym, start, end) if r[0].astimezone(IST).date().isoformat() not in days]
            return sorted(rows + [o for o in original.get(sym, ()) if a <= o[0] <= b])

        R._intraday_bars = old
        try:
            yield
        finally:
            R._intraday_bars = current

    return changed, before_repair


def holds_changed_day(changed, sym, signal_date, last_date) -> bool:
    ds = changed.get(sym)
    if not ds:
        return False
    i = bisect.bisect_right(ds, signal_date)
    return i < len(ds) and ds[i] <= (last_date or "9999")


def step_regrade_reclog(conn, d, apply) -> None:
    import regrade_outcomes_after_sweep as S
    R = S.R
    changed, before_repair = regrade_context(d)
    rows = []
    for r in conn.execute(
            "SELECT id, symbol, CAST(signal_date AS text), COALESCE(horizon_days, 15), outcome, actual_exit_price, "
            "actual_return_pct FROM recommendation_log WHERE outcome IN ('WIN','LOSS','NEUTRAL') AND entry_price IS NOT NULL "
            "AND symbol = ANY(CAST(? AS text[]))", (sorted(changed),)).fetchall():
        r = tuple(r)
        rows.append({"id": r[0], "symbol": r[1], "signal_date": r[2][:10], "horizon": int(r[3]), "outcome": r[4],
                     "actual_exit_price": r[5], "actual_return_pct": r[6]})
    calendar = R._session_calendar(conn, rows, "signal_date")
    rows = [r for r in rows if holds_changed_day(
        changed, r["symbol"], r["signal_date"], R._nth_session_after(calendar, r["signal_date"], r["horizon"]))]
    print(f"recommendation_log rows whose window holds a changed day: {len(rows)}")

    def grade():
        out = {}
        for i in range(0, len(rows), 1000):
            sink = []
            with contextlib.redirect_stdout(io.StringIO()):
                R.resolve_recommendation_log(conn, horizon_days=15, keys=[r["id"] for r in rows[i:i + 1000]], sink=sink)
            out.update({p[3]: p for p in sink})
            print(f"  graded {min(i + 1000, len(rows))}/{len(rows)}", file=sys.stderr, flush=True)
        return out

    new = grade()
    with before_repair():
        ctl = grade()
    fields = [("outcome", 0, "s"), ("actual_exit_price", 1, "n"), ("actual_return_pct", 2, "n")]
    upd, cnt, flips = [], Counter(), Counter()
    for r in rows:
        n, c = new.get(r["id"]), ctl.get(r["id"])
        ret = r["actual_return_pct"]
        impossible = ret is not None and ret <= -90
        if n is None:
            cnt["not gradable"] += 1
        elif n[0] == "PENDING":
            cnt["regrade is PENDING, left alone"] += 1
        elif S.row_same(fields, r, n):
            cnt["unchanged"] += 1
        elif not impossible and (c is None or not S.row_same(fields, r, c)):
            cnt["differs but not reproducible from the old bars, left alone"] += 1
        else:
            cnt["update"] += 1
            upd.append((r, n))
            if r["outcome"] != n[0]:
                flips[(r["outcome"], n[0])] += 1
    for key, val in sorted(cnt.items()):
        print(f"  {key}: {val}")
    print(f"  outcome changes: {sum(flips.values())} {dict(flips)}")
    if not apply or not upd:
        conn.rollback()
        return
    S.write_rollback(os.path.join(d, "recommendation_log_before.csv"), ["id", "symbol", "signal_date"] + [f[0] for f in fields],
                     [[u[0][k] for k in ["id", "symbol", "signal_date"] + [f[0] for f in fields]] for u in upd])
    total = 0
    for r, n in upd:
        total += conn.execute(
            "UPDATE recommendation_log SET outcome = ?, actual_exit_price = ?, actual_return_pct = ? "
            "WHERE id = ? AND outcome = ? AND actual_return_pct IS NOT DISTINCT FROM ?",
            (n[0], n[1], n[2], r["id"], r["outcome"], r["actual_return_pct"])).rowcount
    conn.commit()
    print(f"recommendation_log: updated {total} of {len(upd)}")


def step_regrade_intraday(conn, d, apply) -> None:
    """Update stored rows only, never insert. A row changes only if the old bars reproduce it, or it is impossible."""
    import intraday_outcome_resolver as IR
    import regrade_outcomes_after_sweep as S
    changed, _ = regrade_context(d)
    original = defaultdict(list)
    with open(os.path.join(d, "intraday_original.csv"), newline="") as f:
        for r in csv.DictReader(f):
            ts = IR._parse_ts(r["datetime"])
            if r["interval"] == "15m" and IR._on_grid(ts) and all(r[k] for k in ("open", "high", "low", "close")):
                original[(r["symbol"], ts.astimezone(IST).date().isoformat())].append(
                    (ts, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])))
    keys = ["symbol", "computed_at", "direction"]
    vals = ["entry_price", "target_1", "stop_loss", "day_high", "day_low", "day_close", "exit_price", "exit_reason",
            "pnl_pct", "outcome"]
    query = (f"SELECT symbol, CAST(computed_at AS text), direction, {', '.join(vals)} "
             "FROM intraday_recommendation_outcomes WHERE symbol = ANY(CAST(? AS text[]))")

    def stored():
        return {(r[0], r[1][:10], r[2]): tuple(r)[3:] for r in conn.execute(query, (sorted(changed),)).fetchall()
                if r[1][:10] in changed[r[0]]}

    before = stored()
    by_date = defaultdict(set)
    for sym, day, _direction in before:
        by_date[day].add(sym)
    load_recs, load_bars = IR._load_recs, IR._load_bars

    def grade(bars_loader):
        try:
            IR._load_bars = bars_loader
            for day, syms in sorted(by_date.items()):
                IR._load_recs = lambda c, x, direction, s=syms: [r for r in load_recs(c, x, direction) if r["symbol"] in s]
                for direction in ("LONG", "SHORT"):
                    IR._resolve_direction(conn, day, direction)
            return stored()
        finally:
            IR._load_recs, IR._load_bars = load_recs, load_bars
            conn.rollback()

    def old_bars(c, day, syms):
        return {s: sorted(original[(s, day)]) for s in syms if original.get((s, day))}

    new = grade(load_bars)
    ctl = grade(old_bars)
    assert stored() == before, "a dry pass left rows behind"
    upd, cnt = [], Counter()
    for k, old in before.items():
        n, c = new[k], ctl[k]
        pnl = old[vals.index("pnl_pct")]
        impossible = (old[vals.index("exit_price")] or 0) <= 0 or (pnl is not None and pnl <= -90)
        if n == old:
            cnt["unchanged or not gradable on the new bars"] += 1
        elif not impossible and c != old:
            cnt["differs but not reproducible from the old bars, left alone"] += 1
        else:
            cnt["update (stored value impossible)" if impossible else "update (old bars reproduce the stored row)"] += 1
            upd.append(k)
    print(f"intraday_recommendation_outcomes rows on a changed day: {len(before)}")
    for key, val in sorted(cnt.items()):
        print(f"  {key}: {val}")
    print(f"  outcome changes: {dict(Counter((before[k][-1], new[k][-1]) for k in upd if before[k][-1] != new[k][-1]))}")
    for k in upd[:150]:
        show = lambda t: (t[0], t[6], t[7], t[8], t[9])
        print(f"    {k}: entry/exit/reason/pnl/outcome {show(before[k])} -> {show(new[k])}")
    if not apply or not upd:
        conn.rollback()
        return
    S.write_rollback(os.path.join(d, "intraday_recommendation_outcomes_before.csv"), keys + vals,
                     [list(k) + list(before[k]) for k in upd])
    total = 0
    for k in upd:
        total += conn.execute(
            f"UPDATE intraday_recommendation_outcomes SET {', '.join(v + ' = ?' for v in vals)}, "
            "resolved_at = CURRENT_TIMESTAMP WHERE symbol = ? AND CAST(computed_at AS text) LIKE ? AND direction = ?",
            (*new[k], k[0], k[1] + "%", k[2])).rowcount
    conn.commit()
    print(f"intraday_recommendation_outcomes: updated {total} of {len(upd)}")


def step_regrade(conn, d, apply) -> None:
    import regrade_outcomes_after_sweep as S
    R = S.R
    changed, before_repair = regrade_context(d)

    uni = []
    syms = sorted(changed)
    for c in range(0, len(syms), 200):
        for r in conn.execute(
                "SELECT unified_signal_id, symbol, CAST(signal_date AS text), horizon_days, entry_price, "
                "CAST(check_date AS text), exit_price, outcome, return_pct, exit_reason, intraday_max_return_pct, "
                f"intraday_min_return_pct FROM unified_signal_outcomes WHERE outcome IN {S.STORED_OUTCOMES} "
                "AND symbol = ANY(CAST(? AS text[]))", (syms[c:c + 200],)).fetchall():
            r = tuple(r)
            if holds_changed_day(changed, r[1], r[2][:10], r[5][:10] if r[5] else None):
                uni.append(dict(zip(["id", "symbol", "signal_date", "horizon", "entry_price", "check_date", "exit_price",
                                     "outcome", "return_pct", "exit_reason", "intraday_max_return_pct",
                                     "intraday_min_return_pct"], (r[0], r[1], r[2][:10], int(r[3])) + r[4:])))
    print(f"unified_signal_outcomes rows whose window holds a changed day: {len(uni)}")
    _, new = S.grade(conn, [], uni)

    with before_repair():
        _, ctl = S.grade(conn, [], uni)

    upd, cnt, flips = [], Counter(), Counter()
    for r in uni:
        k = (r["id"], r["horizon"])
        n, c = new.get(k), ctl.get(k)
        mn, mx = r["intraday_min_return_pct"], r["intraday_max_return_pct"]
        impossible = (mn is not None and mn <= -90) or (mx is not None and mx >= 99)
        if n is None:
            cnt["not gradable"] += 1
        elif n[8] == "PENDING":
            cnt["regrade is PENDING, left alone"] += 1
        elif S.row_same(S.UNI_FIELDS, r, n):
            cnt["unchanged"] += 1
        elif not impossible and (c is None or not S.row_same(S.UNI_FIELDS, r, c)):
            cnt["differs but not reproducible from the old bars, left alone"] += 1
        else:
            cnt["update (stored value impossible)" if impossible else "update (old bars reproduce the stored row)"] += 1
            upd.append((r, n))
            if r["outcome"] != n[8]:
                flips[(r["outcome"], n[8])] += 1
    for key, val in sorted(cnt.items()):
        print(f"  {key}: {val}")
    print(f"  outcome changes: {sum(flips.values())} {dict(flips)}")
    if not apply or not upd:
        conn.rollback()
        return
    keyc = ["id", "symbol", "signal_date", "horizon"]
    S.write_rollback(os.path.join(d, "unified_signal_outcomes_before.csv"), keyc + [f[0] for f in S.UNI_FIELDS],
                     [[u[0][k] for k in keyc] + [u[0][f[0]] for f in S.UNI_FIELDS] for u in upd])
    total = 0
    for i in range(0, len(upd), 1000):
        part = upd[i:i + 1000]
        op = S._update_op("unified_signal_outcomes", "unified_signal_outcomes", S.UNI_FIELDS, None,
                          "e.unified_signal_id = v.i AND e.horizon_days = v.h", part,
                          [("i", [u[0]["id"] for u in part], "bigint"), ("h", [u[0]["horizon"] for u in part], "bigint")])
        total += conn.execute(op.apply_sql, op.params).rowcount
        conn.commit()
    print(f"unified_signal_outcomes: updated {total} of {len(upd)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--step", required=True, choices=["plan", "apply", "regrade", "regrade-reclog", "regrade-intraday"])
    ap.add_argument("--dir", required=True, help="export, fetch cache and rollback files")
    ap.add_argument("--apply", action="store_true", help="regrade: write (default dry-run)")
    ap.add_argument("--sources", default=",".join(DEFAULT_SOURCES), help="plan: vendors to try, in order (ET, MC, UPSTOX)")
    args = ap.parse_args()
    conn = connect()
    try:
        if args.step == "plan":
            step_plan(conn, args.dir, args.sources.split(","))
        elif args.step == "apply":
            step_apply(conn, args.dir)
        else:
            {"regrade": step_regrade, "regrade-reclog": step_regrade_reclog,
             "regrade-intraday": step_regrade_intraday}[args.step](conn, args.dir, args.apply)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
