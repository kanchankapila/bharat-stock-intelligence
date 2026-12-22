#!/usr/bin/env python3
"""
Confluence Outcome Tracker

For each confluence_signal that was generated N days ago:
  1. Look up the stock's closing price at signal_date + N in stock_ohlcv
  2. Compute return_pct at each horizon (1, 3, 7, 14, 30 days)
  3. Upsert into signal_outcomes (reusing existing table structure)
  4. Recompute screener_reliability win rates from signal_outcomes

Run daily after market close:
  python confluence_outcome_tracker.py
"""

import bisect
import sys
from datetime import datetime, timedelta

from db_compat import connect
from outcome_resolver import BASIS_SEAM_MIN, _awaiting_rescale

HORIZONS = [1, 3, 7, 14, 30]

def get_connection():
    return connect()

def get_ohlcv_close_cached(ohlcv_cache, symbol: str, date_str: str):
    """Get closing price on or after date_str (up to 5 trading/calendar days forward) from in-memory cache."""
    sym_cache = ohlcv_cache.get(symbol)
    if not sym_cache:
        return None, None
    for offset in range(5):
        target = (datetime.strptime(date_str, '%Y-%m-%d') + timedelta(days=offset)).strftime('%Y-%m-%d')
        close = sym_cache.get(target)
        if close is not None:
            return close, target
    return None, None

def entry_on_bar_basis(conn, symbol: str, day: str, price: float, bar_close) -> float:
    """The snapshot price on the basis of today's bars.

    stock_ohlcv is rescaled after a split and the stored snapshot is not, so BANSALWIRE (5:1) read -81.8%
    (AF-20261222-07): move the price by the rescaled close over that day's raw close. Snapshots before December 2026
    can also hold a price from weeks earlier (AF-20261222-09): one the stock did not trade at that day, and that is
    not the previous close a pre-open snapshot carries, is replaced by the day's close."""
    if not bar_close or abs(bar_close / price - 1) <= 0.03:
        return price
    raw = conn.execute("SELECT CAST(date AS text), low, high, close FROM nse_universe_history "
                       "WHERE symbol = ? AND date <= ? ORDER BY date DESC LIMIT 2", (symbol, day)).fetchall()
    if not raw or str(raw[0][0])[:10] != day or not raw[0][3]:
        return bar_close if abs(bar_close / price - 1) > BASIS_SEAM_MIN else price
    _, low, high, close = raw[0]
    traded = float(low) * 0.98 <= price <= float(high) * 1.02
    pre_open = len(raw) > 1 and abs(price / float(raw[1][3]) - 1) < 0.005 and abs(price / float(close) - 1) <= BASIS_SEAM_MIN
    return price * bar_close / float(close) if traded or pre_open else bar_close


def track_outcomes(conn, relabel: bool = False):

    # One signal per (symbol, day): the day's FIRST snapshot, when it was first actionable.
    # confluence_signals is re-snapshotted every 30 min; DISTINCT over current_price fed several
    # entries into one outcome key and the upsert mixed one snapshot's entry with another's
    # return (49% of rows, AF-20261001-32).
    signal_rows = conn.execute("""
        SELECT DISTINCT ON (symbol, DATE(computed_at))
               symbol, DATE(computed_at) AS signal_date, current_price, screener_ids_json
        FROM confluence_signals
        WHERE current_price IS NOT NULL AND current_price > 0
        AND DATE(computed_at) <= DATE('now', '-1 day')
        ORDER BY symbol, DATE(computed_at), computed_at
    """).fetchall()

    if not signal_rows:
        print('[OUTCOME-TRACKER] No signals to track')
        return 0

    # Load OHLCV closing prices in memory to avoid N+1 queries, bounded to the window this run
    # can actually resolve (earliest signal date -> today) -- loading the WHOLE table here (no
    # date bound) is what blew the 5-min budget every night for 11 days straight as stock_ohlcv
    # grew from ~611K to 2.6M+ rows between successful runs (job-runtime-audit, 2026-08-14): a
    # fixed budget calibrated once against a growing, unbounded query is guaranteed to eventually
    # time out. is_suspect-guarded to match outcome_resolver.py's (the technical-sourced sibling
    # writer) existing convention -- this cache previously had zero data-quality guarding, so a
    # confluence signal_outcomes row could price its exit off a known-bad bar (2026-08-04:
    # live-verified 52% of extreme screener return_20d rows trace to an is_suspect bar in the
    # exit window -- the same contamination class, just discovered via a different table this
    # time).
    ohlcv_cache = {}
    min_signal_date = min(str(row['signal_date']) for row in signal_rows)
    print(f"[OUTCOME-TRACKER] Loading OHLCV cache into memory (date >= {min_signal_date})...")
    ohlcv_rows = conn.execute(
        "SELECT symbol, date, close FROM stock_ohlcv "
        "WHERE close IS NOT NULL AND close > 0 AND COALESCE(is_suspect, 0) = 0 AND date >= ?",
        (min_signal_date,)
    ).fetchall()
    for row in ohlcv_rows:
        sym = row['symbol']
        dt = str(row['date'])
        close = float(row['close'])
        if sym not in ohlcv_cache:
            ohlcv_cache[sym] = {}
        ohlcv_cache[sym][dt] = close
    print(f"[OUTCOME-TRACKER] Loaded {len(ohlcv_rows)} closing prices for {len(ohlcv_cache)} symbols")
    # Horizons are TRADING SESSIONS (same rule as outcome_resolver, AF-20260930-30): a
    # calendar-day h3 from a Thursday priced Monday, 2 sessions. The market calendar is every
    # date any symbol has a clean bar.
    sessions = sorted({d for bars in ohlcv_cache.values() for d in bars})
    session_set = set(sessions)

    # Load existing outcomes to skip already-resolved ones. Scoped to signal_source='confluence'
    # (2026-08): this used to key on ANY row for (symbol, signal_date, horizon_days) regardless
    # of writer, so it silently skipped horizons outcome_resolver.py had already claimed (and
    # vice versa) instead of writing its own, correctly-attributed row alongside — see the
    # signal_outcomes.signal_source migration for the full mechanism.
    existing_outcomes = set()
    # relabel=True regrades every row (one-off backfill for AF-20261001-32/-33: rows written
    # under calendar horizons / mixed snapshot entries are otherwise skipped forever).
    existing_rows = [] if relabel else conn.execute(
        "SELECT symbol, signal_date, horizon_days FROM signal_outcomes WHERE signal_source = 'confluence'"
    ).fetchall()
    for row in existing_rows:
        sig_date_str = str(row['signal_date'])
        existing_outcomes.add((row['symbol'], sig_date_str, int(row['horizon_days'])))

    insert_sql = """
        INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price,
          check_date, exit_price, return_pct, outcome, signal_source, label_definition)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'confluence', 'terminal_pct2')
        ON CONFLICT(symbol, signal_date, horizon_days, signal_source) DO UPDATE SET
          entry_price = excluded.entry_price,
          exit_price = excluded.exit_price,
          return_pct = excluded.return_pct,
          outcome    = excluded.outcome,
          check_date = excluded.check_date,
          label_definition = excluded.label_definition
    """

    params_list = []
    tracked = 0
    for row in signal_rows:
        symbol = row['symbol']
        # Postgres DATE(computed_at) yields a date object; SQLite yields a 'YYYY-MM-DD' string.
        signal_date = str(row['signal_date'])
        # A weekend/holiday snapshot carries the previous session's price and the same forward
        # sessions as that session's signal: grading it duplicates that sample (AF-20261117-20).
        if signal_date not in session_set:
            continue
        entry_price = float(row['current_price'])
        closes = ohlcv_cache.get(symbol, {})
        if all((symbol, signal_date, h) in existing_outcomes for h in HORIZONS):
            continue
        entry_price = entry_on_bar_basis(conn, symbol, signal_date, entry_price, closes.get(signal_date))

        for horizon in HORIZONS:
            if (symbol, signal_date, horizon) in existing_outcomes:
                continue

            i = bisect.bisect_right(sessions, signal_date) + horizon - 1
            if i >= len(sessions):
                continue  # the h-th session after the signal has not happened yet
            exit_date = sessions[i]

            exit_price, actual_exit_date = get_ohlcv_close_cached(ohlcv_cache, symbol, exit_date)
            if exit_price is None or entry_price <= 0:
                continue
            window = sessions[bisect.bisect_right(sessions, signal_date): bisect.bisect_right(sessions, actual_exit_date)]
            if _awaiting_rescale(entry_price, [(d, closes[d], closes[d], closes[d]) for d in window if d in closes]):
                continue  # a split in the window is not rescaled yet: a later run grades it

            return_pct = (exit_price - entry_price) / entry_price * 100
            outcome = 'WIN' if return_pct > 2.0 else ('LOSS' if return_pct < -2.0 else 'NEUTRAL')

            params_list.append((symbol, signal_date, horizon, entry_price, actual_exit_date, exit_price, return_pct, outcome))
            tracked += 1

            if len(params_list) >= 5000:
                conn.executemany(insert_sql, params_list)
                conn.commit()  # a kill mid-run keeps what's already resolved instead of losing everything
                params_list = []

    if params_list:
        conn.executemany(insert_sql, params_list)

    conn.commit()
    print(f'[OUTCOME-TRACKER] Tracked {tracked} outcomes')
    return tracked

def recompute_screener_reliability(conn):
    """Recompute win rates for every screener based on signal_outcomes.

    NOTE: doesn't cover et_marketstats (2026-08-04) -- that source has no dedicated screeners
    table to UNION in here the way the other 3 do; left as a known, documented gap rather than
    guessed at, since et_marketstats' screener-membership schema wasn't audited as part of this
    pass. et_marketstats screeners still get measured via screener_performance.py's
    appearance-based pipeline (screener_master-driven, all 4 sources), just not via this
    signal_outcomes-based path.
    """
    screeners = conn.execute("""
        SELECT screener_id AS scan_id, screener_name, 'trendlyne' AS source FROM trendlyne_screeners
        UNION ALL
        SELECT scan_id, screener_name, 'moneycontrol' AS source FROM moneycontrol_screeners
        UNION ALL
        SELECT screener_id AS scan_id, screener_name, 'etnow' AS source FROM etnow_screeners
    """).fetchall()

    # sign per (source, scan_id) -- screener_master.source is capitalized ('Trendlyne') while
    # the `source` values above are lowercase; match case-insensitively. Unknown/unmatched
    # defaults to bullish (sign=+1, unchanged prior behavior) -- see screener_performance.py's
    # _sign_for_sentiment for the full rationale (only a CONFIRMED bearish tag flips).
    sentiment_rows = conn.execute("SELECT scan_id, source, inferred_sentiment FROM screener_master").fetchall()
    sentiment_by_key = {(r['scan_id'], r['source'].lower()): r['inferred_sentiment'] for r in sentiment_rows}

    updated = 0
    for screener in screeners:
        scan_id = screener['scan_id']
        source = screener['source']
        sign = -1.0 if sentiment_by_key.get((scan_id, source)) == 'bearish' else 1.0

        # Get all symbols in this screener
        if source == 'trendlyne':
            symbol_rows = conn.execute(
                'SELECT symbol FROM trendlyne_screener_stocks WHERE screener_id = ? AND symbol IS NOT NULL', (scan_id,)
            ).fetchall()
        elif source == 'moneycontrol':
            symbol_rows = conn.execute(
                'SELECT symbol FROM moneycontrol_screener_stocks WHERE scan_id = ? AND symbol IS NOT NULL', (scan_id,)
            ).fetchall()
        else:
            symbol_rows = conn.execute(
                'SELECT symbol FROM etnow_screener_stocks WHERE screener_id = ? AND symbol IS NOT NULL', (scan_id,)
            ).fetchall()

        symbols = [r['symbol'] for r in symbol_rows if r['symbol']]
        if not symbols:
            continue

        placeholders = ','.join(['?'] * len(symbols))

        # 7-day win rate. signal_source='confluence' (2026-08): this table also carries
        # technical-sourced h7/h30 rows if outcome_resolver.py is ever extended to those
        # horizons later — without this filter that would silently blend two different
        # methodologies into "screener reliability", which is specifically about how this
        # script's OWN confluence-signal grading performed.
        #
        # is_suspect-guarded (2026-08-04): signal_outcomes.is_suspect is a post-hoc magnitude
        # flag maintained by data_integrity_repair.py, independent of this script's own OHLCV
        # cache guard above -- catches rows written before that repair last ran.
        #
        # Sign-aware (2026-08-04): outcome/return_pct are stored price-direction-only ('WIN' =
        # price rose >2%), correct for a bullish screener but backwards for a confirmed bearish
        # one (a bearish screener wins when the stock falls). For sign=-1 this flips WIN<->LOSS
        # counting and negates return_pct so avg_return/reliability read as "did the screener's
        # own predicted direction pay off," not "did price go up." See
        # screener_performance.py::_sign_for_sentiment for the same convention applied to the
        # appearance-based pipeline.
        wins_case = "outcome = 'WIN'" if sign > 0 else "outcome = 'LOSS'"
        stats_7 = conn.execute(f"""
            SELECT
              COUNT(*) AS total,
              SUM(CASE WHEN {wins_case} THEN 1 ELSE 0 END) AS wins,
              AVG(CASE WHEN outcome IN ('WIN','LOSS') THEN ? * return_pct END) AS avg_return
            FROM signal_outcomes
            WHERE symbol IN ({placeholders}) AND horizon_days = 7 AND signal_source = 'confluence'
              AND outcome IN ('WIN','LOSS','NEUTRAL') AND (is_suspect IS NULL OR is_suspect = 0)
        """, [sign] + symbols).fetchone()

        # 30-day win rate
        stats_30 = conn.execute(f"""
            SELECT
              COUNT(*) AS total,
              SUM(CASE WHEN {wins_case} THEN 1 ELSE 0 END) AS wins,
              AVG(CASE WHEN outcome IN ('WIN','LOSS') THEN ? * return_pct END) AS avg_return,
              MAX(CASE WHEN ? * return_pct < 0 THEN ABS(? * return_pct) ELSE 0 END) AS max_dd
            FROM signal_outcomes
            WHERE symbol IN ({placeholders}) AND horizon_days = 30 AND signal_source = 'confluence'
              AND outcome IN ('WIN','LOSS','NEUTRAL') AND (is_suspect IS NULL OR is_suspect = 0)
        """, [sign, sign, sign] + symbols).fetchone()

        total = stats_7['total'] or 0
        wins_7 = stats_7['wins'] or 0
        win_rate_7 = wins_7 / total if total > 0 else 0
        avg_ret_7 = stats_7['avg_return'] or 0
        total_30 = stats_30['total'] or 0
        wins_30 = stats_30['wins'] or 0
        win_rate_30 = wins_30 / total_30 if total_30 > 0 else 0
        avg_ret_30 = stats_30['avg_return'] or 0
        max_dd = stats_30['max_dd'] or 0

        # Composite reliability score (0-100)
        reliability = min(100, max(0,
            win_rate_7 * 40 +
            win_rate_30 * 30 +
            min(max(avg_ret_7, 0), 10) / 10 * 20 +
            (1 - min(max_dd, 20) / 20) * 10
        ))

        conn.execute("""
            INSERT INTO screener_reliability (
              scan_id, screener_name, source, total_signals,
              wins_7d, win_rate_7d, avg_return_7d,
              wins_30d, win_rate_30d, avg_return_30d,
              max_drawdown, reliability_score, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(source, scan_id) DO UPDATE SET
              total_signals   = excluded.total_signals,
              wins_7d         = excluded.wins_7d,
              win_rate_7d     = excluded.win_rate_7d,
              avg_return_7d   = excluded.avg_return_7d,
              wins_30d        = excluded.wins_30d,
              win_rate_30d    = excluded.win_rate_30d,
              avg_return_30d  = excluded.avg_return_30d,
              max_drawdown    = excluded.max_drawdown,
              reliability_score = excluded.reliability_score,
              last_updated    = CURRENT_TIMESTAMP
        """, (
            scan_id, screener['screener_name'], source, total,
            wins_7, round(win_rate_7, 4), round(avg_ret_7, 2),
            wins_30, round(win_rate_30, 4), round(avg_ret_30, 2),
            round(max_dd, 2), round(reliability, 2)
        ))
        updated += 1

    conn.commit()
    print(f'[OUTCOME-TRACKER] Recomputed reliability for {updated} screeners')

if __name__ == '__main__':
    conn = get_connection()
    try:
        track_outcomes(conn, relabel='--relabel' in sys.argv)
        recompute_screener_reliability(conn)
    finally:
        conn.close()
