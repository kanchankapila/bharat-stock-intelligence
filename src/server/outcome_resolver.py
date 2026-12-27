"""
Outcome Resolver
================
Auto-labels technical_signals rows in signal_outcomes using stock_ohlcv.
Detects STOP_LOSS when intraday low crosses below stop_loss before horizon exit.

Run:  python outcome_resolver.py
      python outcome_resolver.py --horizon 5
      python outcome_resolver.py --dry-run
"""

import bisect, datetime, argparse, math, sys

from db_compat import connect, ConnWrapper, query_all, query_one
from as_of import logical_write_floor


# ---------------------------------------------------------------------------
# Bulk prefetch machinery (AF-20260823-80). The resolvers below used to issue
# 2-6 per-row 'SELECT ... FROM stock_ohlcv WHERE symbol=? AND date<=/>' lookups
# inside their row loops — thousands of point queries per run against a
# hypertable. Every lookup here is a trailing window of clean bars for a
# (symbol, as_of) pair, so they collapse into ONE windowed query per ~400
# pairs with identical row selection semantics:
#   - same WHERE (symbol, date <= as_of, COALESCE(is_suspect,0)=0),
#   - same ORDER BY date DESC / LIMIT n (rebuilt via ROW_NUMBER rn),
#   - ? placeholders only (db_compat translates; no :: casts on parameters).
# The math is extracted verbatim into pure functions (_atr_from_bars,
# _vol_threshold_from_closes, _dl_vol_from_closes) so per-row results are
# byte-identical; verified by test_bulk_prefetch_equivalence.py.
# NOTE: _norm_iso/_clean_daily_returns/_BULK_CHUNK live further down (they
# predate this block); the pure helpers below deliberately bind to the
# split-aware _clean_daily_returns defined near get_volatility_threshold.
# ---------------------------------------------------------------------------
WIN_THRESHOLD  =  1.0   # Fallback thresholds
LOSS_THRESHOLD = -1.0

# Round-trip transaction cost (entry + exit), as a % of notional, for Indian delivery
# equity: STT ~0.2% + exchange/SEBI/stamp/GST ~0.05% + slippage ~0.05% ≈ 0.30%. A signal
# is only "right" if it clears costs — win rates measured gross silently mint break-even
# trades as wins, which then mis-train the learned signal weights. Mirrors backtester.py
# (25 bps commission + 10 bps slippage round trip).
ROUND_TRIP_COST_PCT = 0.30

# Data-error guard. A >100% move over a <=15-day horizon is a phantom, not a trade:
# an unadjusted corporate action or a sustained wrong-level series in the source feed
# that the single-bar is_suspect spike-guard can't catch (it only flags a bar that
# deviates from BOTH neighbours). A few dozen of these (max observed +26325%) dragged
# the learned per-source outcome averages from ~0% to +188%, poisoning reward_engine
# and strategy_optimizer weighting. The real distribution's p95 is under 8%, so this
# bound only ever trips on unambiguous data errors.
MAX_PLAUSIBLE_RETURN_PCT = 100.0


def is_plausible_return(return_pct: float | None) -> bool:
    """False for outcome returns that can only be a data error, never a real trade."""
    return return_pct is not None and abs(return_pct) <= MAX_PLAUSIBLE_RETURN_PCT


# ---------------------------------------------------------------------------
# Bulk prefetch layer (2026-08): the resolve_* loops used to issue 2-6
# stock_ohlcv queries PER SIGNAL ROW (next-day open, stop-loss scan, horizon
# exit, volatility window, ATR window) — thousands of round trips per run.
# Every lookup is answered now from one bulk fetch per symbol / per batch.
# The decision MATH is extracted verbatim into pure helpers
# (`_vol_threshold_from_closes`, `_atr_from_bars`) so the single-symbol and
# prefetched paths cannot drift; verdict equality was verified with a
# production `--dry-run` character-diff before/after (see measurement.md).
# ---------------------------------------------------------------------------

# The horizon-exit lookup was historically unbounded (`date >= exit_target`),
# which no finite bulk fetch can reproduce. Windows are padded this many
# calendar days past the exit target; a bar appearing later than that means a
# >60-day trading halt: the row simply stays PENDING and resolves on a later
# run once data lands — instead of grading against a bar months away, which
# the old unbounded query silently did.
_EXIT_WINDOW_PAD_DAYS = 60

_BULK_CHUNK = 400  # (symbol, date) pairs per windowed query (~800 bind params)


def _to_date(d):
    """date/datetime/ISO-string -> datetime.date (string may carry a time part)."""
    if isinstance(d, str):
        return datetime.date.fromisoformat(d[:10])
    if isinstance(d, datetime.datetime):
        return d.date()
    return d


def _norm_iso(d) -> str:
    """date/datetime/ISO-string -> 'YYYY-MM-DD'. Lexicographic order on the
    result equals chronological order, which the bar-slice helpers rely on."""
    return d[:10] if isinstance(d, str) else _to_date(d).isoformat()


def _bulk_bars(conn, keys) -> dict:
    """Daily bars for many (symbol, start_incl, end_incl) windows, ONE query per
    symbol. Returns {(symbol, start_iso): [(date_iso, open, high, low, close)
    ascending within the window]}. Suspect bars excluded exactly as in the
    per-row queries this replaces (COALESCE(is_suspect,0)=0). On prefetch
    failure the affected keys map to [] — i.e. the same 'no data -> PENDING'
    outcome the old per-row path produced on error — instead of aborting."""
    spans = {}
    for sym, start, end in keys:
        s, e = _norm_iso(start), _norm_iso(end)
        if sym in spans:
            ps, pe = spans[sym]
            spans[sym] = (min(ps, s), max(pe, e))
        else:
            spans[sym] = (s, e)

    keys_by_symbol = {}
    for sym, start, end in keys:
        keys_by_symbol.setdefault(sym, []).append((sym, _norm_iso(start), _norm_iso(end)))

    out = {}
    for sym, (ws, we) in spans.items():
        try:
            rows = conn.execute(
                """
                SELECT date, open, high, low, close FROM stock_ohlcv
                WHERE symbol = ? AND date >= ? AND date <= ?
                  AND COALESCE(is_suspect, 0) = 0
                ORDER BY date ASC
                """,
                (sym, ws, we),
            ).fetchall()
        except Exception:
            for _s, k_start, _e in keys_by_symbol.get(sym, []):
                out[(sym, k_start)] = []
            continue
        bars = [(_norm_iso(r[0]), r[1], r[2], r[3], r[4]) for r in rows]
        for _s, k_start, k_end in keys_by_symbol.get(sym, []):
            out[(sym, k_start)] = [b for b in bars if k_start <= b[0] <= k_end]
    return out


def _first_bar_after(bars, after_iso: str):
    """First bar strictly after `after_iso` from an ascending bar list, else None."""
    for b in bars:
        if b[0] > after_iso:
            return b
    return None


def _first_bar_on_or_after(bars, on_iso: str):
    """First bar on/after `on_iso` from an ascending bar list, else None."""
    for b in bars:
        if b[0] >= on_iso:
            return b
    return None


def _first_stop_hit(bars, start_iso: str, end_iso: str, stop: float):
    """First (date_iso, day_open) whose LOW crosses `stop` within [start,end], else None."""
    for b in bars:
        if start_iso <= b[0] <= end_iso and float(b[3]) <= stop:
            return b[0], (float(b[1]) if b[1] is not None else None)
    return None

def _prefetch_pair_windows(conn, pairs, lookback: int) -> dict:
    """Trailing `lookback` clean bars for every distinct (symbol, as_of) pair in
    ONE windowed query per ~400 pairs. Returns {(symbol, as_of_iso): [(high,
    low, close) with rn=1 = most recent]} — rn order preserved so callers can
    rebuild both the ATR view (most-recent 15) and the volatility view (most-
    recent 21 closes). Replaces the per-row
    'SELECT ... date <= ? ORDER BY date DESC LIMIT n' lookups."""
    uniq = sorted({(str(s), _norm_iso(d)) for s, d in pairs})
    out = {}
    for i in range(0, len(uniq), _BULK_CHUNK):
        chunk = uniq[i:i + _BULK_CHUNK]
        # Portable across both db_compat backends: real date objects rather
        # than a `::date` cast (invalid on SQLite), letting each driver infer
        # the type — Postgres from the bind param, SQLite from its ISO adapter.
        values_sql = ", ".join("(?, ?)" for _ in chunk)
        params = []
        for sym, d in chunk:
            params.extend([sym, datetime.date.fromisoformat(d)])
        # One retry on a transient driver/server error: a nightly batch should
        # survive a blip, but must NEVER degrade silently — if both attempts
        # fail the whole run aborts loudly rather than writing labels computed
        # over a secretly-shrunk cache (measurement.md: proxies that lie).
        last_err = None
        for _attempt in (1, 2):
            try:
                rows = conn.execute(
                    f"""
                    SELECT symbol, as_of, high, low, close FROM (
                        SELECT p.symbol AS symbol, p.as_of AS as_of,
                               o.high, o.low, o.close,
                               ROW_NUMBER() OVER (
                                   PARTITION BY p.symbol, p.as_of
                                   ORDER BY o.date DESC) AS rn
                        FROM (VALUES {values_sql}) AS p(symbol, as_of)
                        JOIN stock_ohlcv o
                          ON o.symbol = p.symbol AND o.date <= p.as_of
                         AND COALESCE(o.is_suspect, 0) = 0
                    ) t WHERE rn <= ?
                    """,
                    [*params, lookback],
                ).fetchall()
                last_err = None
                break
            except Exception as exc:
                last_err = exc
        if last_err is not None:
            raise RuntimeError(
                f"_prefetch_pair_windows: windowed fetch failed for "
                f"{len(chunk)} pairs (chunk {i // _BULK_CHUNK + 1})"
            ) from last_err
        for sym, d, h, l, c in rows:
            out.setdefault((str(sym), _norm_iso(d)), []).append((h, l, c))
    return out


def _atr_from_bars(bars_chrono) -> float:
    """Average True Range from (high, low, close) triples oldest->newest.
    Verbatim extraction of get_atr's math (most-recent window+1 bars);
    0.0 when fewer than 2 bars — trailing disabled."""
    if len(bars_chrono) < 2:
        return 0.0
    prev_close = float(bars_chrono[0][2])
    trs = []
    for h, l, c in bars_chrono[1:]:
        h, l, c = float(h), float(l), float(c)
        trs.append(max(h - l, abs(h - prev_close), abs(l - prev_close)))
        prev_close = c
    return sum(trs) / len(trs) if trs else 0.0


def _vol_threshold_from_closes(closes_chrono, horizon_days: int) -> float:
    """Volatility-scaled WIN/LOSS threshold from a trailing close window.

    AF-20260823-79 RESOLVED (2026-08-24): this used to multiply
    sqrt(variance-of-PERCENT returns) by 100 a second time -- _clean_daily_returns
    already returns percent units -- which pinned every non-flat series at the 15%
    clamp, i.e. h5 labels degenerated to 'any real move wins'. That preserved a legacy
    bug through a perf refactor on purpose; it is now fixed as its own measured change:
    daily_vol is the true daily % stdev, threshold = daily_vol * sqrt(horizon), same
    clamp band [0.5%, 15%] and same short-history fallback formula as before."""
    if len(closes_chrono) < 10:
        return max(0.5, min(10.0, 1.0 * math.sqrt(horizon_days)))
    returns = _clean_daily_returns(list(closes_chrono))
    if len(returns) < 5:
        return max(0.5, min(10.0, 1.0 * math.sqrt(horizon_days)))
    mean_ret = sum(returns) / len(returns)
    variance = sum((r - mean_ret) ** 2 for r in returns) / (len(returns) - 1)
    # _clean_daily_returns returns PERCENT returns; no second x100 (AF-20260823-79).
    daily_vol = math.sqrt(variance)
    threshold = daily_vol * math.sqrt(horizon_days)
    return max(0.5, min(15.0, threshold))


def _dl_vol_from_closes(closes_chrono) -> float:
    """Verbatim extraction of the DL grader's RMS vol threshold (caps 0.3-2.0)."""
    if len(closes_chrono) < 5:
        return 0.5
    daily_rets = _clean_daily_returns(list(closes_chrono))
    if not daily_rets:
        return 0.5
    rms = (sum(r ** 2 for r in daily_rets) / len(daily_rets)) ** 0.5
    return max(0.3, min(2.0, rms * 0.5))


def _prefetch_vol_and_atr(conn, pairs) -> tuple:
    """One windowed fetch serves every vol-threshold and ATR lookup for all
    (symbol, as_of) pairs. Returns ({(sym, d): [closes oldest->newest]},
    {(sym, d): atr}); fallback values are NOT baked in — callers apply the same
    fallback the per-row call would have (see _vol_threshold_from_closes)."""
    windows = _prefetch_pair_windows(conn, pairs, lookback=21)
    closes_map = {}
    atr_map = {}
    for key, rows_rn_order in windows.items():
        chrono = list(reversed(rows_rn_order))  # rn=1..21 -> oldest..newest
        # A NULL close makes the bar unusable everywhere (breaks its own
        # TR-vs-prev-close AND the next bar's) — drop it before both views.
        chrono = [b for b in chrono if b[2] is not None]
        closes_map[key] = [float(r[2]) for r in chrono]
        atr_map[key] = _atr_from_bars(chrono[-15:])
    return closes_map, atr_map


def _warn_prefetch_failed(fn: str, n_keys: int, exc: Exception) -> None:
    """A swallowed prefetch failure is what hid AF-20260901's 136 syntax errors. Say so on stderr
    (never stdout -- pythonRunner only inspects stderr) and keep the message to one short line:
    a psycopg2 error repr embeds the whole statement plus ~1,600 bound params."""
    first = (str(exc).splitlines() or [""])[0][:200]
    print(f"[outcome_resolver] {fn}: chunk of {n_keys} keys skipped: {type(exc).__name__}: {first}",
          file=sys.stderr)


def _prefetch_next_price(conn, triples) -> dict:
    """For each (symbol, anchor_date, mode): mode 'AFTER_OPEN' = first clean bar
    STRICTLY AFTER the anchor with its open (entry pricing); mode 'GEQ_CLOSE' =
    first clean bar AT/AFTER the anchor with its close (horizon exits).
    One batched query per ~400 triples; ROW_NUMBER rn=1 replaces per-row
    'ORDER BY date ASC LIMIT 1' lookups."""
    uniq = sorted({(str(s), _norm_iso(d), m) for s, d, m in triples})
    out = {}
    for i in range(0, len(uniq), _BULK_CHUNK):
        chunk = uniq[i:i + _BULK_CHUNK]
        # AF-20260901: `?::date` here became `:pN::date` after convert_placeholders(), and
        # SQLAlchemy's bind parser refuses a bind name followed directly by ':' — the
        # literal `:pN` reached Postgres and every batched prefetch died with
        # `syntax error at or near ":"` (136 times on 09-01), silently swallowed by the
        # except below, so next-open entry pricing never resolved. stock_ohlcv.date is a
        # native DATE column (live information_schema), so the VALUES side must be a real
        # date — but spelled CAST(? AS date), which binds cleanly (:pN followed by ' AS ')
        # instead of the un-bindable :pN::date adjacency.
        values_sql = ", ".join("(?, CAST(? AS date), ?)" for _ in chunk)
        params = []
        for s, d, m in chunk:
            params.extend([s, d, m])
        try:
            rows = conn.execute(
                f"""
                SELECT symbol, anchor, mode, bar_date, val FROM (
                    SELECT p.symbol AS symbol, p.anchor AS anchor, p.mode AS mode,
                           o.date AS bar_date,
                           (CASE WHEN p.mode = 'AFTER_OPEN' THEN o.open ELSE o.close END) AS val,
                           ROW_NUMBER() OVER (
                               PARTITION BY p.symbol, p.anchor, p.mode
                               ORDER BY o.date ASC) AS rn
                    FROM (VALUES {values_sql}) AS p(symbol, anchor, mode)
                    JOIN stock_ohlcv o
                      ON o.symbol = p.symbol
                     AND COALESCE(o.is_suspect, 0) = 0
                     AND ((p.mode = 'AFTER_OPEN' AND o.date > p.anchor)
                       OR (p.mode = 'GEQ_CLOSE' AND o.date >= p.anchor))
                ) t WHERE rn = 1
                """,
                params,
            ).fetchall()
        except Exception as exc:
            _warn_prefetch_failed("_prefetch_next_price", len(chunk), exc)
            continue
        for sym, anchor, mode, bd, val in rows:
            out[(str(sym), _norm_iso(anchor), str(mode))] = (bd, val)
    return out


def _prefetch_sl_hits(conn, quads) -> dict:
    """First clean bar within [start,end] whose low <= stop for each
    (symbol, start, end, stop) — the STOP_LOSS scan, batched.
    Returns {(sym, start, end, stop6dp): (date, low, open)}."""
    uniq = sorted({(str(s), _norm_iso(a), _norm_iso(b), round(float(sl), 6))
                   for s, a, b, sl in quads})
    out = {}
    for i in range(0, len(uniq), _BULK_CHUNK):
        chunk = uniq[i:i + _BULK_CHUNK]
        # AF-20260901: CAST(? AS date) not ?::date — stock_ohlcv.date is a native DATE
        # column and ?::date compiles to :pN::date, which SQLAlchemy's bind parser will
        # not treat as a bind (bind name followed directly by ':'), sending the literal
        # to Postgres as a syntax error. See _prefetch_next_price for the full note.
        values_sql = ", ".join("(?, CAST(? AS date), CAST(? AS date), ?)" for _ in chunk)
        params = []
        for s, a, b, sl in chunk:
            params.extend([s, a, b, sl])
        try:
            rows = conn.execute(
                f"""
                SELECT symbol, startd, endd, slvl, bar_date, low, open FROM (
                    SELECT p.symbol AS symbol, p.startd, p.endd, p.slvl,
                           o.date AS bar_date, o.low, o.open,
                           ROW_NUMBER() OVER (
                               PARTITION BY p.symbol, p.startd, p.endd, p.slvl
                               ORDER BY o.date ASC) AS rn
                    FROM (VALUES {values_sql}) AS p(symbol, startd, endd, slvl)
                    JOIN stock_ohlcv o
                      ON o.symbol = p.symbol AND o.date >= p.startd
                     AND o.date <= p.endd AND COALESCE(o.is_suspect, 0) = 0
                     AND o.low <= p.slvl
                ) t WHERE rn = 1
                """,
                params,
            ).fetchall()
        except Exception as exc:
            _warn_prefetch_failed("_prefetch_sl_hits", len(chunk), exc)
            continue
        for sym, sd, ed, sl, bd, low, opn in rows:
            out[(str(sym), _norm_iso(sd), _norm_iso(ed), round(float(sl), 6))] = (bd, low, opn)
    return out


# Run-wide caches populated by prepare_outcome_caches(); get_atr and
# get_volatility_threshold read these first and fall back to their original
# per-row queries on a miss (so ad-hoc callers outside the resolve flow
# behave exactly as before).
_ATR_CACHE: dict = {}
_CLOSES_CACHE: dict = {}
_VOLTHRESH_CACHE: dict = {}


def prepare_outcome_caches(conn, rows) -> None:
    """Prefetch every (symbol, as_of) trailing-window the resolve loops need,
    ONCE per call, turning per-row get_atr/get_volatility_threshold queries
    into dict lookups. `rows` is any iterable of mappings carrying 'symbol'
    plus an as-of date under 'signal_date' or 'prediction_date'. Idempotent.

    Resets the caches first: ml-api and alphaquant-api import this module and live for weeks,
    so without the reset every daily pass's windows stayed resident for the process lifetime."""
    _ATR_CACHE.clear()
    _CLOSES_CACHE.clear()
    _VOLTHRESH_CACHE.clear()
    pairs = set()
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        sym = r.get('symbol')
        d = None
        for k in ('signal_date', 'prediction_date'):
            v = r.get(k)
            if v:
                d = str(v)[:10]
                break
        if sym and d:
            try:
                datetime.date.fromisoformat(d)
                pairs.add((str(sym), d))
            except ValueError:
                continue
    if not pairs:
        return
    closes_map, atr_map = _prefetch_vol_and_atr(conn, pairs)
    _ATR_CACHE.update(atr_map)
    for key, closes in closes_map.items():
        # NULL closes skipped here rather than crashing at prefetch time; the
        # per-row fallback path would have crashed on float(None) instead.
        vals = [c for c in closes if c is not None]
        if vals:
            _CLOSES_CACHE[key] = vals


def net_return_pct(gross_return_pct: float, cost_pct: float = ROUND_TRIP_COST_PCT) -> float:
    """Gross % return minus round-trip transaction costs — what the strategy actually keeps."""
    return gross_return_pct - cost_pct


# ── Exit policy (#2) ────────────────────────────────────────────────────────────
# The old resolver exited every trade at the horizon CLOSE: a name that ran to +8% on
# day 2 and faded to +1% booked +1%. A disciplined desk books a partial at the target and
# trails the rest with a chandelier stop so winners run but gains are locked. simulate_exit
# replays the daily bars and applies that policy (long-only — matches the resolver's math).
SCALE_OUT_FRAC = 0.5        # book half the position at the target, trail the rest
CHANDELIER_ATR_MULT = 3.0   # trailing stop = highest-high-since-entry − 3×ATR


def simulate_exit(bars, entry, initial_stop, target, atr,
                  scale_frac: float = SCALE_OUT_FRAC,
                  chandelier_mult: float = CHANDELIER_ATR_MULT,
                  direction: str = 'long'):
    """Bar-by-bar trade exit simulation over the holding window, long or short.

    DIRECTION (2026-10-08, AF-20261008-10). This was long-only -- its docstring said so -- and
    `_resolve_unified_batch` called it for every `unified_signals` row regardless of direction. A
    short signal has its target BELOW and its stop ABOVE entry, so the long logic read both levels
    inverted and booked the wrong sign: measured live, Bearish STOP_LOSS held 115,731 rows at an
    average **+4.427%** (a stopped-out short recorded as a gain) against Bullish STOP_LOSS's
    correct -5.866%.

    `direction='long'` is the default so the two genuinely long-only callers (the
    `signal_outcomes` technical path and the `recommendation_log` path) are unchanged; the long
    branch below is byte-for-byte the original policy and
    `test_simulate_exit_direction.TestLongBehaviourIsUnchanged` pins that.

    For a short every comparison mirrors: profit is `(entry - exit)/entry`, the hard stop triggers
    on a bar's HIGH, the chandelier ratchets DOWN from the lowest low, the target is booked on a
    bar's LOW, and the favorable/adverse excursions swap which extreme they read.

    `bars`: list of (date, high, low, close[, open]) ascending, position already open at `entry`.
    Returns (exit_date, exit_price, exit_reason, gross_return_pct, mfe_pct, mae_pct) where the
    return blends a `scale_frac` partial booked at `target` with the remainder's exit, and
    mfe_pct/mae_pct are the max favorable/adverse excursion seen over the whole holding window
    (independent of how/where the trade actually exited -- added 2026-08-07, dead-column sweep,
    for unified_signal_outcomes.intraday_max_return_pct/intraday_min_return_pct, which had zero
    writers despite `highest` already being tracked here for the trailing-stop logic; `lowest`
    is new). Net-of-cost is the caller's job. Policy:
      - Hard `initial_stop` always applies. Once price advances, a chandelier trailing stop
        (highest_high − mult×ATR) ratchets the stop up — never below the initial stop, and
        computed from bars *before* the current one (no intra-bar look-ahead).
      - First bar whose high ≥ `target` books `scale_frac` at the target; the rest trails.
      - A bar that opens beyond the stop fills at its open, not at the stop, which was no longer on offer. An entry
        already past its stop therefore closes at once for the cost, not at a gain (AF-20261226-31).
      - Stop is tested before target within a bar (conservative: assume the adverse move
        first). `atr` ≤ 0 or `initial_stop` None disables the respective leg gracefully.
      - If nothing exits the remainder by the last bar, it exits at the last close (time).
    """
    if not bars:
        return None, None, 'PENDING', None, None, None

    is_long = direction != 'short'
    # One sign factor carries every return in this function, so a short's profit cannot disagree
    # with its label: +1 means "price up is profit", -1 means "price down is profit".
    sgn = 1.0 if is_long else -1.0

    def leg_of(px):
        return sgn * (px - entry) / entry * 100

    # `anchor` is the chandelier's reference extreme and is updated only AFTER this bar's check,
    # so a bar's own extreme can never set its own stop (a real anti-look-ahead property of the
    # exit LOGIC, not a cosmetic one). mfe_px/mae_px are pure descriptive statistics that feed no
    # decision, so they include the exiting bar and are updated BEFORE the check -- the original
    # code's `mfe_high`/`lowest` behaviour, preserved exactly.
    anchor = mfe_px = mae_px = entry
    partial_taken = False
    partial_return = 0.0
    has_target = target is not None and ((target > entry) if is_long else (target < entry))

    for d, high, low, close, *rest in bars:
        # The bar extreme that can breach a stop, and the one that can reach a target: a long is
        # stopped on the LOW and targets the HIGH; a short is the mirror.
        stop_px, target_px = (low, high) if is_long else (high, low)

        eff_stop = initial_stop
        if atr and atr > 0:
            trail = anchor - chandelier_mult * atr if is_long else anchor + chandelier_mult * atr
            # Tighten only: a trailing stop never gives back ground it has taken.
            eff_stop = (max(initial_stop, trail) if is_long else min(initial_stop, trail)) \
                if initial_stop is not None else trail

        mae_px = min(mae_px, low) if is_long else max(mae_px, high)
        mfe_px = max(mfe_px, high) if is_long else min(mfe_px, low)

        breached = eff_stop is not None and (stop_px <= eff_stop if is_long else stop_px >= eff_stop)
        if breached:
            reason = 'STOP_LOSS' if (initial_stop is not None and eff_stop == initial_stop) else 'TRAILING_STOP'
            fill = eff_stop
            if rest and rest[0]:
                fill = min(fill, rest[0]) if is_long else max(fill, rest[0])
            leg = leg_of(fill)
            gross = scale_frac * partial_return + (1 - scale_frac) * leg if partial_taken else leg
            return d, fill, reason, gross, leg_of(mfe_px), leg_of(mae_px)

        reached = has_target and not partial_taken and \
            (target_px >= target if is_long else target_px <= target)
        if reached:
            partial_taken = True
            partial_return = leg_of(target)

        anchor = max(anchor, high) if is_long else min(anchor, low)

    last_d, _, _, last_close, *_ = bars[-1]
    leg = leg_of(last_close)
    mfe_pct = leg_of(mfe_px)
    mae_pct = leg_of(mae_px)
    if partial_taken:
        gross = scale_frac * partial_return + (1 - scale_frac) * leg
        return last_d, last_close, 'TIME_EXIT_PARTIAL', gross, mfe_pct, mae_pct
    return last_d, last_close, 'TIME_EXIT', leg, mfe_pct, mae_pct


def _prefetch_resolved_keys(conn, triples) -> set:
    """Which (symbol, signal_date, horizon) triples ALREADY have a resolved
    (non-PENDING) technical outcome? Batch form of the per-row
    'SELECT 1 FROM signal_outcomes ... LIMIT 1' guard."""
    uniq = sorted({(str(s), _norm_iso(d), int(h)) for s, d, h in triples})
    if not uniq:
        return set()
    out = set()
    for i in range(0, len(uniq), _BULK_CHUNK):
        chunk = uniq[i:i + _BULK_CHUNK]
        # AF-20260928: CAST(? AS date) — signal_outcomes.signal_date is a NATIVE DATE in the
        # live schema (information_schema + db/schema.postgres.sql "signal_date" DATE NOT NULL;
        # converted by the 2026-09-03 date-cols-to-date migration batch). The AF-20260901 note
        # below predates that conversion: with plain binds the VALUES column inferred TEXT, so
        # `so.signal_date = p.signal_date` became date = text, Postgres rejected it, and EVERY
        # chunk was skipped (stderr "chunk of 400 keys skipped", 2026-09-28 09:30 IST run) —
        # the prefetch silently degraded to the per-row guard. Same bind-adjacency +
        # native-DATE pattern as _prefetch_bar_windows below. Pinned by
        # test_prefetch_resolved_keys_matches_native_date_column.
        values_sql = ", ".join("(?, CAST(? AS date), ?)" for _ in chunk)
        params = []
        for s, d, h in chunk:
            params.extend([s, d, h])
        try:
            rows = conn.execute(
                f"""
                SELECT p.symbol, p.signal_date, p.horizon
                FROM (VALUES {values_sql}) AS p(symbol, signal_date, horizon)
                JOIN signal_outcomes so
                  ON so.symbol = p.symbol AND so.signal_date = p.signal_date
                 AND so.horizon_days = p.horizon
                 AND so.signal_source = 'technical'
                 AND so.outcome <> 'PENDING'
                """,
                params,
            ).fetchall()
        except Exception as exc:
            _warn_prefetch_failed("_prefetch_resolved_keys", len(chunk), exc)
            continue
        for s, d, h in rows:
            out.add((str(s), _norm_iso(d), int(h)))
    return out


def _prefetch_bar_windows(conn, triples) -> dict:
    """Clean daily bars within [start, end] for each (symbol, start, end) —
    batch form of the per-row 'SELECT date,high,low,close,open ... ORDER BY date ASC'
    holding-window scan. Returns {(s, start, end): [(date, high, low, close, open) asc]}."""
    uniq = sorted({(str(s), _norm_iso(a), _norm_iso(b)) for s, a, b in triples})
    out = {}
    for i in range(0, len(uniq), _BULK_CHUNK):
        chunk = uniq[i:i + _BULK_CHUNK]
        # AF-20260901: CAST(? AS date) for the same bind-adjacency + native-DATE reasons
        # as _prefetch_next_price above (stock_ohlcv.date is a native DATE column).
        values_sql = ", ".join("(?, CAST(? AS date), CAST(? AS date))" for _ in chunk)
        params = []
        for s, a, b in chunk:
            params.extend([s, a, b])
        try:
            rows = conn.execute(
                f"""
                SELECT symbol, startd, endd, date, high, low, close, open FROM (
                    SELECT p.symbol AS symbol, p.startd, p.endd,
                           o.date, o.high, o.low, o.close, o.open,
                           ROW_NUMBER() OVER (
                               PARTITION BY p.symbol, p.startd, p.endd
                               ORDER BY o.date ASC) AS rn
                    FROM (VALUES {values_sql}) AS p(symbol, startd, endd)
                    JOIN stock_ohlcv o
                      ON o.symbol = p.symbol AND o.date >= p.startd
                     AND o.date <= p.endd AND COALESCE(o.is_suspect, 0) = 0
                ) t ORDER BY symbol, startd, endd, rn
                """,
                params,
            ).fetchall()
        except Exception as exc:
            _warn_prefetch_failed("_prefetch_bar_windows", len(chunk), exc)
            continue
        for s, a, b, d, h, l, c, o in rows:
            out.setdefault((str(s), _norm_iso(a), _norm_iso(b)), []).append((d, h, l, c, o))
    return out


def get_atr(conn: ConnWrapper, symbol: str, signal_date: str, window: int = 14) -> float:
    """Cache-first wrapper around _get_atr_query (AF-20260823-80): when the run
    warmed _ATR_CACHE via prepare_outcome_caches(), this is a dict hit; otherwise
    the original per-row query runs unchanged."""
    key = (str(symbol), _norm_iso(signal_date))
    cached = _ATR_CACHE.get(key)
    if cached is not None:
        return cached
    val = _get_atr_query(conn, symbol, signal_date, window)
    _ATR_CACHE[key] = val
    return val


def _get_atr_query(conn: ConnWrapper, symbol: str, signal_date: str, window: int = 14) -> float:
    """Average True Range (absolute price units) from the `window`+1 bars up to signal_date.
    Drives the chandelier trailing stop; 0.0 (trailing disabled) when history is too short."""
    rows = conn.execute("""
        SELECT high, low, close FROM stock_ohlcv
        WHERE symbol = ? AND date <= ? AND COALESCE(is_suspect, 0) = 0
        ORDER BY date DESC LIMIT ?
    """, (symbol, signal_date, window + 1)).fetchall()
    if len(rows) < 2:
        return 0.0
    rows = rows[::-1]
    prev_close = float(rows[0][2])
    trs = []
    for h, l, c in rows[1:]:
        h, l, c = float(h), float(l), float(c)
        trs.append(max(h - l, abs(h - prev_close), abs(l - prev_close)))
        prev_close = c
    return sum(trs) / len(trs) if trs else 0.0


_SPLIT_RETURN_PCT = 25.0  # daily returns beyond ±25% are almost certainly stock splits/bonuses


def _clean_daily_returns(prices: list[float]) -> list[float]:
    """Compute daily % returns from a chronological price list, excluding split/bonus days.
    A split day shows as a ±25%+ move on unadjusted prices; including it inflates the
    volatility estimate, biasing the UP/DOWN outcome threshold upward."""
    rets = []
    for i in range(1, len(prices)):
        if prices[i - 1] <= 0:
            continue
        r = (prices[i] - prices[i - 1]) / prices[i - 1] * 100
        if abs(r) < _SPLIT_RETURN_PCT:
            rets.append(r)
    return rets


def get_volatility_threshold(conn: ConnWrapper, symbol: str, signal_date: str, horizon_days: int) -> float:
    """
    Calculates a dynamic threshold based on the stock's rolling daily standard deviation.
    Uses 20 trading days prior to signal_date. Scales threshold by sqrt(horizon_days).
    Split/bonus days (|return| > 25%) are excluded to avoid biasing the estimate.

    Batched (AF-69): prefers the run-wide prefetch (_CLOSES_CACHE), falling back
    to the original direct query on a miss; result memoized per
    (symbol, date, horizon). Threshold math is the AF-20260823-79-corrected scaling (daily % stdev x
    sqrt(horizon), clamped [0.5, 15]); the historical percent-return *100
    double-scaling was removed on 2026-08-24 as its own measured label change.
    """
    key = (str(symbol), _norm_iso(signal_date), int(horizon_days))
    hit = _VOLTHRESH_CACHE.get(key)
    if hit is not None:
        return hit
    closes = _CLOSES_CACHE.get((str(symbol), _norm_iso(signal_date)))
    if closes is None:
        rows = conn.execute("""
            SELECT close FROM stock_ohlcv
            WHERE symbol = ? AND date <= ? AND COALESCE(is_suspect, 0) = 0
            ORDER BY date DESC LIMIT 21
        """, (symbol, signal_date)).fetchall()
        closes = [float(r[0]) for r in rows][::-1]
    threshold = _vol_threshold_from_closes(list(closes), horizon_days)
    _VOLTHRESH_CACHE[key] = threshold
    return threshold


# Horizons are TRADING SESSIONS, not calendar days (AF-20260930-30): "5d" used to mean the first
# bar on/after signal_date + 5 calendar days, i.e. 3 sessions for a Wed-Fri signal and 5 for a
# Monday one, so the h5 win rate was 8.1% (Mon) vs 22.5% (Wed) for the same signal family. The
# session list is the exchange's own record (stock_ohlcv), like as_of.trading_days_back().

# Backfill (AF-20260930-30): a label graded before `relabel_before` counts as ungraded, so repeated
# runs regrade history newest-first under the session definition and resume where they stopped.
_RELABEL_SO = "AND so2.computed_at >= ?"
_RELABEL_USO = "AND uso.computed_at >= ?"


def _gradeable_cutoff(conn: ConnWrapper, horizon_days: int) -> str:
    """Latest signal_date with at least `horizon_days` sessions after it in stock_ohlcv.
    Anchored to the data, not today: a today-anchored cutoff filled the LIMIT 2000 batch with
    rows whose exit bar did not exist yet and starved every gradeable row (AF-20260930-27)."""
    recent = [str(r[0])[:10] for r in conn.execute(
        "SELECT DISTINCT date FROM stock_ohlcv ORDER BY date DESC LIMIT ?", (horizon_days,)).fetchall()]
    if len(recent) < horizon_days:
        return '0001-01-01'
    return (datetime.date.fromisoformat(recent[-1]) - datetime.timedelta(days=1)).isoformat()


def _session_calendar(conn: ConnWrapper, rows, date_key: str) -> list:
    """Sorted market sessions after the earliest signal in the batch."""
    since = min((str(r[date_key])[:10] for r in rows), default=datetime.date.today().isoformat())
    return [str(r[0])[:10] for r in conn.execute(
        "SELECT DISTINCT date FROM stock_ohlcv WHERE date > ? ORDER BY date", (since,)).fetchall()]


def _nth_session_after(sessions: list, day: str, n: int) -> str:
    """The n-th session strictly after `day`. Beyond the last known session it returns a date
    past it, so no exit bar is found and the row stays PENDING."""
    i = bisect.bisect_right(sessions, str(day)[:10]) + n - 1
    if i < len(sessions):
        return sessions[i]
    last = sessions[-1] if sessions else str(day)[:10]
    return (datetime.date.fromisoformat(max(last, str(day)[:10]))
            + datetime.timedelta(days=i - len(sessions) + 1)).isoformat()


# Batches per pass. ~3,380 unified and ~2,170 technical signals arrive per day, so one
# LIMIT-2000 batch fell behind every day and starved the oldest rows (AF-20261001-31).
# ponytail: 20 x 2000 = 40k rows/pass bounds a backlog run; raise if a reset needs more.
MAX_BATCHES = 20


def _drain(batch_fn, conn, limit: int = 2000, max_batches: int = MAX_BATCHES, **kw) -> dict[str, int]:
    """Page a resolver through its whole backlog, newest first, by keyset -- a row that stays
    PENDING is never re-read in the same run, so it cannot hold a slot older rows need."""
    total = {'processed': 0, 'resolved': 0}
    after = None
    for _ in range(max_batches):
        r = batch_fn(conn, limit=limit, after=after, **kw)
        total['processed'] += r['processed']
        total['resolved'] += r['resolved']
        if r['processed'] < limit:
            break
        after = r['last_key']
    return total


def resolve_outcomes(conn: ConnWrapper, horizon_days: int = 1, dry_run: bool = False,
                     relabel_before: str | None = None, limit: int = 2000) -> dict[str, int]:
    return _drain(_resolve_outcomes_batch, conn, limit, horizon_days=horizon_days,
                  dry_run=dry_run, relabel_before=relabel_before)


def resolve_unified_outcomes(conn: ConnWrapper, horizon_days: int = 1, dry_run: bool = False,
                             relabel_before: str | None = None, limit: int = 2000) -> dict[str, int]:
    return _drain(_resolve_unified_batch, conn, limit, horizon_days=horizon_days,
                  dry_run=dry_run, relabel_before=relabel_before)


def _targeted_pending_ts(conn, keys) -> list:
    """The technical_signals rows named by `keys` [(symbol, 'YYYY-MM-DD')], in the pending query's column order."""
    return conn.execute("""
        SELECT ts.symbol, ts.date AS signal_date, ts.cmp AS entry_price, ts.signal_score, ts.signals_json,
               CAST(ts.stop_loss AS REAL) AS stop_loss, ts.time_horizon
        FROM technical_signals ts
        JOIN (SELECT unnest(CAST(? AS text[])) AS s, unnest(CAST(? AS text[])) AS d) k
          ON k.s = ts.symbol AND CAST(ts.date AS text) = k.d
        ORDER BY ts.date DESC, ts.symbol DESC
    """, ([k[0] for k in keys], [k[1] for k in keys])).fetchall()


def _targeted_pending_us(conn, ids) -> list:
    """The unified_signals rows with these ids, in the pending query's column order."""
    return conn.execute("""
        SELECT us.id, us.symbol, us.signal_date, us.entry_price, us.stop_loss, us.signal_source,
               us.confidence_score, us.target_price
        FROM unified_signals us
        JOIN (SELECT unnest(CAST(? AS bigint[])) AS i) k ON k.i = us.id
        ORDER BY us.signal_date DESC, us.id DESC
    """, (list(ids),)).fetchall()


def _resolve_outcomes_batch(
    conn: ConnWrapper,
    horizon_days: int = 1,
    dry_run: bool = False,
    relabel_before: str | None = None,
    limit: int = 2000,
    after: tuple | None = None,
    keys: list | None = None,
    sink: list | None = None,
) -> dict:
    """
    PHASE 1 FIX: Resolve signal outcomes with proper time-of-day validation
    - Signals entered at next trading day's open
    - SL checked on intraday (low) before target (high)
    - Horizon exit checked at close on exit_date

    `keys` = [(symbol, 'YYYY-MM-DD')] grades exactly those technical_signals rows whatever their current
    outcome (a targeted re-grade after a price repair); `sink` collects each row's upsert parameters
    instead of writing, so a caller can compare before applying (AF-20261112-12).
    """
    cutoff = _gradeable_cutoff(conn, horizon_days)

    # Signals old enough that horizon has passed, not yet resolved at THIS horizon.
    # Scoped to horizon_days so each horizon is selected independently — without this
    # the h1 pass would exclude signals from h5/h15 passes (starvation bug).
    # signal_source='technical' scoped explicitly (2026-08): the dedup guard used to match on
    # ANY row for (symbol, signal_date, horizon_days) regardless of who wrote it, so this
    # resolver would silently skip a horizon confluence_outcome_tracker.py had already claimed
    # (and vice versa) — see the signal_outcomes.signal_source migration for the full mechanism.
    pending = _targeted_pending_ts(conn, keys) if keys is not None else conn.execute("""
        SELECT ts.symbol, ts.date AS signal_date, ts.cmp AS entry_price,
               ts.signal_score, ts.signals_json,
               CAST(ts.stop_loss AS REAL) AS stop_loss,
               ts.time_horizon
         FROM technical_signals ts
         WHERE ts.date <= ?
           -- canonical daily bars only: no bar after the signal = untradeable/retired code (AF-20260930-16)
           AND EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = ts.symbol
                       AND o.date > CAST(ts.date AS date) AND COALESCE(o.is_suspect, 0) = 0)
           AND NOT EXISTS (
               SELECT 1 FROM signal_outcomes so2
               WHERE so2.symbol = ts.symbol
                 AND so2.signal_date = ts.date
                 AND so2.horizon_days = ?
                 AND so2.signal_source = 'technical'
                 AND so2.outcome IN ('WIN','LOSS','NEUTRAL','STOP_LOSS')
                 {relabel}
           )
           {after}
         ORDER BY ts.date DESC, ts.symbol DESC
         LIMIT ?
    """.format(relabel=_RELABEL_SO if relabel_before else '',
               after='AND (ts.date, ts.symbol) < (?, ?)' if after else ''),
        (cutoff, horizon_days) + ((relabel_before,) if relabel_before else ())
        + (tuple(after) if after else ()) + (limit,)).fetchall()

    cols = ['symbol', 'signal_date', 'entry_price', 'signal_score', 'signals_json', 'stop_loss', 'time_horizon']
    rows = [dict(zip(cols, r)) for r in pending]

    if not rows:
        print(f"[OutcomeResolver] No pending signals to resolve (horizon={horizon_days}d).")
        return {'processed': 0, 'resolved': 0}

    print(f"[OutcomeResolver] {len(rows)} signals pending resolution (phase1-fix).")

    # AF-20260823-80: bulk-populate run-wide ATR/vol caches for every pending row
    # before the loop — get_atr/get_volatility_threshold become dict lookups.
    prepare_outcome_caches(conn, rows)
    resolved = 0

    upsert = """
        INSERT INTO signal_outcomes
            (symbol, signal_date, horizon_days, entry_price,
             check_date, exit_price, return_pct, outcome,
             signal_score, signals_json, max_return_pct, computed_at,
             signal_source, label_definition)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP,'technical','path_barrier')
        ON CONFLICT(symbol, signal_date, horizon_days, signal_source) DO UPDATE SET
            check_date=excluded.check_date, exit_price=excluded.exit_price,
            return_pct=excluded.return_pct, outcome=excluded.outcome,
            signal_score=excluded.signal_score, signals_json=excluded.signals_json,
            max_return_pct=excluded.max_return_pct,
            computed_at=excluded.computed_at, label_definition=excluded.label_definition
    """

    def _write(params):
        if sink is not None:
            sink.append(params)
        else:
            conn.execute(upsert, params)

    # ── AF-69 batched lookups ────────────────────────────────────────────────
    # The four per-row queries below (resolved-guard, next-day open, SL scan,
    # horizon-exit close) are answered from run-wide prefetched maps. Every
    # lookup keeps an inline fallback to the original SQL on a map miss, so a
    # failed chunk query degrades to the old behaviour rather than wrong labels.
    # Stage-2 batches (SL scan / nothing here yet) anchor on RESOLVED next
    # trading days, preserving the original data dependency between queries.
    _cal = _session_calendar(conn, rows, 'signal_date')
    for _r in rows:
        # The pass horizon, never the signal's own time_horizon: selection is per horizon_days,
        # so writing under another horizon left the row unresolved at every pass (AF-20260930-28).
        _r['_h'] = horizon_days
        _r['_exit'] = _nth_session_after(_cal, _r['signal_date'], horizon_days)
    _resolved_keys = set() if (relabel_before or keys is not None) else _prefetch_resolved_keys(
        conn, [(r['symbol'], str(r['signal_date'])[:10], r['_h']) for r in rows])
    _np_map = _prefetch_next_price(
        conn,
        [(r['symbol'], str(r['signal_date'])[:10], 'AFTER_OPEN') for r in rows] +
        [(r['symbol'], r['_exit'], 'GEQ_CLOSE') for r in rows],
    )
    # The published stop is not back-adjusted but the bars are: move it onto the bars' basis (AF-20261222-07),
    # as the two resolvers below do.
    _sig_close = {(r[0], r[1]): float(r[2]) for r in conn.execute("""
        SELECT o.symbol, CAST(o.date AS text), o.close FROM stock_ohlcv o
        JOIN (SELECT unnest(CAST(? AS text[])) AS s, unnest(CAST(? AS date[])) AS d) k ON k.s = o.symbol AND k.d = o.date
        WHERE COALESCE(o.is_suspect, 0) = 0 AND o.close > 0
    """, ([r['symbol'] for r in rows], [str(r['signal_date'])[:10] for r in rows])).fetchall()}
    for r in rows:
        r['_level'] = _sig_close.get((r['symbol'], str(r['signal_date'])[:10])) or float(r['entry_price'] or 0)
        cmp = float(r['entry_price'] or 0)
        if cmp and r['stop_loss']:
            r['stop_loss'] = float(r['stop_loss']) * _level_basis(conn, r['symbol'], str(r['signal_date'])[:10], cmp, r['_level'])
    _sl_quads = []
    _bar_triples = []
    for r in rows:
        _sl = r.get('stop_loss')
        if _sl is None or float(_sl) <= 0:
            continue
        _sd = str(r['signal_date'])[:10]
        _hit = _np_map.get((str(r['symbol']), _sd, 'AFTER_OPEN'))
        _ntd = _norm_iso(_hit[0]) if _hit else (
            datetime.date.fromisoformat(_sd) + datetime.timedelta(days=1)).isoformat()
        _etd = r['_exit']
        _bar_triples.append((r['symbol'], _ntd, _etd))
        _sl_quads.append((r['symbol'], _ntd, _etd, float(_sl)))
    _sl_map = _prefetch_sl_hits(conn, _sl_quads)
    # `max_return_pct` existed in the outcome/report contract but had no writer. Reuse the
    # same clean holding-window prefetch as the unified resolver, rather than adding one query
    # per signal. It is an outcome-side MFE label (gross peak excursion), never a model input.
    # Include rows without a stop too: they still need their excursion measured.
    for r in rows:
        _sd = str(r['signal_date'])[:10]
        _hit = _np_map.get((str(r['symbol']), _sd, 'AFTER_OPEN'))
        _ntd = _norm_iso(_hit[0]) if _hit else (
            datetime.date.fromisoformat(_sd) + datetime.timedelta(days=1)).isoformat()
        triple = (r['symbol'], _ntd, r['_exit'])
        if triple not in _bar_triples:
            _bar_triples.append(triple)
    _bars_map = _prefetch_bar_windows(conn, _bar_triples)

    for row in rows:
        sym          = row['symbol']
        signal_date  = str(row['signal_date'])
        entry        = float(row['entry_price'] or 0)
        stop_loss    = row['stop_loss']
        sig_horizon  = row['_h']

        # Skip if already resolved at this specific horizon (technical source only — see the
        # outer query's NOT EXISTS comment above for why signal_source is part of this check).
        # Batched: membership in _prefetch_resolved_keys result (same predicate).
        if (sym, signal_date[:10], int(sig_horizon)) in _resolved_keys:
            continue

        # PHASE 1 FIX: Entry at next trading day's open (also handles NULL cmp —
        # the next-day open overrides the original entry, so skip the null-entry
        # guard until AFTER we've attempted to get it from OHLCV).
        signal_date_obj = datetime.date.fromisoformat(signal_date)

        # Get actual next trading day and its open price from DB
        next_trading_day_row = conn.execute("""
            SELECT date, open FROM stock_ohlcv
            WHERE symbol = ? AND date > ? AND COALESCE(is_suspect, 0) = 0
            ORDER BY date ASC LIMIT 1
        """, (sym, signal_date)).fetchone()

        if next_trading_day_row:
            next_trading_day = next_trading_day_row[0]
            # Override original entry (or fill in if cmp was NULL) with next-day open
            entry = float(next_trading_day_row[1])
        else:
            next_trading_day = (signal_date_obj + datetime.timedelta(days=1)).isoformat()

        if not entry:
            continue

        exit_target_date = row['_exit']
        if _awaiting_rescale(row['_level'], _bars_map.get((sym, _norm_iso(next_trading_day), _norm_iso(exit_target_date)), [])):
            continue

        outcome      = None
        exit_price   = None
        check_date   = None
        return_pct   = None
        max_return_pct = None

        # PHASE 1 FIX: Check SL on next trading day first (it has priority in intraday)
        if stop_loss and stop_loss > 0:
            sl_key = (sym, _norm_iso(next_trading_day),
                      _norm_iso(exit_target_date), round(float(stop_loss), 6))
            sl_hit = _sl_map.get(sl_key)
            if sl_hit is None:
                sl_hit = conn.execute("""
                    SELECT date, low, open FROM stock_ohlcv
                    WHERE symbol = ? AND date >= ? AND date <= ?
                      AND low <= ? AND COALESCE(is_suspect, 0) = 0
                    ORDER BY date ASC LIMIT 1
                """, (sym, next_trading_day, exit_target_date, stop_loss)).fetchone()

            if sl_hit:
                check_date = str(sl_hit[0])
                day_open   = float(sl_hit[2]) if sl_hit[2] else None
                # Gap-fill: if the day opened below the stop, we fill at open
                # (can't fill at stop on a gap-down). Otherwise fill at stop.
                if day_open and day_open < stop_loss:
                    exit_price = day_open
                else:
                    exit_price = float(stop_loss)
                return_pct = net_return_pct((exit_price - entry) / entry * 100)
                outcome    = 'STOP_LOSS'

        # If SL not hit, check exit at horizon date (using close price)
        if outcome is None:
            # AF-20260823-80 stage 3: batched GEQ_CLOSE lookup from _np_map,
            # inline SQL fallback on a miss.
            exd = _np_map.get((sym, exit_target_date, 'GEQ_CLOSE'))
            exit_row = exd if exd else conn.execute("""
                SELECT date, close FROM stock_ohlcv
                WHERE symbol = ? AND date >= ? AND COALESCE(is_suspect, 0) = 0
                ORDER BY date ASC LIMIT 1
            """, (sym, exit_target_date)).fetchone()

            if exit_row:
                check_date = str(exit_row[0])
                exit_price = float(exit_row[1])
                return_pct = net_return_pct((exit_price - entry) / entry * 100)
                
                # Dynamic volatility-adjusted threshold
                threshold = get_volatility_threshold(conn, sym, signal_date, sig_horizon)
                outcome    = ('WIN'  if return_pct > threshold  else
                              'LOSS' if return_pct < -threshold else
                              'NEUTRAL')
            else:
                outcome    = 'PENDING'
                return_pct = None

        # Peak favourable excursion only through the actual exit/check date. Looking through
        # the full horizon after a stop would credit price action that the trade never owned.
        if check_date and entry > 0:
            start_key = _norm_iso(next_trading_day)
            end_key = _norm_iso(exit_target_date)
            holding_bars = _bars_map.get((sym, start_key, end_key), [])
            eligible_highs = [float(b[1]) for b in holding_bars
                              if b[1] is not None and _norm_iso(b[0]) <= _norm_iso(check_date)]
            if eligible_highs:
                max_return_pct = (max(eligible_highs) - entry) / entry * 100

        if dry_run:
            msg = f"  [DRY] {sym} {signal_date} h={sig_horizon}d (entry:{next_trading_day}) -> {outcome}"
            if return_pct is not None:
                msg += f" ({return_pct:.2f}%)"
            print(msg)
            continue

        _write((
            sym, signal_date, sig_horizon, entry,
            check_date, exit_price,
            round(return_pct, 4) if return_pct is not None else None,
            outcome,
            row['signal_score'], row['signals_json'],
            round(max_return_pct, 4) if max_return_pct is not None else None,
        ))
        if outcome != 'PENDING':
            resolved += 1

    if not dry_run and sink is None:
        conn.commit()

    print(f"[OutcomeResolver] Resolved {resolved}/{len(rows)} signals.")
    return {'processed': len(rows), 'resolved': resolved,
            'last_key': (pending[-1][1], pending[-1][0])}


def _resolve_unified_batch(
    conn: ConnWrapper,
    horizon_days: int = 1,
    dry_run: bool = False,
    relabel_before: str | None = None,
    limit: int = 2000,
    after: tuple | None = None,
    keys: list | None = None,
    sink: list | None = None,
) -> dict:
    """
    Resolve outcomes for all signal sources (AI, Quant, Technical) from unified_signals.

    `keys` = [unified_signals.id] grades exactly those signals whatever their current outcome (a targeted
    re-grade after a price repair); `sink` collects each row's upsert parameters instead of writing
    (AF-20261112-12).
    """
    cutoff = _gradeable_cutoff(conn, horizon_days)

    # NOTE: the dedup intentionally excludes only rows already RESOLVED at this horizon.
    # Rows previously written as PENDING (horizon not yet elapsed / OHLCV missing at the
    # time) MUST be re-selected so they get resolved once data is available. The previous
    # version matched any existing row regardless of outcome, which permanently stranded
    # PENDING signals (root cause of ~86% of AI signals never resolving).
    # Do NOT filter on status='COMPLETED': the per-horizon NOT EXISTS below is the correct
    # guard. Filtering on status caused h1 to mark signals COMPLETED, starving h5/h15 passes.
    pending = _targeted_pending_us(conn, keys) if keys is not None else conn.execute("""
        SELECT us.id, us.symbol, us.signal_date, us.entry_price, us.stop_loss, us.signal_source,
               us.confidence_score, us.target_price
        FROM unified_signals us
        WHERE us.signal_date <= ?
          -- a signal the generator withdrew is not a trade (AF-20260930-33)
          AND COALESCE(us.status, 'ACTIVE') <> 'INVALIDATED_CONFLICT'
          -- canonical daily bars only: no bar after the signal = untradeable/retired code (AF-20260930-16)
          AND EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = us.symbol
                      AND o.date > CAST(us.signal_date AS date) AND COALESCE(o.is_suspect, 0) = 0)
          AND NOT EXISTS (
              SELECT 1 FROM unified_signal_outcomes uso
              WHERE uso.unified_signal_id = us.id
                AND uso.horizon_days = ?
                AND uso.outcome IN ('WIN','LOSS','NEUTRAL','STOP_LOSS')
                {relabel}
          )
          {after}
        ORDER BY us.signal_date DESC, us.id DESC
        LIMIT ?
    """.format(relabel=_RELABEL_USO if relabel_before else '',
               after='AND (us.signal_date, us.id) < (?, ?)' if after else ''),
        (cutoff, horizon_days) + ((relabel_before,) if relabel_before else ())
        + (tuple(after) if after else ()) + (limit,)).fetchall()

    cols = ['id', 'symbol', 'signal_date', 'entry_price', 'stop_loss', 'signal_source',
            'confidence_score', 'target_price']
    rows = [dict(zip(cols, r)) for r in pending]

    if not rows:
        print(f"[OutcomeResolver] No pending unified signals to resolve (horizon={horizon_days}d).")
        return {'processed': 0, 'resolved': 0}

    print(f"[OutcomeResolver] {len(rows)} unified signals pending resolution.")
    resolved = 0

    # AF-20260823-80 stage 2: batch the per-row next-day-open lookups below.
    _np_map_u = _prefetch_next_price(
        conn, [(r['symbol'], str(r['signal_date'])[:10], 'AFTER_OPEN') for r in rows])

    # AF-20260823-80 stage 3: holding-window daily bars for simulate_exit,
    # prefetched per (symbol, next_trading_day, exit_target). Window START must
    # be each row's RESOLVED next trading day (not signal_date) — anchoring on
    # signal_date would include the signal-day bar and change exit labels.
    # Mirrors the inline query's data dependency: map misses fall back to the
    # original per-row scan below.

    # AF-20260823-80: bulk-populate run-wide ATR/vol caches for every pending row
    # before the loop — get_atr/get_volatility_threshold become dict lookups.
    prepare_outcome_caches(conn, rows)

    def _resolved_ntd(r):
        hit = _np_map_u.get((str(r['symbol']), str(r['signal_date'])[:10], 'AFTER_OPEN'))
        if hit:
            return _norm_iso(hit[0])
        return (datetime.date.fromisoformat(str(r['signal_date'])[:10])
                + datetime.timedelta(days=1)).isoformat()

    _cal = _session_calendar(conn, rows, 'signal_date')
    for r in rows:
        r['_exit'] = _nth_session_after(_cal, r['signal_date'], int(horizon_days))
    _bars_map_u = _prefetch_bar_windows(
        conn,
        [(str(r['symbol']), _resolved_ntd(r), r['_exit']) for r in rows])

    # signal_score/intraday_max_return_pct/intraday_min_return_pct/exit_time fix (2026-08-07,
    # dead-column sweep): all 4 had zero writers (confirmed live, 89,713/89,713 rows null).
    # signal_score is round(confidence_score) -- unified_signals has no separate bare
    # "signal_score" column, and confidence_score is the closest real match (already SELECTed
    # into `cols` above but never used). intraday_max/min_return_pct come from simulate_exit's
    # now-returned mfe_pct/mae_pct. exit_time is only set on the intraday-bar path (see above).
    upsert = """
        INSERT INTO unified_signal_outcomes
            (unified_signal_id, signal_source, symbol, signal_date, horizon_days,
             entry_price, entry_time, check_date, exit_price, outcome, return_pct,
             exit_reason, signal_score, intraday_max_return_pct, intraday_min_return_pct,
             exit_time, computed_at)
        VALUES (?,?,?,?,?,?,CURRENT_TIMESTAMP,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(unified_signal_id, horizon_days) DO UPDATE SET
            entry_price=excluded.entry_price,
            check_date=excluded.check_date, exit_price=excluded.exit_price,
            outcome=excluded.outcome, return_pct=excluded.return_pct,
            exit_reason=excluded.exit_reason,
            signal_score=excluded.signal_score,
            intraday_max_return_pct=excluded.intraday_max_return_pct,
            intraday_min_return_pct=excluded.intraday_min_return_pct,
            exit_time=excluded.exit_time,
            computed_at=excluded.computed_at
    """

    def _write(params):
        if sink is not None:
            sink.append(params)
        else:
            conn.execute(upsert, params)

    for row in rows:
        uid = row['id']
        sym = row['symbol']
        signal_date = str(row['signal_date'])
        entry = float(row['entry_price'] or 0)
        stop_loss = float(row['stop_loss']) if row['stop_loss'] else None
        source = row['signal_source']

        # AF-20261118-07: the same basis rule as resolve_recommendation_log (AF-20261118-05): a
        # signal-day bar > 20% from the published entry means the bars were back-adjusted since,
        # so the published levels move onto the bars' basis.
        # ponytail: one indexed lookup per row; prefetch like _np_map_u if batches grow large.
        basis = 1.0
        if entry > 0:
            sb = conn.execute(
                "SELECT close FROM stock_ohlcv WHERE symbol = ? AND date <= ? AND COALESCE(is_suspect,0)=0 ORDER BY date DESC LIMIT 1",
                (sym, signal_date[:10])).fetchone()
            if sb and sb[0]:
                basis = _level_basis(conn, sym, signal_date[:10], entry, float(sb[0]))
                entry *= basis
                stop_loss = stop_loss * basis if stop_loss else None

        signal_level = entry
        signal_date_obj = datetime.date.fromisoformat(signal_date[:10])
        # AF-20260823-80 stage 2: batched next-open map, inline SQL fallback.
        nphit = _np_map_u.get((sym, signal_date[:10], 'AFTER_OPEN'))
        if not nphit:
            nphit = conn.execute("""
                SELECT date, open FROM stock_ohlcv
                WHERE symbol = ? AND date > ? AND COALESCE(is_suspect, 0) = 0
                ORDER BY date ASC LIMIT 1
            """, (sym, signal_date[:10])).fetchone()

        if nphit:
            next_trading_day = nphit[0]
            # Override original entry with the realistic next-day open price
            entry = float(nphit[1])
        else:
            next_trading_day = (signal_date_obj + datetime.timedelta(days=1)).isoformat()

        if not entry:
            continue
            
        exit_target_date = row['_exit']

        # #2 exit policy: replay daily bars through target-capture / scale-out / chandelier
        # trailing / time exit instead of just booking the horizon close.
        target = float(row['target_price']) * basis if row.get('target_price') else None
        atr = get_atr(conn, sym, signal_date[:10])
        # AF-20260823-80 stage 3: batched holding-window bars; inline fallback.
        _bkey = (sym, _norm_iso(next_trading_day), _norm_iso(exit_target_date))
        _bw = _bars_map_u.get(_bkey)
        if _bw:
            bars = [_bar(b) for b in _bw]
        else:
            bar_rows = conn.execute("""
                SELECT date, high, low, close, open FROM stock_ohlcv
                WHERE symbol = ? AND date >= ? AND date <= ? AND COALESCE(is_suspect, 0) = 0
                ORDER BY date ASC
            """, (sym, next_trading_day, exit_target_date)).fetchall()
            bars = [_bar(b) for b in bar_rows]

        # Check if we can use intraday bars for path resolution.
        # NOTE: uses query_all() (its own isolated connection), not the shared `conn` — this
        # function commits once at the end of the whole row loop, so if this ran on `conn` a
        # failure here would (a) on Postgres, abort the shared transaction and poison every
        # later query on `conn` for the rest of the loop (this exact bug hit production:
        # InFailedSqlTransaction downstream in get_volatility_threshold for an unrelated
        # symbol), and (b) a bare conn.rollback() to recover would discard every already-
        # processed row's uncommitted UPSERT from earlier in this same loop.
        use_intra = False
        # intraday_ohlcv is never back-adjusted (AF-20261118-07), so not once basis != 1.
        if next_trading_day and exit_target_date and basis == 1.0:
            try:
                start_d = datetime.date.fromisoformat(next_trading_day)
                end_d = datetime.date.fromisoformat(exit_target_date)
                _IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
                session_start = datetime.datetime(start_d.year, start_d.month, start_d.day, 9, 15, tzinfo=_IST).isoformat()
                session_end   = datetime.datetime(end_d.year, end_d.month, end_d.day, 15, 30, tzinfo=_IST).isoformat()

                intra_rows = _intraday_bars(sym, session_start, session_end)
                if len(intra_rows) >= 5:
                    bars = [_bar(b) for b in intra_rows]
                    use_intra = True
            except Exception:
                pass

        if _awaiting_rescale(signal_level, bars):
            continue

        # Query total dividend paid during holding period (isolated connection — see above).
        dividend_sum = 0.0
        if next_trading_day and exit_target_date:
            try:
                div_row = query_one("""
                    SELECT COALESCE(SUM(amount), 0.0) FROM corporate_actions
                    WHERE symbol = ? AND action_type = 'DIVIDEND'
                      AND ex_date >= ? AND ex_date <= ?
                """, (sym, _norm_iso(next_trading_day), _norm_iso(exit_target_date)))
                if div_row:
                    dividend_sum = float(div_row[0])
            except Exception:
                pass

        outcome, exit_price, check_date, return_pct, exit_reason = None, None, None, None, None
        mfe_pct = mae_pct = exit_time = None

        if not bars:
            outcome = 'PENDING'
        else:
            initial_stop = stop_loss if (stop_loss and stop_loss > 0) else None
            # Direction from the row's OWN GEOMETRY (target below stop = short), the same rule
            # signals.ts's resolveSignalOutcome and resolve_stuck_unified_signals.py use -- never
            # a signal_type string list, which is the defect those two were written to repair
            # (this column has grown a new spelling twice). Absent either level there is no
            # direction to read, so it stays long, which is what this code already assumed.
            # AF-20261008-10.
            sim_direction = ('short' if (target is not None and initial_stop is not None
                                         and target < initial_stop) else 'long')
            check_date, exit_price, exit_reason, gross, mfe_pct, mae_pct = simulate_exit(
                bars, entry=entry, initial_stop=initial_stop, target=target, atr=atr,
                direction=sim_direction)
            # exit_time (timestamptz) only gets real precision when the intraday 15m path was
            # used above -- `check_date` is then already a full datetime string; on the daily-
            # bar fallback it's a bare date, so exit_time stays NULL rather than fabricating a
            # midnight timestamp that implies precision we don't actually have.
            if use_intra:
                exit_time = check_date

            # Incorporate dividend returns if any paid during the trade
            gross += _dividend_pct(dividend_sum, entry, sym)

            return_pct = net_return_pct(gross)
            if not is_plausible_return(return_pct):
                # Phantom move from a bad/unadjusted bar — neither a win nor a loss, and
                # the return itself is untrustworthy, so null it so it can't skew the
                # per-source averages reward_engine/strategy_optimizer learn from. mfe/mae are
                # derived from the same suspect bars, so null them too for the same reason.
                outcome, exit_reason, return_pct = 'NEUTRAL', 'SUSPECT_DATA', None
                mfe_pct = mae_pct = None
            elif exit_reason == 'STOP_LOSS' and return_pct <= 0:
                # A stop after a scale-out at target can net positive; that is not a loss, and
                # every reader counts STOP_LOSS as one. exit_reason keeps the stop (AF-20261117-19).
                outcome = 'STOP_LOSS'
            else:
                threshold = get_volatility_threshold(conn, sym, signal_date, horizon_days)
                outcome = ('WIN' if return_pct > threshold else
                           'LOSS' if return_pct < -threshold else
                           'NEUTRAL')

        if dry_run:
            msg = f"  [DRY] UNIFIED {sym} {signal_date} (entry:{next_trading_day}) -> {outcome}"
            if return_pct is not None: msg += f" ({return_pct:.2f}% via {exit_reason})"
            print(msg)
            continue

        if keys is not None and sink is None and outcome == 'PENDING':
            continue                      # a re-grade never takes a grade away

        conf = row.get('confidence_score')
        signal_score = round(conf) if conf is not None else None

        _write((
            uid, source, sym, signal_date, horizon_days, entry,
            check_date, exit_price, outcome,
            round(return_pct, 4) if return_pct is not None else None,
            exit_reason,
            signal_score,
            round(mfe_pct, 4) if mfe_pct is not None else None,
            round(mae_pct, 4) if mae_pct is not None else None,
            exit_time,
        ))

        if outcome != 'PENDING':
            resolved += 1

    if not dry_run and sink is None:
        conn.commit()

    print(f"[OutcomeResolver] Resolved {resolved}/{len(rows)} unified signals.")
    return {'processed': len(rows), 'resolved': resolved,
            'last_key': (pending[-1][2], pending[-1][0])}


# ohlcv_adjust.py and the split feeds run weekly, so older bars can stay on the pre-split basis this long.
RESCALE_WAIT_DAYS = 10


def _bar(b) -> tuple:
    """(date, high, low, close, open) as simulate_exit reads it; the open may be missing."""
    return (str(b[0]), float(b[1]), float(b[2]), float(b[3]), float(b[4]) if b[4] else None)


def _awaiting_rescale(level: float, bars: list) -> bool:
    """True when a bar of the last RESCALE_WAIT_DAYS lies entirely more than 20% from the close before it (`level` for
    the first bar). After a split the older bars are not rescaled yet, so entry, stop and bars are on two bases
    (AF-20261222-03). `bars` are (date, high, low, close[, open]). An older gap is taken as real and graded."""
    since = (datetime.date.today() - datetime.timedelta(days=RESCALE_WAIT_DAYS)).isoformat()
    for day, high, low, close, *_ in bars:
        if level and str(day)[:10] > since and (high < level * (1 - BASIS_SEAM_MIN) or low > level * (1 + BASIS_SEAM_MIN)):
            return True
        level = close
    return False


def _intraday_bars(sym: str, start: str, end: str):
    """15m bars for grading. Stored zero-priced rows would trigger any stop (AF-20261221-05), and so would the
    placeholder bars a vendor sends for a stock that has stopped trading: use only days with a good daily bar.
    15m bars are never back-adjusted, daily bars are: one outside its day's range means two price scales, so return
    none and let the caller grade the daily bars (AF-20261227-24; the 20% basis check misses smaller factors)."""
    rows = query_all("""
        SELECT i.datetime, i.high, i.low, i.close, i.open, o.high, o.low FROM intraday_ohlcv i
        JOIN stock_ohlcv o ON o.symbol = i.symbol AND COALESCE(o.is_suspect, 0) = 0
             AND CAST(o.date AS date) = CAST(i.datetime AT TIME ZONE 'Asia/Kolkata' AS date)
        WHERE i.symbol = ? AND i.datetime >= ? AND i.datetime <= ? AND i.interval = '15m'
          AND i.open > 0 AND i.high > 0 AND i.low > 0 AND i.close > 0
        ORDER BY i.datetime ASC
    """, (sym, start, end))
    if any(r[5] and r[6] and (float(r[1]) > float(r[5]) * 1.01 or float(r[2]) < float(r[6]) * 0.99) for r in rows):
        return []
    return rows


def resolve_dl_predictions(conn: ConnWrapper, dry_run: bool = False) -> dict[str, int]:
    """
    Grade deep_learning_predictions whose horizon has elapsed.
    Fills actual_ret_5d / actual_ret_15d and outcome_5d / outcome_15d ('UP'|'DOWN'|'FLAT')
    using realistic next-trading-day entry and horizon-close exit from stock_ohlcv.
    Nothing graded these before, so all rows sat NULL forever.
    """
    def _symbol_vol_threshold(sym: str, as_of: str) -> float:
        """Return a vol-scaled UP/DOWN threshold for a stock.
        Uses 20-day RMS of daily returns; split/bonus days excluded (|ret| > 25%);
        result capped between 0.3% and 2.0%."""
        rows = conn.execute(
            "SELECT close FROM stock_ohlcv WHERE symbol=? AND date <= ? "
            "AND COALESCE(is_suspect,0)=0 ORDER BY date DESC LIMIT 21",
            (sym, as_of),
        ).fetchall()
        closes = [float(r[0]) for r in rows if r[0]]
        if len(closes) < 5:
            return 0.5  # fallback
        # Reverse to chronological order for _clean_daily_returns
        daily_rets = _clean_daily_returns(list(reversed(closes)))
        if not daily_rets:
            return 0.5
        rms = (sum(r ** 2 for r in daily_rets) / len(daily_rets)) ** 0.5
        return max(0.3, min(2.0, rms * 0.5))

    # Precompute per-symbol vol thresholds to avoid one query per prediction row
    _vol_cache: dict[str, float] = {}

    def grade_for(col_ret: str, col_out: str, horizon: int) -> int:
        cutoff = _gradeable_cutoff(conn, horizon)
        pending = conn.execute(f"""
            SELECT id, symbol, prediction_date
            FROM deep_learning_predictions
            WHERE {col_out} IS NULL
              AND prediction_date <= ?
            ORDER BY prediction_date DESC
            LIMIT 5000
        """, (cutoff,)).fetchall()

        graded = 0
        _cal = _session_calendar(conn, [{'d': r[2]} for r in pending], 'd')
        # AF-20260823-80: batch the per-row next-open / horizon-close lookups.
        np_triples, ex_triples = [], []
        for _, sym_p, pd_p in pending:
            pd_s = str(pd_p)[:10]
            ex_d = _nth_session_after(_cal, pd_s, horizon)
            np_triples.append((sym_p, pd_s, 'AFTER_OPEN'))
            ex_triples.append((sym_p, ex_d, 'GEQ_CLOSE'))
        _np_map = _prefetch_next_price(conn, np_triples)
        _ex_map = _prefetch_next_price(conn, ex_triples)
        prepare_outcome_caches(conn, [{'symbol': r[1], 'prediction_date': str(r[2])[:10]} for r in pending])
        for pid, sym, pred_date in pending:
            pd_str = str(pred_date)[:10]
            try:
                pd_obj = datetime.date.fromisoformat(pd_str)
            except ValueError:
                continue

            nphit = _np_map.get((str(sym), pd_str, 'AFTER_OPEN'))
            exhit = _ex_map.get((str(sym), _nth_session_after(_cal, pd_str, horizon), 'GEQ_CLOSE'))
            if not nphit or nphit[1] is None or not exhit or exhit[1] is None:
                continue  # leave NULL; will retry next run once OHLCV lands
            entry = float(nphit[1] or 0)
            if entry <= 0:
                continue
            ret = (float(exhit[1]) - entry) / entry * 100

            # Vol-scaled threshold (same RMS math, now served from the warmed
            # closes cache; the original per-row query remains the fallback).
            closes = _CLOSES_CACHE.get((str(sym), pd_str))
            threshold_pct = (_dl_vol_from_closes(closes) if closes
                             else _symbol_vol_threshold(sym, pd_str))
            outcome = 'UP' if ret > threshold_pct else 'DOWN' if ret < -threshold_pct else 'FLAT'

            if dry_run:
                continue
            conn.execute(
                f"UPDATE deep_learning_predictions SET {col_ret}=?, {col_out}=? WHERE id=?",
                (round(ret, 4), outcome, pid),
            )
            graded += 1
        return graded

    g5 = grade_for('actual_ret_5d', 'outcome_5d', 5)
    g15 = grade_for('actual_ret_15d', 'outcome_15d', 15)
    if not dry_run:
        conn.commit()
    print(f"[OutcomeResolver] Graded DL predictions: 5d={g5}, 15d={g15}")
    return {'graded_5d': g5, 'graded_15d': g15}


def expire_stale_pending(conn: ConnWrapper, horizon_days: int, dry_run: bool = False) -> int:
    """Count stale PENDING outcomes without fabricating a zero-return NEUTRAL label.

    Resolvers run first and use the last available valid close for a partial window. Anything
    still PENDING is not safely gradeable; keep it out of resolved-label consumers and report
    the backlog instead of converting missing data into a real-looking 0.0% outcome.
    """
    traded = ("AND EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = {t}.symbol "
              "AND o.date > CAST({t}.signal_date AS date) AND COALESCE(o.is_suspect, 0) = 0)")
    cutoff = (datetime.date.today() - datetime.timedelta(days=horizon_days * 2)).isoformat()

    rows = conn.execute("""
        SELECT symbol, signal_date, horizon_days
        FROM signal_outcomes
        WHERE outcome = 'PENDING'
          AND horizon_days = ?
          AND signal_date < ?
          {traded}
    """.format(traded=traded.format(t='signal_outcomes')), (horizon_days, cutoff)).fetchall()

    # unified + rec_log stale PENDING counts (for logging)
    uni_stale = conn.execute("""
        SELECT COUNT(*) FROM unified_signal_outcomes
        WHERE outcome = 'PENDING' AND horizon_days = ? AND signal_date < ? {traded}
    """.format(traded=traded.format(t='unified_signal_outcomes')), (horizon_days, cutoff)).fetchone()[0]
    rec_stale = conn.execute("""
        SELECT COUNT(*) FROM recommendation_log
        WHERE outcome = 'PENDING' AND COALESCE(horizon_days, 15) = ? AND signal_date < ? {traded}
    """.format(traded=traded.format(t='recommendation_log')), (horizon_days, cutoff)).fetchone()[0]

    mode = "Would leave" if dry_run else "Leaving"
    print(f"[OutcomeResolver] {mode} stale {horizon_days}D PENDING rows ungraded "
          f"(signal_outcomes={len(rows)}, unified={uni_stale}, rec_log={rec_stale}); "
          "no synthetic zero-return labels written")
    return len(rows)


def stale_pending_horizons(conn: ConnWrapper) -> list[int]:
    """Every horizon that still holds a PENDING row in any of the three outcome tables.

    AF-20261001-01: the sweep (like the resolve_* passes) was keyed to the horizon the OPERATOR
    passed — the two job call sites only ever pass 1/5/15 — but the tables carry
    {1,2,3,5,7,14,15,30}, written by their own engines (confluence resolves at h7; rec_log
    writers stamp their own horizon). A horizon nobody passes was never resolved and never
    expired, so its stale PENDING rows sat forever: 269 h7 rows past their window, every one
    priceable (measured live 2026-10-01)."""
    rows = conn.execute("""
        SELECT DISTINCT horizon_days FROM (
            SELECT horizon_days FROM signal_outcomes WHERE outcome = 'PENDING'
            UNION
            SELECT horizon_days FROM unified_signal_outcomes WHERE outcome = 'PENDING'
            UNION
            SELECT COALESCE(horizon_days, 15) FROM recommendation_log WHERE outcome = 'PENDING'
        ) h
        ORDER BY horizon_days
    """).fetchall()
    return [int(r[0]) for r in rows]


def expire_stale_pending_all(conn: ConnWrapper, dry_run: bool = False) -> int:
    """Run the stale-PENDING sweep for every horizon actually present, not just the passed one.

    Also covers the AF-20260930-30 `--relabel-before` backfill path, which re-stamps PENDING
    over previously-expired rows (window bars missing under the new session definition) and
    previously skipped the sweep entirely — the 09-30 campaign left 2,141 stale-but-priceable
    h5/h15 PENDING rows unswept until the next scheduled run (measured live 2026-10-01)."""
    total = 0
    for h in stale_pending_horizons(conn):
        total += expire_stale_pending(conn, h, dry_run=dry_run)
    return total


# A published level and today's back-adjusted bars differ by more than this only across a
# back-adjustment (split, bonus, demerger, capital reduction; a 4:5 split moves price 20%).
BASIS_SEAM_MIN = 0.2


def _level_basis(conn, sym: str, signal_date: str, level: float, bar_close: float) -> float:
    """Factor that puts a price published on `signal_date` on the basis of today's back-adjusted bars. A rights issue
    moves prices by less than BASIS_SEAM_MIN (SHIVAMAUTO 0.8367): there the recorded factor is used, and only when it
    is nearer to the gap than no adjustment is (AF-20261227-24)."""
    ratio = bar_close / level
    if abs(ratio - 1) > BASIS_SEAM_MIN:
        return ratio
    if abs(ratio - 1) <= 0.02:
        return 1.0
    factor = 1.0
    for (f,) in conn.execute("SELECT factor FROM ohlcv_adjustment_factors WHERE symbol = ? AND ex_date > CAST(? AS date) "
                             "AND ex_date <= CURRENT_DATE AND factor > 0", (sym, signal_date)).fetchall():
        factor *= float(f)
    return factor if abs(ratio - factor) < abs(ratio - 1) else 1.0


def _dividend_pct(dividend_sum: float, entry: float, sym: str) -> float:
    """Cash dividends paid in the window, as % of entry. An amount above BASIS_SEAM_MIN of the entry
    is implausible and ignored: MEDICO 54.0 on a Rs 48 stock was CHENNPETRO's dividend booked under
    a shared MoneyControl code (AF-20261118-05, root cause AF-20261118-06).
    ponytail: also drops a real special dividend above 20% (ASTERDM Rs 118 on Rs 513, 2024)."""
    if not dividend_sum or dividend_sum <= 0 or not entry:
        return 0.0
    if dividend_sum / entry > BASIS_SEAM_MIN:
        print(f"[OutcomeResolver] {sym}: dividend {dividend_sum} on entry {entry:.2f} is implausible; ignored", file=sys.stderr)
        return 0.0
    return dividend_sum / entry * 100


def resolve_recommendation_log(
    conn: ConnWrapper,
    horizon_days: int = 15,
    dry_run: bool = False,
    relabel_before: str | None = None,
    limit: int = 2000,
    keys: list | None = None,
    sink: list | None = None,
) -> dict[str, int]:
    """Resolve recommendation_log.outcome by checking OHLCV data after the signal horizon.

    `keys` = [recommendation_log.id] grades exactly those rows whatever their current outcome (a targeted
    re-grade after a price repair); `sink` collects (outcome, exit_price, return_pct, id) instead of writing."""
    # Each row is gradeable only once its OWN horizon has passed. A single run-level cutoff let the
    # horizon-1 run grade 15-session rows on one bar (AF-20261118-04).
    horizons = sorted({int(r[0]) for r in conn.execute(
        "SELECT DISTINCT horizon_days FROM recommendation_log WHERE horizon_days IS NOT NULL").fetchall()}
        | {horizon_days})
    row_cutoff = "CASE COALESCE(horizon_days, ?) {} END".format(
        " ".join("WHEN ? THEN ?" for _ in horizons))
    cutoff_params = (horizon_days,) + tuple(x for h in horizons for x in (h, _gradeable_cutoff(conn, h)))

    pending = conn.execute("""
        SELECT id, symbol, signal_date, entry_price, stop_loss, target_1,
               COALESCE(horizon_days, ?) AS rl_horizon
        FROM recommendation_log
        WHERE id = ANY(CAST(? AS bigint[]))
    """, (horizon_days, list(keys))).fetchall() if keys is not None else conn.execute("""
        SELECT id, symbol, signal_date, entry_price, stop_loss, target_1,
               COALESCE(horizon_days, ?) AS rl_horizon
        FROM recommendation_log
        WHERE (outcome IS NULL OR outcome = 'PENDING' {relabel})
          -- A row with no published entry (scoring_engine recs: no entry/stop/target) is a long from the
          -- next open (AF-20261118-08); one already EXPIRED as ungradeable stays out.
          AND (entry_price IS NOT NULL OR COALESCE(status, '') <> 'EXPIRED')
          AND signal_date::text <= {row_cutoff}
        ORDER BY signal_date DESC
        LIMIT ?
    """.format(relabel="OR resolved_at < ?" if relabel_before else '', row_cutoff=row_cutoff),
        (horizon_days,) + ((relabel_before,) if relabel_before else ()) + cutoff_params + (limit,)).fetchall()

    cols = ['id', 'symbol', 'signal_date', 'entry_price', 'stop_loss', 'target_1', 'rl_horizon']
    rows = [dict(zip(cols, r)) for r in pending]

    if not rows:
        print("[OutcomeResolver] No pending recommendation_log entries to resolve.")
        return {'processed': 0, 'resolved': 0}

    print(f"[OutcomeResolver] {len(rows)} recommendation_log entries pending resolution.")
    resolved = 0
    _cal = _session_calendar(conn, rows, 'signal_date')

    for row in rows:
        rec_id = row['id']
        sym = row['symbol']
        signal_date = str(row['signal_date'])
        published = float(row['entry_price'] or 0)
        entry = published
        stop_loss = float(row['stop_loss']) if row['stop_loss'] else None
        h = int(row['rl_horizon'] or horizon_days)

        signal_date_str = signal_date[:10]
        signal_date_obj = datetime.date.fromisoformat(signal_date_str)

        next_row = conn.execute(
            "SELECT date, open FROM stock_ohlcv WHERE symbol = ? AND date > ? AND COALESCE(is_suspect,0)=0 ORDER BY date ASC LIMIT 1",
            (sym, signal_date_str)
        ).fetchone()
        next_trading_day = next_row[0] if next_row else (signal_date_obj + datetime.timedelta(days=1)).isoformat()
        exit_target_date = _nth_session_after(_cal, signal_date_str, h)

        # AF-20261117-13 / AF-20261118-05: stock_ohlcv is back-adjusted (splits, bonuses, demergers,
        # capital reductions); the published levels are not. Entry was the signal-day close when
        # published, so a signal-day bar > 20% away means the bars are on another basis, wherever
        # the adjustment's ex-date falls: put the levels on the bars' basis.
        basis = 1.0
        sb = conn.execute(
            "SELECT close FROM stock_ohlcv WHERE symbol = ? AND date <= ? AND COALESCE(is_suspect,0)=0 ORDER BY date DESC LIMIT 1",
            (sym, signal_date_str)).fetchone()
        if published and sb and sb[0]:
            basis = _level_basis(conn, sym, signal_date_str, entry, float(sb[0]))
            entry *= basis
            stop_loss = stop_loss * basis if stop_loss else None

        # AF-20261117-12 (owner decision 2026-11-18): fill at the next session's open, the first
        # price a reader of the published rec could trade, like the signal resolvers. The stop and
        # target stay the published levels.
        signal_level = entry
        if next_row and next_row[1] and float(next_row[1]) > 0:
            entry = float(next_row[1])
        if not entry:
            continue

        # #2 exit policy: target-capture / scale-out / chandelier trailing over the bar window.
        target = float(row['target_1']) * basis if row.get('target_1') else None
        atr = get_atr(conn, sym, signal_date_str)
        bar_rows = conn.execute("""
            SELECT date, high, low, close, open FROM stock_ohlcv
            WHERE symbol = ? AND date >= ? AND date <= ? AND COALESCE(is_suspect,0)=0
            ORDER BY date ASC
        """, (sym, next_trading_day, exit_target_date)).fetchall()
        bars = [_bar(b) for b in bar_rows]

        # Check if we can use intraday bars for path resolution.
        # NOTE: uses query_all() (its own isolated connection), not the shared `conn` — this
        # function commits once at the end of the whole row loop, so if this ran on `conn` a
        # failure here would (a) on Postgres, abort the shared transaction and poison every
        # later query on `conn` for the rest of the loop (this exact bug hit production:
        # InFailedSqlTransaction downstream in get_volatility_threshold for an unrelated
        # symbol), and (b) a bare conn.rollback() to recover would discard every already-
        # processed row's uncommitted UPSERT from earlier in this same loop.
        use_intra = False
        # intraday_ohlcv is never back-adjusted: once the levels are on the daily bars' adjusted
        # basis (basis != 1), raw 15-minute bars would grade against the wrong price (AF-20261118-05).
        # With no published entry the basis cannot be checked at all, so daily bars only (AF-20261118-08).
        if next_trading_day and exit_target_date and basis == 1.0 and published:
            try:
                start_d = datetime.date.fromisoformat(next_trading_day)
                end_d = datetime.date.fromisoformat(exit_target_date)
                _IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
                session_start = datetime.datetime(start_d.year, start_d.month, start_d.day, 9, 15, tzinfo=_IST).isoformat()
                session_end   = datetime.datetime(end_d.year, end_d.month, end_d.day, 15, 30, tzinfo=_IST).isoformat()

                intra_rows = _intraday_bars(sym, session_start, session_end)
                if len(intra_rows) >= 5:
                    bars = [_bar(b) for b in intra_rows]
                    use_intra = True
            except Exception:
                pass

        if _awaiting_rescale(signal_level, bars):
            continue

        # Query total dividend paid during holding period (isolated connection — see above).
        dividend_sum = 0.0
        if next_trading_day and exit_target_date:
            try:
                div_row = query_one("""
                    SELECT COALESCE(SUM(amount), 0.0) FROM corporate_actions
                    WHERE symbol = ? AND action_type = 'DIVIDEND'
                      AND ex_date >= ? AND ex_date <= ?
                """, (sym, _norm_iso(next_trading_day), _norm_iso(exit_target_date)))
                if div_row:
                    dividend_sum = float(div_row[0])
            except Exception:
                pass

        outcome, exit_price, return_pct = None, None, None
        if not bars:
            outcome = 'PENDING'
        else:
            initial_stop = stop_loss if (stop_loss and stop_loss > 0) else None
            # recommendation_log has no mfe/mae-equivalent columns to write, unlike
            # unified_signal_outcomes above -- discarded here, not a bug.
            _, exit_price, exit_reason, gross, _, _ = simulate_exit(
                bars, entry=entry, initial_stop=initial_stop, target=target, atr=atr)
            
            # Incorporate dividend returns if any paid during the trade
            gross += _dividend_pct(dividend_sum, entry, sym)
                
            return_pct = net_return_pct(gross)
            # A stop after a scale-out at target (or with a dividend) can net positive; only a
            # losing stop-out is forced to LOSS (AF-20261117: 9.7k positive-return LOSS rows).
            if exit_reason == 'STOP_LOSS' and return_pct <= 0:
                outcome = 'LOSS'
            else:
                threshold = get_volatility_threshold(conn, sym, signal_date, h)
                outcome = ('WIN'  if return_pct > threshold  else
                           'LOSS' if return_pct < -threshold else
                           'NEUTRAL')

        if dry_run:
            msg = f"  [DRY] REC_LOG {sym} {signal_date} -> {outcome}"
            if return_pct is not None:
                msg += f" ({return_pct:.2f}%)"
            print(msg)
            continue

        if sink is not None:
            sink.append((outcome, exit_price, round(return_pct, 4) if return_pct is not None else None, rec_id))
            continue

        if keys is not None:
            # A re-grade never takes a grade away, and resolved_at stays the day the plan closed (recPlanAlerts.ts).
            if outcome != 'PENDING':
                conn.execute("UPDATE recommendation_log SET outcome = ?, actual_exit_price = ?, actual_return_pct = ? WHERE id = ?",
                             (outcome, exit_price, round(return_pct, 4) if return_pct is not None else None, rec_id))
                resolved += 1
            continue

        conn.execute("""
            UPDATE recommendation_log
            SET outcome = ?,
                actual_exit_price = ?,
                actual_return_pct = ?,
                status = CASE WHEN ? != 'PENDING' THEN 'RESOLVED' ELSE status END,
                resolved_at = CASE WHEN ? != 'PENDING' THEN CURRENT_TIMESTAMP ELSE resolved_at END
            WHERE id = ?
        """, (outcome, exit_price,
              round(return_pct, 4) if return_pct is not None else None,
              outcome, outcome, rec_id))

        if outcome != 'PENDING':
            resolved += 1

    if not dry_run and sink is None:
        conn.commit()

    print(f"[OutcomeResolver] Resolved {resolved}/{len(rows)} recommendation_log entries.")
    return {'processed': len(rows), 'resolved': resolved}


def regrade_rechecked(conn: ConnWrapper, horizon_days: int, dry_run: bool = False, limit: int = 4000) -> dict[str, int]:
    """Grade trades again when a session they were open in was checked after they were graded (AF-20261227-19).

    The evening run grades the newest session on provisional 15-minute bars: the exchange file that
    intraday_day_check.py judges them against comes out near midnight. A re-graded unified row gets a new
    computed_at, so it is taken once; a recommendation_log row keeps resolved_at, so it is taken while it is recent."""
    checked_later = ("""EXISTS (SELECT 1 FROM intraday_day_check k WHERE k.symbol = t.symbol
                         AND k.trade_date > CAST(t.signal_date AS date) AND k.trade_date <= {last} AND k.checked_at > {graded})""")
    uni = [int(r[0]) for r in conn.execute("""
        SELECT t.unified_signal_id FROM unified_signal_outcomes t
        WHERE t.horizon_days = ? AND t.outcome IN ('WIN','LOSS','NEUTRAL','STOP_LOSS')
          AND t.check_date >= CURRENT_DATE - 10 AND {}
        ORDER BY t.check_date DESC, t.unified_signal_id DESC LIMIT ?
    """.format(checked_later.format(last="t.check_date", graded="t.computed_at")), (horizon_days, limit)).fetchall()]
    rec = [] if horizon_days != 15 else [int(r[0]) for r in conn.execute("""
        SELECT t.id FROM recommendation_log t
        WHERE t.outcome IN ('WIN','LOSS','NEUTRAL') AND t.resolved_at >= CURRENT_TIMESTAMP - INTERVAL '7 days' AND {}
        ORDER BY t.resolved_at DESC, t.id DESC LIMIT ?
    """.format(checked_later.format(last="CAST(t.resolved_at AS date)", graded="t.resolved_at")), (limit,)).fetchall()]
    if uni:
        _resolve_unified_batch(conn, horizon_days=horizon_days, dry_run=dry_run, keys=uni)
    if rec:
        resolve_recommendation_log(conn, horizon_days=horizon_days, dry_run=dry_run, keys=rec)
    print(f"[OutcomeResolver] Graded again on bars checked since: {len(uni)} unified, {len(rec)} recommendation_log.")
    return {'unified': len(uni), 'recommendation_log': len(rec)}


def run(horizon_days: int = 1, dry_run: bool = False):
    conn = connect()
    try:
        resolve_outcomes(conn, horizon_days=horizon_days, dry_run=dry_run)
        resolve_unified_outcomes(conn, horizon_days=horizon_days, dry_run=dry_run)
        resolve_recommendation_log(conn, horizon_days=horizon_days, dry_run=dry_run)
        resolve_dl_predictions(conn, dry_run=dry_run)
        regrade_rechecked(conn, horizon_days, dry_run=dry_run)
        # AF-20261001-01: sweep every horizon present in the tables, not just the one this
        # run() was invoked with — a horizon no call site passes (h7 confluence, h3, h30, ...)
        # was previously never expired, so its stale PENDING rows accumulated forever.
        expire_stale_pending_all(conn, dry_run=dry_run)
    finally:
        conn.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--horizon',  type=int, default=1)
    parser.add_argument('--dry-run',  action='store_true')
    parser.add_argument('--relabel-before', help='ISO timestamp: regrade labels computed before it (AF-20260930-30 backfill)')
    parser.add_argument('--limit', type=int, default=2000)
    args = parser.parse_args()
    if args.relabel_before:
        conn = connect()
        try:
            kw = dict(horizon_days=args.horizon, dry_run=args.dry_run,
                      relabel_before=args.relabel_before, limit=args.limit)
            resolve_outcomes(conn, **kw)
            resolve_unified_outcomes(conn, **kw)
            if args.horizon == 15:  # per-row 5/15 horizons are all gradeable under the h15 cutoff
                resolve_recommendation_log(conn, **kw)
            # The regrade re-stamps PENDING over rows whose window bars are missing under the
            # new definition — exactly the rows expire_stale_pending exists to sweep. Without
            # this a multi-day relabel campaign leaves stale PENDING unswept until the next
            # scheduled run (AF-20261001-01: 2,141 h5/h15 rows after the 09-30 campaign).
            expire_stale_pending_all(conn, dry_run=args.dry_run)
        finally:
            conn.close()
    else:
        run(horizon_days=args.horizon, dry_run=args.dry_run)
