#!/usr/bin/env python3
"""Close published unified_signals: ACTIVE -> COMPLETED (target) / FAILED (stop) / EXPIRED (time).

Until 2026-10-01 nothing did this (AF-20261001-37). signals.ts's updateSignalAccuracy, the only
closer, had no caller; COMPLETED/FAILED came from one-off manual backfills with no validity
window, and 90,755 technical signals sat ACTIVE back to June -- shown as live to every reader.

Every signal now has a validity window in TRADING SESSIONS after the signal, by source
(`unified_signals.horizon_sessions`, stamped here):
  screener        0   the Trendlyne INTRADAY scan: closes inside its own session, on 15m bars
                      strictly after signal_generated_at; no touch -> square-off at the last bar
  technical_scan  5   recommendation_log carries the same signals at horizon_days = 5
  everything else 15  ATR swing levels (technical, AI) and platform/createSignal's 15-day horizon
The first level touched decides (published levels, not re-based); a bar that touches both is a
stop (the path inside a bar is unknown -- booking the win would inflate every rate); a bar that
opens through a level fills at its open. No touch by the window's last session -> EXPIRED at its
close. A window that has not finished stays ACTIVE. Win rates are NOT computed from this status:
outcome_resolver grades the same signals in unified_signal_outcomes with costs; this is the
lifecycle a reader sees.

Statuses a reader can meet: ACTIVE (open), COMPLETED / FAILED / EXPIRED (written here), and
WITHDRAWN (a screener-driven swing/positional signal whose symbol left every screener list; see
withdraw_lapsed_signals) and INVALIDATED_CONFLICT -- written by trendlyneScreener.ts when the same symbol-day fires both a BUY
and a SELL (the screener scan carries no direction). That row is withdrawn, not a trade: this
module never reopens it and outcome_resolver skips it.

Run: python signal_lifecycle.py [--dry-run]
"""
import bisect
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from db_compat import connect
from intraday_outcome_resolver import _load_bars, paper_trade

HORIZON_SESSIONS = {'screener': 0, 'technical_scan': 5}
DEFAULT_HORIZON = 15
IST = timezone(timedelta(hours=5, minutes=30))
MARKET_CLOSE = datetime.strptime('15:30', '%H:%M').time()


def horizon_for(source: str) -> int:
    return HORIZON_SESSIONS.get(source, DEFAULT_HORIZON)


def session_is_finished(sig_day: str, sessions, now=None) -> bool:
    """True once a signal's own NSE session has ended.

    A later OHLCV session is definitive. For today's session, the old code waited for that later
    row, so intraday signals stayed ACTIVE until the next night. The post-close resolver can use
    the clock once today's daily bar exists in ``sessions``; it still cannot close a future or
    absent session by assumption.
    """
    if not sessions:
        return False
    latest = sessions[-1]
    if latest > sig_day:
        return True
    if latest < sig_day:
        return False
    current = now or datetime.now(IST)
    if current.tzinfo is None:
        current = current.replace(tzinfo=IST)
    else:
        current = current.astimezone(IST)
    today = current.date().isoformat()
    return today > sig_day or (today == sig_day and current.time().replace(tzinfo=None) >= MARKET_CLOSE)


def _is_long(entry, target, stop):
    if target is not None and stop is not None and target != stop:
        return target > stop
    if stop is not None and entry:
        return stop < entry
    if target is not None and entry:
        return target > entry
    return None


def close_swing(bars, entry, target, stop, window_complete):
    """bars: [(date, open, high, low, close)] for the window's sessions, chronological.
    Returns (status, closed_at, exit_price, exit_reason) or None while still open."""
    long = _is_long(entry, target, stop)
    for d, o, h, l, c in bars:
        if long is not None and stop is not None:
            if (l <= stop) if long else (h >= stop):
                gapped = (o <= stop) if long else (o >= stop)
                return 'FAILED', d, o if gapped else stop, 'STOP'
        if long is not None and target is not None:
            if (h >= target) if long else (l <= target):
                gapped = (o >= target) if long else (o <= target)
                return 'COMPLETED', d, o if gapped else target, 'TARGET'
    if not window_complete:
        return None
    if not bars:
        return 'EXPIRED', None, None, 'NO_BARS'
    return 'EXPIRED', bars[-1][0], bars[-1][4], 'TIME_EXIT'


def _close_intraday(fwd, target, stop, daily_close, entry):
    """fwd: 15m (ts, o, h, l, c) bars strictly after the signal, same session."""
    long = _is_long(entry, target, stop)
    if fwd and long is not None and target is not None and stop is not None:
        exit_p, reason, _, _ = paper_trade(fwd[0][1], target, stop,
                                           [b[1:] for b in fwd], 'LONG' if long else 'SHORT')
        status = {'STOP': 'FAILED', 'TARGET': 'COMPLETED'}.get(reason, 'EXPIRED')
        return status, exit_p, {'CLOSE': 'TIME_EXIT'}.get(reason, reason)
    if fwd:
        return 'EXPIRED', fwd[-1][4], 'TIME_EXIT'
    # No 15m bars after the signal: squared off at the session close; touches unknown.
    return 'EXPIRED', daily_close, 'TIME_EXIT_DAILY'


def run(conn, dry_run: bool = False, now=None) -> dict:
    rows = conn.execute("""
        SELECT id, symbol, (signal_date AT TIME ZONE 'Asia/Kolkata')::date AS sig_day,
               signal_generated_at, signal_source, entry_price, target_price, stop_loss
        FROM unified_signals WHERE status = 'ACTIVE'
    """).fetchall()
    counts = defaultdict(int)
    if rows:
        since = min(r[2] for r in rows)
        sessions = [str(r[0])[:10] for r in conn.execute(
            "SELECT DISTINCT date FROM stock_ohlcv WHERE date >= ? ORDER BY date", (since,)).fetchall()]
        bars = defaultdict(list)
        for s, d, o, h, l, c in conn.execute(
                "SELECT symbol, date, open, high, low, close FROM stock_ohlcv "
                "WHERE date >= ? AND symbol = ANY(?) AND COALESCE(is_suspect, 0) = 0 ORDER BY date",
                (since, list({r[1] for r in rows}))).fetchall():
            bars[s].append((str(d)[:10], float(o), float(h), float(l), float(c)))

        intraday = defaultdict(list)   # sig_day -> rows
        updates = []
        for rid, sym, sig_day, gen_at, source, entry, target, stop in rows:
            sig_day = str(sig_day)[:10]
            entry = float(entry) if entry is not None else None
            target = float(target) if target is not None else None
            stop = float(stop) if stop is not None else None
            h = horizon_for(source)
            if h == 0:
                if session_is_finished(sig_day, sessions, now):
                    intraday[sig_day].append((rid, sym, gen_at, entry, target, stop))
                continue
            i0 = bisect.bisect_right(sessions, sig_day)
            window = set(sessions[i0:i0 + h])
            res = close_swing([b for b in bars[sym] if b[0] in window], entry, target, stop,
                              len(window) == h)
            if res:
                updates.append((res[0], res[1], res[2], res[3], h, rid))

        for day, recs in intraday.items():
            bars15 = _load_bars(conn, day, sorted({r[1] for r in recs}))
            for rid, sym, gen_at, entry, target, stop in recs:
                ts = gen_at if isinstance(gen_at, datetime) else datetime.fromisoformat(str(gen_at))
                fwd = [b for b in bars15.get(sym, []) if b[0] > ts]
                daily = next((b[4] for b in bars[sym] if b[0] == day), None)
                status, px, reason = _close_intraday(fwd, target, stop, daily, entry)
                updates.append((status, day, px, reason, 0, rid))

        for u in updates:
            counts[u[0]] += 1
        if dry_run:
            counts['rec_log_expired'] = expire_stale_recommendations(conn, dry_run=True)
            print(f"[signal-lifecycle] DRY RUN: would close {dict(counts)} of {len(rows)} active")
            return dict(counts)
        # PostgreSQL hard limit: 65,535 bind parameters per statement.
        # With 6 params per row, >10,922 rows in one executemany() raises
        # sqlalche.me/e/20/f405 (seen live 2026-10-02 with 15,301 updates).
        # Chunk at 1,000 rows (6,000 params) — 10× headroom even at today's volume.
        CHUNK = 1_000
        for i in range(0, len(updates), CHUNK):
            conn.executemany(
                "UPDATE unified_signals SET status = ?, closed_at = ?, exit_price = ?, exit_reason = ?, "
                "horizon_sessions = ? WHERE id = ? AND status = 'ACTIVE'", updates[i:i + CHUNK])
    for source, h in list(HORIZON_SESSIONS.items()) + [(None, DEFAULT_HORIZON)]:
        if source is None:
            conn.execute("UPDATE unified_signals SET horizon_sessions = ? WHERE horizon_sessions IS NULL "
                         "AND signal_source NOT IN ({})".format(",".join("?" * len(HORIZON_SESSIONS))),
                         (h, *HORIZON_SESSIONS))
        else:
            conn.execute("UPDATE unified_signals SET horizon_sessions = ? WHERE horizon_sessions IS NULL "
                         "AND signal_source = ?", (h, source))
    counts['rec_log_expired'] = expire_stale_recommendations(conn, dry_run)
    counts['withdrawn'] = withdraw_lapsed_signals(conn, dry_run)
    conn.commit()
    counts = dict(counts)
    print(f"[signal-lifecycle] {len(rows)} active examined; closed {counts}")
    return counts


def settle_same_day_exits(conn, lo, hi, dry_run: bool = False) -> int:
    """Close same-day signals again on their settled bars (AF-20261228-09); returns how many rows change.

    At 16:55 the last bar of a stock without a closing auction still holds the vendor's copy of the official close, an
    average of the last half hour. The exit is the last trade, or the auction price where there is an auction.
    Rows closed on a later day than their own (one-off repairs up to 2026-10-01) follow another rule and stay."""
    by_day = defaultdict(list)
    for r in conn.execute("""
            SELECT s.id, s.symbol, CAST(s.closed_at AS text), s.signal_generated_at, s.entry_price, s.target_price,
                   s.stop_loss, s.status, s.exit_price, s.exit_reason
            FROM unified_signals s
            JOIN intraday_day_check k ON k.symbol = s.symbol AND k.trade_date = s.closed_at AND k.status = 'verified'
            WHERE s.horizon_sessions = 0 AND s.closed_at BETWEEN ? AND ?
              AND s.closed_at = (s.signal_date AT TIME ZONE 'Asia/Kolkata')::date
              AND s.exit_reason IN ('STOP', 'TARGET', 'TIME_EXIT', 'TIME_EXIT_DAILY')
              AND s.signal_generated_at IS NOT NULL""", (lo, hi)).fetchall():
        by_day[r[2]].append(tuple(r))
    updates = []
    for day, rows in by_day.items():
        bars = _load_bars(conn, day, sorted({r[1] for r in rows}))
        for rid, sym, _, gen_at, entry, target, stop, *was in rows:
            if sym not in bars:
                continue
            ts = gen_at if isinstance(gen_at, datetime) else datetime.fromisoformat(str(gen_at))
            # A call made during the last bar has no later bar: it is still sold at that bar's close.
            new = _close_intraday([b for b in bars[sym] if b[0] > ts] or bars[sym][-1:], target, stop, None, entry)
            if (new[0], new[2]) != (was[0], was[2]) or was[1] is None or abs(new[1] - was[1]) >= 0.005:
                updates.append((*new, rid))
    if updates and not dry_run:
        conn.executemany("UPDATE unified_signals SET status = ?, exit_price = ?, exit_reason = ? WHERE id = ?", updates)
        conn.commit()
    return len(updates)


MEMBERSHIP_TABLES = ('trendlyne_screener_stocks', 'moneycontrol_screener_stocks',
                     'etnow_screener_stocks', 'et_marketstats_screener_stocks')


def withdraw_lapsed_signals(conn, dry_run: bool = False, today=None) -> int:
    """ACTIVE swing/positional signals driven by screeners whose symbol is on no screener list now
    -> WITHDRAWN (AF-20261210-06). Price-only signals have no non-price driver and are untouched, as
    are intraday-source signals (they close inside their own session). The signal stops being a new
    entry; outcome_resolver still grades it. Skipped when any membership table has no sighting in
    the last 3 days: an empty or stale table is a failed sync, not a lapse."""
    today = today or datetime.now(IST).date()
    fresh_after = (today - timedelta(days=3)).isoformat()
    for table in MEMBERSHIP_TABLES:
        n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE last_seen >= ?", (fresh_after,)).fetchone()[0]
        if not n:
            return 0
    union = " UNION ".join(f"SELECT symbol FROM {t}" for t in MEMBERSHIP_TABLES)
    where = ("status = 'ACTIVE' AND signal_source <> 'screener' AND "
             "(COALESCE(screener_tier1_count, 0) > 0 OR COALESCE(screener_momentum_score, 0) > 0) "
             f"AND symbol NOT IN ({union})")
    n = conn.execute(f"SELECT COUNT(*) FROM unified_signals WHERE {where}").fetchone()[0]
    if n and not dry_run:
        conn.execute(f"UPDATE unified_signals SET status = 'WITHDRAWN', closed_at = ?, "
                     f"exit_reason = 'DRIVER_LAPSED' WHERE {where}", (today.isoformat(),))
    return int(n)


def expire_stale_recommendations(conn, dry_run: bool = False) -> int:
    """recommendation_log rows whose horizon has elapsed but which never graded stay ACTIVE
    forever -- 21,638 of them on 2026-10-01, the oldest from 2026-05-18 at horizon 15, and
    trailingStopUpdater ratchets a stop on every one of them each run as if it were an open
    position. The cutoff per horizon is the h-th most recent SESSION in stock_ohlcv (never
    today - h days). EXPIRED does not block grading: the resolver selects on outcome, not
    status."""
    horizons = [int(r[0]) for r in conn.execute(
        "SELECT DISTINCT COALESCE(horizon_days, ?) FROM recommendation_log WHERE status = 'ACTIVE'",
        (DEFAULT_HORIZON,)).fetchall()]
    n = 0
    for h in sorted(horizons):
        sessions = [str(r[0])[:10] for r in conn.execute(
            "SELECT DISTINCT date FROM stock_ohlcv ORDER BY date DESC LIMIT ?", (h,)).fetchall()]
        if len(sessions) < h:
            continue
        cutoff = sessions[-1]           # h sessions have passed for anything before this date
        if dry_run:
            n += conn.execute(
                "SELECT COUNT(*) FROM recommendation_log WHERE status = 'ACTIVE' "
                "AND COALESCE(horizon_days, ?) = ? AND signal_date < ?",
                (DEFAULT_HORIZON, h, cutoff)).fetchone()[0]
            continue
        cur = conn.execute(
            "UPDATE recommendation_log SET status = 'EXPIRED' WHERE status = 'ACTIVE' "
            "AND COALESCE(horizon_days, ?) = ? AND signal_date < ?",
            (DEFAULT_HORIZON, h, cutoff))
        n += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
    if dry_run:
        print(f"[signal-lifecycle] DRY RUN: would expire {n} stale ACTIVE recommendation_log rows")
    return n


if __name__ == '__main__':
    import sys
    c = connect()
    try:
        run(c, dry_run='--dry-run' in sys.argv)
    finally:
        c.close()
