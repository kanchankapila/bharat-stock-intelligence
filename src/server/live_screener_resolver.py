#!/usr/bin/env python3
"""
Live Screener Outcome Resolver.
Resolves EOD outcomes (1d, 3d, 5d returns) plus a same-day (intraday) return for
live_screener_appearances.
"""

import sys
import time
import datetime
from db_compat import connect, read_df, use_postgres, try_advisory_lock, release_advisory_lock

NIFTY_SYMBOL = "NIFTY50"

# Max plausible same-day deviation between the intraday_ohlcv last bar and the daily close
# before treating the intraday price as a bad symbol/provider mapping rather than real price
# action -- same guard intraday_ranker.py applies (PLAUSIBLE_INTRADAY_DEVIATION) after a live
# mcsymbol mismatch produced a 54x price jump for one symbol.
INTRADAY_DEVIATION_CAP = 0.30

# Batched pending-row cap per run: the resolver used to do 3-5 per-row DB round
# trips against stock_ohlcv (see git history) and fell 360k+ rows behind because
# of it. It's now a single windowed pre-load + in-memory lookup, but we still cap
# a single run so one invocation can't hold the write transaction open for hours
# against a pathological backlog — remaining rows just get picked up next run.
MAX_PER_RUN = 50_000

# Wall-clock budget for draining pages in one run. The caller's step timeout is 20 min
# (jobs/operations.jobs.ts) and one page takes ~1-2 min, so 14 min leaves room to finish the
# page in flight.
RUN_BUDGET_S = 14 * 60


def _ret(entry, exit_p):
    if entry is None or exit_p is None or entry == 0:
        return None
    return round((exit_p - entry) / entry * 100, 4)


class _PriceSeries:
    """Sorted (date, close) lookup for one symbol, replacing the old per-row
    `WHERE date > ? ORDER BY date LIMIT n` / `WHERE date >= ? ORDER BY date LIMIT 1`
    queries with in-memory index math."""

    def __init__(self, dates, closes):
        self.dates = dates      # sorted ascending, list[str] "YYYY-MM-DD"
        self.closes = closes

    def on_or_after(self, start_date: str):
        import bisect
        idx = bisect.bisect_left(self.dates, start_date)
        return self.closes[idx] if idx < len(self.dates) else None

    def n_days_after(self, start_date: str, n: int):
        import bisect
        idx = bisect.bisect_right(self.dates, start_date)
        target = idx + n - 1
        return self.closes[target] if target < len(self.dates) else None


def _load_price_series(symbols, start_date: str) -> dict:
    """One windowed query for every symbol touched by the pending batch,
    instead of a query per (symbol, lookup) pair."""
    symbols = sorted(set(symbols) | {NIFTY_SYMBOL})
    if use_postgres():
        df = read_df(
            "SELECT symbol, date, close FROM stock_ohlcv "
            "WHERE symbol = ANY(?) AND date >= ? ORDER BY symbol, date",
            (symbols, start_date),
        )
    else:
        placeholders = ",".join(["?"] * len(symbols))
        df = read_df(
            f"SELECT symbol, date, close FROM stock_ohlcv "
            f"WHERE symbol IN ({placeholders}) AND date >= ? ORDER BY symbol, date",
            (*symbols, start_date),
        )
    if df.empty:
        return {}
    df["date"] = df["date"].astype(str).str.slice(0, 10)
    out = {}
    for sym, g in df.groupby("symbol", sort=False):
        out[sym] = _PriceSeries(g["date"].tolist(), g["close"].tolist())
    return out


def _load_intraday_close_series(symbols, start_date: str, end_date_exclusive: str) -> dict:
    """Last intraday_ohlcv bar's close per (symbol, appearance-date) -- the same-day exit
    price behind return_intraday. Callers fall back to the daily close (from
    _load_price_series) when a symbol/date has no intraday bars, e.g. intraday_fetcher.py
    hadn't run yet for that day."""
    if not symbols:
        return {}
    symbols = sorted(set(symbols))
    if use_postgres():
        df = read_df(
            "SELECT symbol, datetime::date AS d, close FROM intraday_ohlcv "
            "WHERE symbol = ANY(?) AND datetime >= ? AND datetime < ? "
            "ORDER BY symbol, datetime",
            (symbols, start_date, end_date_exclusive),
        )
    else:
        placeholders = ",".join(["?"] * len(symbols))
        df = read_df(
            f"SELECT symbol, substr(datetime,1,10) AS d, close FROM intraday_ohlcv "
            f"WHERE symbol IN ({placeholders}) AND datetime >= ? AND datetime < ? "
            f"ORDER BY symbol, datetime",
            (*symbols, start_date, end_date_exclusive),
        )
    if df.empty:
        return {}
    df["d"] = df["d"].astype(str).str.slice(0, 10)
    last = df.groupby(["symbol", "d"], sort=False).tail(1)
    return {(r["symbol"], r["d"]): r["close"] for _, r in last.iterrows()}


def _load_raw_closes(symbols, start_date: str, end_date_exclusive: str) -> dict:
    """{(symbol, date): exchange close} from nse_universe_history. It is never back-adjusted, so it
    shares the basis of the live entry price and of intraday bars (AF-20261211-08)."""
    if not symbols:
        return {}
    df = read_df(
        "SELECT symbol, date, close FROM nse_universe_history WHERE symbol = ANY(?) AND date >= ? "
        "AND date < ? AND series IN ('EQ','BE','SM','ST') AND close > 0",
        (sorted(set(symbols)), start_date, end_date_exclusive),
    )
    return {(r["symbol"], str(r["date"])[:10]): float(r["close"]) for _, r in df.iterrows()}


def _same_day_exit(entry_price, intraday_close, raw_close, entry_close):
    """The first raw-basis candidate within INTRADAY_DEVIATION_CAP of the live entry price.
    Comparing against the daily close instead rejected every raw bar on a day before a split (the
    daily series is back-adjusted) and graded the trade at the adjusted close: F-1, e.g. -49.5%.
    The last resort keeps return_intraday non-NULL, which the pending query would re-select."""
    for c in (intraday_close, raw_close):
        if c is not None and entry_price and abs(c - entry_price) / entry_price <= INTRADAY_DEVIATION_CAP:
            return c
    return entry_close


def _grade(symbol, entry_price, run_ts, prices, intraday_closes, raw_closes):
    """(r1, r3, r5, r_intraday, alpha_3d) for one appearance: the job's and the regrade's arithmetic."""
    series = prices.get(symbol)
    entry_close = series.on_or_after(run_ts) if series else None
    if entry_close is None:
        entry_close = entry_price      # use live price as fallback
    c1 = series.n_days_after(run_ts, 1) if series else None
    c3 = series.n_days_after(run_ts, 3) if series else None
    c5 = series.n_days_after(run_ts, 5) if series else None
    r1, r3, r5 = _ret(entry_close, c1), _ret(entry_close, c3), _ret(entry_close, c5)
    # Same-day exit, from entry_price: the live price captured the moment the NiftyTrader filter
    # matched, which is what an intraday trade would actually enter at.
    r_intraday = _ret(entry_price, _same_day_exit(entry_price, intraday_closes.get((symbol, run_ts)),
                                                  raw_closes.get((symbol, run_ts)), entry_close))
    alpha_3d = None
    nifty = prices.get(NIFTY_SYMBOL)
    if r3 is not None and nifty is not None:
        n_e = nifty.on_or_after(run_ts)
        n3 = nifty.n_days_after(run_ts, 3)
        if n_e and n3:
            nifty_r3 = _ret(n_e, n3)
            alpha_3d = round(r3 - nifty_r3, 4) if nifty_r3 is not None else None
    return r1, r3, r5, r_intraday, alpha_3d


HORIZONS = (1, 3, 5)


def cutoffs_from_dates(dates) -> dict:
    """{n: date}: an appearance dated D has its n-th later session stored once D < the n-th latest
    session (_PriceSeries.n_days_after). With too little history every row stays eligible."""
    latest = sorted({str(d)[:10] for d in dates}, reverse=True)
    return {n: latest[n - 1] if len(latest) >= n else "9999-12-31" for n in HORIZONS}


def _session_cutoffs(conn) -> dict:
    rows = conn.execute(
        "SELECT DISTINCT date FROM stock_ohlcv WHERE symbol = ? AND date >= current_date - 30 "
        "ORDER BY date DESC LIMIT 5", (NIFTY_SYMBOL,)).fetchall()
    return cutoffs_from_dates(r[0] for r in rows)


def _resolve_batch(conn, dry_run, after, cutoffs=None):
    """Resolve one MAX_PER_RUN page of pending appearances, oldest first, starting strictly
    after the keyset `after` = (created_at, id). Returns (selected, resolved, last_key).

    `after` is what stops a row that cannot resolve (no price series: `continue` below, so no
    outcome row is ever written) from being re-selected as the head of every page.

    A row that already has an outcome comes back only when a missing horizon's session has
    closed (`cutoffs`). Re-selecting every NULL return_5d each run filled the whole budget with
    ~1M rows that could not change, and new appearances got no outcome (AF-20261210-07)."""
    cutoffs = cutoffs or cutoffs_from_dates([])
    cursor_sql = "AND (r.created_at, a.id) > (?, ?)" if after else ""
    day = "substr(r.created_at::text, 1, 10)"
    pending = conn.execute(f"""
        SELECT a.id          AS app_id,
               a.symbol,
               a.filter_key,
               a.price       AS entry_price,
               r.created_at  AS run_ts
        FROM   live_screener_appearances a
        JOIN   live_screener_runs r ON a.run_id = r.id
        LEFT   JOIN live_screener_outcomes o ON a.id = o.appearance_id
        WHERE  (o.appearance_id IS NULL OR o.return_intraday IS NULL
                OR (o.return_1d IS NULL AND {day} < ?)
                OR (o.return_3d IS NULL AND {day} < ?)
                OR (o.return_5d IS NULL AND {day} < ?))
               {cursor_sql}
        ORDER  BY r.created_at ASC, a.id ASC
        LIMIT  {MAX_PER_RUN}
    """, (cutoffs[1], cutoffs[3], cutoffs[5]) + (tuple(after) if after else ())).fetchall()

    if not pending:
        return 0, 0, after

    symbols = {row[1] for row in pending}
    min_run_ts = min(str(row[4])[:10] for row in pending)
    max_run_ts = max(str(row[4])[:10] for row in pending)
    intraday_end_bound = (datetime.date.fromisoformat(max_run_ts) + datetime.timedelta(days=1)).isoformat()
    prices = _load_price_series(symbols, min_run_ts)
    intraday_closes = _load_intraday_close_series(symbols, min_run_ts, intraday_end_bound)
    raw_closes = _load_raw_closes(symbols, min_run_ts, intraday_end_bound)

    resolved = 0
    to_write = []

    for row in pending:
        app_id, symbol, filter_key, entry_price, run_ts = (
            row[0], row[1], row[2], row[3], str(row[4])[:10]
        )
        r1, r3, r5, r_intraday, alpha_3d = _grade(symbol, entry_price, run_ts, prices, intraday_closes, raw_closes)
        if r1 is None and r3 is None and r5 is None and r_intraday is None:
            continue

        if dry_run:
            print(f"  [DRY] {app_id} {symbol}: intraday={r_intraday}% 1d={r1}% 3d={r3}% 5d={r5}% alpha3d={alpha_3d}%")
        else:
            to_write.append((app_id, symbol, filter_key, run_ts, entry_price, r1, r3, r5, r_intraday))
        resolved += 1

    if not dry_run and to_write:
        CHUNK = 1000
        for i in range(0, len(to_write), CHUNK):
            conn.executemany("""
                INSERT INTO live_screener_outcomes
                    (appearance_id, symbol, filter_key, appeared_at,
                     entry_price, return_1d, return_3d, return_5d, return_intraday)
                VALUES (?,?,?,?,?,?,?,?,?)
                ON CONFLICT(appearance_id) DO UPDATE SET
                    return_1d = excluded.return_1d,
                    return_3d = excluded.return_3d,
                    return_5d = excluded.return_5d,
                    return_intraday = excluded.return_intraday
            """, to_write[i:i + CHUNK])
        conn.commit()

    last = pending[-1]
    return len(pending), resolved, (last[4], last[0])


# An outcome is graded once, from stock_ohlcv as it stands then. A split or bonus back-adjusted into
# stock_ohlcv AFTER that leaves the row on the old basis for ever: TECHM's pre-bonus week read a
# median return_5d of -45.6% for a +2..9% move (AF-20261211-08). Each run re-grades the appearances
# in the WINDOW_BEFORE_EX_DAYS before every ex-date of the last REGRADE_LOOKBACK_DAYS and writes the
# rows whose returns changed.
# ponytail: an adjustment that lands more than REGRADE_LOOKBACK_DAYS after its ex-date is missed;
# run `--regrade-since=YYYY-MM-DD` after such a repair.
REGRADE_LOOKBACK_DAYS = 30
WINDOW_BEFORE_EX_DAYS = 14


def _changed(old, new):
    return any((o is None) != (n is None) or (o is not None and abs(o - n) > 1e-3) for o, n in zip(old, new))


def regrade_adjusted_windows(conn, since: str, window_days: int = WINDOW_BEFORE_EX_DAYS,
                             dry_run=False, backup_path=None) -> tuple:
    """Re-grade outcomes of appearances dated in the `window_days` before an ex-date on/after `since`
    and write those whose returns changed. Returns (candidates, changed)."""
    rows = conn.execute("""
        SELECT DISTINCT a.id, a.symbol, a.price, r.created_at,
               o.return_1d, o.return_3d, o.return_5d, o.return_intraday
        FROM   ohlcv_adjustment_factors f
        JOIN   live_screener_appearances a ON a.symbol = f.symbol
        JOIN   live_screener_runs r ON r.id = a.run_id
        JOIN   live_screener_outcomes o ON o.appearance_id = a.id
        WHERE  f.ex_date >= ? AND abs(f.factor - 1) > 0.02
          AND  r.created_at::date >= f.ex_date - ? AND r.created_at::date < f.ex_date
    """, (since, window_days)).fetchall()
    if not rows:
        return 0, 0
    symbols = {r[1] for r in rows}
    days = sorted(str(r[3])[:10] for r in rows)
    end = (datetime.date.fromisoformat(days[-1]) + datetime.timedelta(days=1)).isoformat()
    prices = _load_price_series(symbols, days[0])
    intraday_closes = _load_intraday_close_series(symbols, days[0], end)
    raw_closes = _load_raw_closes(symbols, days[0], end)
    changes = []
    for app_id, symbol, price, created_at, *old in rows:
        new = _grade(symbol, price, str(created_at)[:10], prices, intraday_closes, raw_closes)[:4]
        if _changed(old, new):
            changes.append((app_id, symbol, str(created_at)[:10], old, new))
    if changes and not dry_run:
        if backup_path:
            import csv
            with open(backup_path, "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["appearance_id", "symbol", "day", "return_1d", "return_3d", "return_5d", "return_intraday"])
                w.writerows([c[0], c[1], c[2], *c[3]] for c in changes)
        conn.executemany("UPDATE live_screener_outcomes SET return_1d = ?, return_3d = ?, return_5d = ?, "
                         "return_intraday = ? WHERE appearance_id = ?", [(*c[4], c[0]) for c in changes])
        conn.commit()
    return len(rows), len(changes)


def resolve_outcomes(dry_run=False, conn=None, budget_s=RUN_BUDGET_S):
    """Drain the pending backlog in committed MAX_PER_RUN pages until it is empty or the time
    budget is spent (AF-20261003-10).

    A run used to resolve ONE page of 50,000 rows. Appearances arrive at ~260,000 a day and the
    job runs 3-4 times a day, so capacity (~150-200k/day) sat permanently below inflow: by
    2026-10-03 the newest outcome was 3+ weeks old (every consumer -- optimizer, ML ranker,
    backtester -- trained on stale data) and the backlog could never close. Pages are committed
    one at a time so the write transaction stays short, and the keyset cursor means a row that
    cannot resolve is skipped rather than re-read as the head of every page."""
    if not try_advisory_lock("live_screener_resolver"):
        print("[LiveScreenerResolver] Another run is already in progress — skipping.")
        return

    own_conn = conn is None
    conn = conn or connect()
    try:
        started = time.monotonic()
        after, selected_total, resolved_total, pages = None, 0, 0, 0
        cutoffs = _session_cutoffs(conn)
        while True:
            selected, resolved, after = _resolve_batch(conn, dry_run, after, cutoffs)
            pages += 1
            selected_total += selected
            resolved_total += resolved
            if selected < MAX_PER_RUN or dry_run:
                break          # drained (or a dry run: one page is enough to show the shape)
            if time.monotonic() - started > budget_s:
                print(f"[LiveScreenerResolver] Time budget ({budget_s}s) spent after {pages} pages, "
                      f"{selected_total} examined; "
                      f"the rest is picked up next run.", file=sys.stderr)
                break

        since = (datetime.date.today() - datetime.timedelta(days=REGRADE_LOOKBACK_DAYS)).isoformat()
        candidates, changed = regrade_adjusted_windows(conn, since, dry_run=dry_run)
        print(f"[LiveScreenerResolver] Adjustment regrade since {since}: {changed} of {candidates} "
              f"outcomes changed{' (dry run)' if dry_run else ''}.")

        if selected_total == 0:
            print("[LiveScreenerResolver] No pending appearances to resolve.")
            return
        if dry_run:
            print(f"[LiveScreenerResolver] Dry-run: {resolved_total} would be resolved.")
        else:
            print(f"[LiveScreenerResolver] Resolved {resolved_total} outcomes "
                  f"({selected_total} examined, {pages} pages, {time.monotonic() - started:.0f}s).")
            prune_old_appearances(conn)

    except Exception as e:
        print(f"[LiveScreenerResolver] Error: {e}", file=sys.stderr)
        conn.rollback()
        raise
    finally:
        if own_conn:
            conn.close()
        release_advisory_lock("live_screener_resolver")


# Raw live-screener history is the largest thing this pipeline writes: ~235k appearance rows a
# day, and as of the 2026-07-31 audit live_screener_appearances was 499 MB with
# live_screener_outcomes a further 381 MB -- 880 MB backing a feature family whose best
# individual filter is worth ~0.17% gross per trade. Unbounded, that reaches tens of millions
# of rows within a year.
#
# This is a GROWTH GUARD, not a space reclaim: the data is currently only ~5 weeks old, so at
# the default window nothing is deleted today. The window is deliberately far longer than any
# consumer's lookback -- live_screener_ml_ranker needs >= 10 distinct dates and reads the whole
# outcome history, and neither live_screener_optimizer nor backtest_live_screener bounds its
# own read -- so retention can never silently starve training.
#
# The larger win the audit identified (aggregate to a daily per-(symbol, filter) fact and keep
# raw rows only briefly) is deliberately NOT done here: it changes the shape every consumer
# reads and deserves its own pass with a full consumer inventory.
RETENTION_DAYS = 365


def prune_old_appearances(conn, retention_days: int = RETENTION_DAYS) -> int:
    """Delete appearances (and their outcomes) older than the retention window."""
    cutoff = (datetime.date.today() - datetime.timedelta(days=retention_days)).isoformat()
    try:
        cur = conn.execute(
            "DELETE FROM live_screener_outcomes WHERE appearance_id IN ("
            "  SELECT a.id FROM live_screener_appearances a"
            "  JOIN live_screener_runs r ON r.id = a.run_id WHERE r.timestamp < ?)", (cutoff,))
        n_out = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        cur = conn.execute(
            "DELETE FROM live_screener_appearances WHERE run_id IN ("
            "  SELECT id FROM live_screener_runs WHERE timestamp < ?)", (cutoff,))
        n_app = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        conn.commit()
        if n_app or n_out:
            print(f"[LiveScreenerResolver] Retention: pruned {n_app} appearances / "
                  f"{n_out} outcomes older than {cutoff} ({retention_days}d).")
        return n_app
    except Exception as e:
        # Retention must never fail the resolve run -- the outcomes it just wrote matter more.
        conn.rollback()
        print(f"[LiveScreenerResolver] Retention skipped: {str(e)[:120]}", file=sys.stderr)
        return 0


def _regrade_cli(since, window_days, dry_run, backup_path):
    if not try_advisory_lock("live_screener_resolver"):
        print("[LiveScreenerResolver] Another run is already in progress — skipping.")
        return
    conn = connect()
    try:
        candidates, changed = regrade_adjusted_windows(conn, since, window_days, dry_run, backup_path)
        print(f"[LiveScreenerResolver] Regrade since {since}, {window_days}d before each ex-date: "
              f"{changed} of {candidates} outcomes changed{' (dry run, nothing written)' if dry_run else ''}.")
    finally:
        conn.close()
        release_advisory_lock("live_screener_resolver")


if __name__ == "__main__":
    opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    if "regrade-since" in opts:
        _regrade_cli(opts["regrade-since"], int(opts.get("window-days", WINDOW_BEFORE_EX_DAYS)),
                     "--dry-run" in sys.argv, opts.get("backup"))
    else:
        resolve_outcomes("--dry-run" in sys.argv)
