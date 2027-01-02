"""
Shared point-in-time ("as-of") data-access helper.

Every consumer that needs "the most recent snapshot of a slow-moving fact (fundamentals,
analyst estimates, ...) known as of a given date" was hand-rolling the same correlated-subquery
SQL fragment independently in ml_ensemble.py (6x), exit_policy.py, online_learner.py,
cs_ranker.py (3x), confluence_ml_engine.py -- or a bespoke pandas merge_asof in
feature_engineering.py. This is the ONE place that pattern lives now. A test
(tests/test_as_of_no_hand_rolled_joins.py) fails CI if a new hand-rolled "as of date" join is
added anywhere else under src/server, so this doesn't quietly re-drift.
"""
import os
from datetime import datetime
from typing import Sequence
from zoneinfo import ZoneInfo

import pandas as pd

from db_compat import read_df


def as_of_join_sql(hist_table: str, alias: str, base_alias: str, base_symbol_col: str,
                    base_date_col: str, base_date_is_text: bool = True) -> str:
    """A LEFT JOIN fragment pulling the most recent `hist_table` row for
    `base_alias.base_symbol_col` as of `base_alias.base_date_col` (inclusive).

    Semantically identical to every hand-rolled version this replaces (verified against
    exit_policy.py/cs_ranker.py's pre-migration SQL in tests/test_as_of.py):

        LEFT JOIN <hist_table> <alias>
               ON <alias>.symbol = <base_alias>.<base_symbol_col>
              AND <alias>.as_of_date = (
                  SELECT MAX(<alias>2.as_of_date) FROM <hist_table> <alias>2
                  WHERE <alias>2.symbol = <base_alias>.<base_symbol_col>
                    AND <alias>2.as_of_date <= <base_alias>.<base_date_col>
              )

    `hist_table` is a fixed set of internal table names (never user input) -- safe to
    interpolate directly, matching every call site's existing convention.

    `hist_table.as_of_date` (fundamentals_history, analyst_estimates_history) is now native
    DATE (AF-20260831-04, 2026-09-03 migration -- was TEXT when this helper was written, which
    is why the parameter below is named the way it is). Every current caller's base column is
    also DATE (technical_signals.date since 2026-08-25; signal_outcomes/signal_excursions
    .signal_date since this same migration), so in practice no cast is ever needed today --
    `base_date_is_text=True` (the default, kept for every signal_date-based caller so no call
    site needed touching) casts the base ref to `::date` defensively, which is a no-op on an
    already-DATE column; `base_date_is_text=False` (technical_signals callers) skips the cast
    since both sides are already DATE. If a FUTURE hist_table or base column is genuinely TEXT
    again, this needs re-deriving, not blindly trusting either flag's name.
    """
    alias2 = f"{alias}2"
    # Cast ONLY the inner point-in-time predicate's right-hand side. MAX() must stay on the raw
    # DATE column so the outer equality ({alias}.as_of_date = (SELECT MAX(...))) remains
    # DATE = DATE -- casting inside MAX() would flip the outer comparison to a mismatched type.
    base_ref = f"{base_alias}.{base_date_col}"
    rhs = f"{base_ref}::date" if base_date_is_text else base_ref
    return (
        f"LEFT JOIN {hist_table} {alias}\n"
        f"       ON {alias}.symbol = {base_alias}.{base_symbol_col}\n"
        f"      AND {alias}.as_of_date = (\n"
        f"          SELECT MAX({alias2}.as_of_date) FROM {hist_table} {alias2}\n"
        f"          WHERE {alias2}.symbol = {base_alias}.{base_symbol_col} "
        f"AND {alias2}.as_of_date <= {rhs}\n"
        f"      )"
    )


def read_as_of_history(table: str, symbol: str, columns: Sequence[str],
                       date_col: str = "as_of_date") -> pd.DataFrame:
    """Load a symbol's full as-of history from `table` (as_of_date + the given columns),
    normalized to a sorted, NaT-free, datetime64[ns] `as_of_date` column ready for
    pandas.merge_asof. Extracted from feature_engineering.py's _merge_fundamentals, which
    hand-rolled this same "load, normalize dtype, dropna, sort" boilerplate -- including the
    dtype-resolution fix documented there (PG timestamptz vs SQLite text-parsed as_of_date can
    come back as different datetime64 resolutions; merge_asof requires an exact dtype match).

    `date_col` names the table's own as-of column when it is not called `as_of_date`
    (`investsights_fundamentals_history` uses `fetched_date`); it is aliased to `as_of_date` so
    every caller merges on one name.
    """
    cols_sql = ", ".join([f"{date_col} AS as_of_date"] + list(columns))
    hist = read_df(f"SELECT {cols_sql} FROM {table} WHERE symbol = ? ORDER BY {date_col}", (symbol,))
    if hist.empty:
        return hist
    hist["as_of_date"] = pd.to_datetime(hist["as_of_date"]).astype("datetime64[ns]")
    return hist.dropna(subset=["as_of_date"]).sort_values("as_of_date")


def logical_trading_date(cutoff_hour: int = 4, now=None) -> str:
    """The calendar date this 'trading day' should be considered, tolerant of a post-close
    job chain that spans midnight.

    ml-daily-ops starts ~19:30 IST and its step chain has grown long enough to regularly
    finish after midnight (confirmed via job_heartbeat: a run processing the 2026-07-31
    trading day completed at 2026-08-01 01:23 IST). Any post-close enrichment script that
    took a naive date.today()/datetime.now() as its `UPDATE ... WHERE date = ?` target
    silently wrote into a calendar day that has no grid row yet -- 0 rows matched, no error,
    every time the run crosses midnight (found in insider_features.py, bse_event_classifier.py
    -- insider_features.py's fix for a different bug on 2026-08-01 was itself invisible in
    production for exactly this reason: it was verified by calling compute_insider_features()
    directly, never by confirming the scheduled run's UPDATE actually matched a row).

    Before `cutoff_hour` local time, "today" is treated as yesterday (the trading day whose
    EOD processing is still finishing); at/after it, "today" is the real calendar date. This
    is deliberately NOT the same as anchoring to MAX(date) FROM technical_signals -- that
    would reintroduce the exact failure bse_event_classifier.py's `date = ?` guard (added
    2026-07-19) was written to prevent: silently overwriting an even-older stale row if this
    runs before today's grid exists for some other reason (e.g. a manual backfill at 11am).
    A fixed early-morning cutoff fixes the midnight-crossing case without reopening that one.
    """
    import datetime
    if now is None:
        # Pins a re-run of a lost session (e.g. Friday's chain run on Saturday): without it every
        # `date = ?` write targets a day with no row. An explicit `now` is never overridden.
        pinned = os.environ.get("LOGICAL_TRADING_DATE")
        if pinned:
            return datetime.date.fromisoformat(pinned).isoformat()
        now = datetime.datetime.now()
    d = now.date()
    if now.hour < cutoff_hour:
        d -= datetime.timedelta(days=1)
    return d.isoformat()


def logical_session_date(cutoff_hour: int = 4, now=None,
                         open_hour: int = 9, open_minute: int = 15, conn=None) -> str:
    """logical_trading_date(), rolled forward to the next known actionable session.

    A third bug class, distinct from both functions around it. The daily pipeline
    deliberately runs early on closed days (queues.ts's closed-day-early-batch dispatches
    outcome-resolver -> ml-daily-ops -> unified-ranker on holidays and weekends), so on a
    Saturday or Sunday the ranker is producing a snapshot for the NEXT session -- not for the
    closed day it happens to be executing on. Taking date.today() as the `computed_at` label
    put 9,096 unified_recommendations rows on days the market never opened (2026-07-05,
    07-12, 07-25 and 08-09, found by the 2026-08-11 reverse audit). Nothing errors: the rows
    are written and are simply unreachable to any consumer that joins on a real trading date,
    and they make the table look like it has snapshots it does not have.

    Weekends are always skipped. When the caller has a DB connection, known NSE holidays from
    `market_holidays` are skipped too. A missing calendar entry is not guessed; the caller
    retains weekday behavior when no connection is available.

    Deliberately NOT logical_write_floor(): that returns the last COMPLETED session
    (MAX(date) FROM stock_ohlcv), so a Monday 07:30 pre-market run would label its output
    with Friday's date and overwrite Friday's snapshot. This function answers "which session
    is this ranking for", which is the next one, not the last one.

    A session whose OPEN has already passed is also rolled forward (2026-08-12). Same question,
    second way of getting it wrong: a ranking produced after 09:15 IST cannot be a signal for
    that day, because nobody could have acted on it. The scheduled run is 02:00 UTC / 07:30 IST
    and is unaffected -- but addJobWithCatchup fires a MISSED run immediately at server boot,
    at whatever hour that happens, and those runs were labelling a closed session. Measured
    2026-08-12: of 37 computed_at dates in unified_recommendations only ONE was provably
    pre-market; the 08-10 batch ran 18:23 UTC (23:53 IST) and the 08-11 batch 20:02 UTC
    (01:32 IST the next day), both stamped with a session that had already closed.

    This does not merely relabel those runs, it makes them useful: a ranking generated at
    01:32 IST is genuinely pre-market for THAT day's 09:15 open, so rolling it forward turns a
    discarded post-close artefact into a gradeable pre-market signal.

    The cost, accepted deliberately: if the pre-market slot is missed entirely and only a late
    catch-up runs, that session gets no ranking at all rather than a mislabelled one. There is
    no honest pre-market signal to give it, and consumers already cold-start-fall-back to
    stock_scores (see scoring-authority.md).
    """
    import datetime
    if now is None:
        now = datetime.datetime.now()
    d = datetime.date.fromisoformat(logical_trading_date(cutoff_hour, now))
    holidays = set()
    if conn is not None:
        holidays = {
            str(row[0])[:10]
            for row in conn.execute(
                "SELECT date FROM market_holidays WHERE exchange = ?", ("NSE",)
            ).fetchall()
        }
    # 5 = Saturday, 6 = Sunday. The open-passed test terminates on its own: once d moves to a
    # future date its open is by definition still ahead of `now`.
    while (d.weekday() >= 5
           or d.isoformat() in holidays
           or now >= datetime.datetime.combine(d, datetime.time(open_hour, open_minute))):
        d += datetime.timedelta(days=1)
    return d.isoformat()


def is_trading_session(date_str: str, conn=None) -> bool:
    """True iff `date_str` is an NSE session: a weekday not in `market_holidays`.

    For writers that stamp a run's calendar date onto session-keyed rows (audit C-04,
    2026-10-08): the daily chain also runs on closed days, and the F&O/pre-open/breadth writers
    stamped Saturdays, Sundays and holidays with copies of the previous session's numbers.
    Reuses logical_session_date's calendar (asked at 04:00 on that date, so neither the
    midnight cutoff nor the open-passed roll applies). Weekends need no DB. With no `conn` it
    opens one; if `market_holidays` cannot be read it fails OPEN (weekday = session), i.e. the
    pre-fix behaviour, rather than blocking a real session's write.
    """
    import datetime
    d = datetime.date.fromisoformat(str(date_str)[:10])
    if d.weekday() >= 5:
        return False
    at = datetime.datetime.combine(d, datetime.time(4))
    own = None
    try:
        if conn is None:
            from db_compat import connect
            conn = own = connect()
        return logical_session_date(now=at, conn=conn) == d.isoformat()
    except Exception:
        return True
    finally:
        if own is not None:
            try:
                own.close()
            except Exception:
                pass


def logical_write_floor(conn=None, *, fallback: str = None) -> str:
    """The reference date for a "CASE WHEN date >= floor THEN val ELSE NULL END" point-in-time
    write guard -- the ISO date of the most recent session actually present in stock_ohlcv.

    This is a DIFFERENT bug class from logical_trading_date() above: that one fixes an exact-
    match write TARGET (`WHERE date = ?`) around a midnight-crossing job chain. This one fixes
    a write FLOOR used to decide whether an incoming value belongs on today's row or should be
    rejected as stale -- and needs the real last-completed-session date, not a cutoff-hour
    guess, because the caller is asking "does this value's date qualify," not "what date do I
    write into."

    Hand-rolled independently (as `SELECT MAX(date) FROM stock_ohlcv` + str(...)[:10], each with
    its own ad-hoc fallback) in asm_gsm_fetcher.py, mc_pricefeed_fetcher.py, mf_sector_flow_fetcher.py,
    index_membership_fetcher.py, fundamentals_snapshot.py, working_capital_fetcher.py, and others
    across five-plus separate review sessions after the SAME underlying mistake (anchoring to
    date.today() instead of the last real session, which silently NULLs a stock's entire history
    on any day the two don't match -- weekends, holidays, midnight-crossing runs) kept recurring.
    This is the one place that anchor is computed now; a new fetcher has nothing left to
    hand-roll wrong.

    `fallback` is used only if stock_ohlcv is completely empty (fresh DB). Each call site's
    prior ad-hoc behavior is preserved exactly: some pass date.today().isoformat() (or an
    already-computed "today" variable) as their fallback; two (backfill_technical_features.py,
    mc_techscanner_fetcher.py) deliberately pass nothing and check `if not floor:` themselves --
    so the default here is None, NOT today's date, to match that contract precisely rather than
    silently substituting a guess where the original code refused to.
    """
    if conn is not None:
        row = conn.execute("SELECT MAX(date) AS d FROM stock_ohlcv").fetchone()
        d = row["d"] if row is not None else None
    else:
        from db_compat import query_scalar
        d = query_scalar("SELECT MAX(date) AS d FROM stock_ohlcv")

    return str(d)[:10] if d else fallback


def later_session_started(floor: str, conn=None, now=None) -> bool:
    """True once an NSE session after `floor` is about to open or has opened.

    logical_write_floor stays on session T until T+1's bars load (about 16:20), so from T+1's
    pre-open until then a live vendor value describes T+1 while the floor still says T. Storing it on
    T's row hands the models T+1's price as if it had been known at T's close: 25% of
    trendlyne_adv_tech_daily rows since 2026-10-01 (AF-20261223-42). A fetcher that stores live values
    on the floor's row must stop while this is True. The cutoff is 08:45, not the 09:00 pre-open,
    because one fetch slice runs for up to 8 minutes."""
    import datetime
    if not floor:
        return False
    now = now or datetime.datetime.now()
    d, last = datetime.date.fromisoformat(str(floor)[:10]) + datetime.timedelta(days=1), now.date()
    if now.time() < datetime.time(8, 45):
        last -= datetime.timedelta(days=1)
    while d <= last:
        if is_trading_session(d.isoformat(), conn):
            return True
        d += datetime.timedelta(days=1)
    return False


def trading_days_back(n: int, conn=None) -> list:
    """The last `n` REAL trading sessions, newest first, as datetime.date objects.

    Fetchers that walk backwards over recent sessions were each hand-rolling
    "step back a day, keep it if weekday() < 5" (delivery_volume_fetcher.py,
    fno_rollover_fetcher.py). That is holiday-blind, so `--days 30` silently covered fewer
    than 30 real sessions whenever a holiday fell in range -- and India has ~15 a year, so
    a month-long window routinely lost one or two days of data with nothing reporting it.

    The exchange's own record is authoritative, so the session list merges stock_ohlcv with
    nse_universe_history. It must not stop at the first non-empty table: the evening bhavcopy
    job can advance nse_universe_history before stock_ohlcv advances, and doing so caused the
    2026-10-05 F&O job to silently select 2026-10-01 and leave the new session unprocessed.
    Deliberately NOT market_holidays:
    that table is built from observed gaps and currently stops at 2026-04-14, so it cannot
    answer questions about recent dates -- exactly the range these callers ask about.

    Falls back to the old weekday heuristic if neither table can be read, so a fetcher still
    runs (slightly over-broad, hitting a holiday and getting a 404) rather than failing.
    """
    import datetime

    def _weekday_fallback():
        days, d = [], datetime.date.today() - datetime.timedelta(days=1)
        while len(days) < n:
            if d.weekday() < 5:
                days.append(d)
            d -= datetime.timedelta(days=1)
        return days

    if n <= 0:
        return []

    own_conn = False
    if conn is None:
        try:
            from db_compat import connect
            conn = connect()
            own_conn = True
        except Exception:
            return _weekday_fallback()

    try:
        session_dates = set()
        for table in ("stock_ohlcv", "nse_universe_history"):
            try:
                rows = conn.execute(
                    f"SELECT DISTINCT date FROM {table} ORDER BY date DESC LIMIT ?", (n + 5,)
                ).fetchall()
            except Exception:
                # A failed statement poisons the transaction in Postgres; without this
                # rollback every later query dies with InFailedSqlTransaction.
                try:
                    conn.rollback()
                except Exception:
                    pass
                rows = []
            for r in rows:
                v = r[0]
                d = v if isinstance(v, datetime.date) else datetime.date.fromisoformat(str(v)[:10])
                session_dates.add(d)
        if not session_dates:
            return _weekday_fallback()

        out = []
        today = datetime.date.today()
        for d in sorted(session_dates, reverse=True):
            # Exclude today: the session may still be open or its file not yet published,
            # which is the same reason the weekday version started at today-1.
            if d < today:
                out.append(d)
            if len(out) >= n:
                break
        return out or _weekday_fallback()
    finally:
        if own_conn:
            try:
                conn.close()
            except Exception:
                pass



# -- post-exit (delisted / suspended) symbols ---------------------------------------------
# Keep in step with liveStockData.ts's POST_EXIT_GRACE_DAYS and with the
# `ohlcv-exit-carryforward` data-quality check's `u.last_trade + 7`. A test asserts all three.
POST_EXIT_GRACE_DAYS = 7


def post_exit_symbols(conn, grace_days: int = POST_EXIT_GRACE_DAYS) -> set:
    """Symbols the exchange has stopped printing -- do NOT mint new bars for these.

    The Python half of liveStockData.ts's guard of the same name. It had no Python
    counterpart, and the leaking writer is Python: `backfill_ohlcv.gap_fill()` draws its
    universe from `SELECT DISTINCT symbol FROM stock_ohlcv` (every symbol that has EVER had a
    bar, delisted ones included) and asks yfinance to fill the days it believes are missing.
    Yahoo serves a frozen last snapshot for a dead name, so each run mints another bar and the
    next run sees a longer history to extend -- self-perpetuating. 3,199 such bars were purged
    2026-09-14; 42 more across 17 symbols had accrued by 2026-09-17, all dated AFTER that purge.

    Fails OPEN (returns an empty set) exactly like the TS guard: if the exchange record is
    unreachable, behaving as before is better than blocking a legitimate backfill, and the
    `ohlcv-exit-carryforward` check is the backstop that does not depend on this staying wired.
    """
    try:
        rows = conn.execute(
            "SELECT symbol FROM ("
            "  SELECT symbol, MAX(date) AS last_trade FROM nse_universe_history GROUP BY symbol"
            ") u WHERE u.last_trade < CURRENT_DATE - ?",
            (int(grace_days),),
        ).fetchall()
        return {r[0] for r in rows}
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        return set()


# Keep this floor identical to liveStockData.ts and data_integrity_repair.py. It is a
# cross-writer invariant: a provider returning a frozen last quote for the whole universe must
# never become a stock_ohlcv session merely because the Python writer did not know it was a
# holiday.
CLOSED_MARKET_SHARE_FLOOR = 0.95


# Special sessions NSE ran for only part of the universe. A daily bar for one leaves a gap in every
# other name's rolling window (AF-20261129-02), so none may be written back. Empty since 2027-01-02: the
# Diwali session of 2026-11-08 is now held whole, like those of 2021 to 2025 (AF-20270101-13).
PARTIAL_SESSIONS: tuple = ()


def filter_stock_ohlcv_records(records, conn, grace_days: int = POST_EXIT_GRACE_DAYS,
                               now: datetime | None = None) -> tuple[list, dict]:
    """Refuse records that cannot be a real exchange observation before an OHLCV INSERT.

    Tuple contract: ``(symbol, date, open, high, low, close, volume, ...)``. Extra columns
    are preserved. Authority-table failures fail open; the data-quality checks remain the
    backstop rather than turning a metadata outage into a blocked backfill.
    """
    records = list(records or [])
    stats = {"post_exit": 0, "holiday": 0, "closed_session": 0, "partial_session": 0, "unfinished_day": 0}
    if not records:
        return records, stats

    before = len(records)
    records = [r for r in records if str(r[1])[:10] not in PARTIAL_SESSIONS]
    stats["partial_session"] = before - len(records)

    # Before 16:00 IST today's close is only the latest price, and a later run may never correct it (AF-20261228-08).
    now = now or datetime.now(ZoneInfo("Asia/Kolkata"))
    if now.hour < 16:
        before = len(records)
        records = [r for r in records if str(r[1])[:10] < now.date().isoformat()]
        stats["unfinished_day"] = before - len(records)

    dead = {str(s).strip().upper() for s in post_exit_symbols(conn, grace_days)}
    if dead:
        before = len(records)
        records = [r for r in records if str(r[0]).strip().upper() not in dead]
        stats["post_exit"] = before - len(records)

    holidays: set[str] = set()
    try:
        holidays = {str(r[0])[:10] for r in conn.execute(
            "SELECT date FROM market_holidays WHERE exchange = ?", ("NSE",)
        ).fetchall()}
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
    if holidays:
        before = len(records)
        records = [r for r in records if str(r[1])[:10] not in holidays]
        stats["holiday"] = before - len(records)

    # Include the already-stored universe in the decision, not only the current writer's batch.
    # Use an aggregate per candidate date rather than materialising every existing row: the deep
    # history writer calls this once per symbol, so a broad row fetch here would multiply into a
    # multi-million-row scan.
    incoming_by_date: dict[str, dict[str, bool]] = {}
    for r in records:
        day = str(r[1])[:10]
        try:
            o, h, l, c, v = (float(r[i]) for i in range(2, 7))
            incoming_by_date.setdefault(day, {})[str(r[0])] = v == 0 and o == h == l == c
        except (TypeError, ValueError, IndexError):
            incoming_by_date.setdefault(day, {})[str(r[0])] = False

    fabricated_dates: set[str] = set()
    for day, incoming in incoming_by_date.items():
        incoming_flat = sum(incoming.values())
        # A large incoming batch is sufficient evidence on its own; avoid a query in the common
        # full-universe backfill path.
        if len(incoming) > 50 and incoming_flat / len(incoming) >= CLOSED_MARKET_SHARE_FLOOR:
            fabricated_dates.add(day)
            continue
        # A small batch can still be a post-exit carry-forward into an already-fabricated day,
        # so ask the database for that date's aggregate only when at least one incoming row is flat.
        if not incoming_flat:
            continue
        try:
            row = conn.execute(
                "SELECT COUNT(*), COUNT(*) FILTER (WHERE COALESCE(volume,0)=0 "
                "AND open=high AND high=low AND low=close) "
                "FROM stock_ohlcv WHERE date = ?",
                (day,),
            ).fetchone()
            existing_total = int(row[0] or 0)
            existing_flat = int(row[1] or 0)
            combined_total = existing_total + len(incoming)
            combined_flat = existing_flat + incoming_flat
            if combined_total > 50 and combined_flat / combined_total >= CLOSED_MARKET_SHARE_FLOOR:
                fabricated_dates.add(day)
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass

    if fabricated_dates:
        before = len(records)
        records = [r for r in records if str(r[1])[:10] not in fabricated_dates]
        stats["closed_session"] = before - len(records)
    return records, stats
