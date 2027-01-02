#!/usr/bin/env python3
"""
High-Flyer Retrospective — daily winner attribution + precursor learning
========================================================================
Every evening, look at the stocks that actually flew today (big up-move on real
volume, or a fresh 52-week high) and ask two questions the rest of the stack
never asks:

1. RECALL — did any of our systems (unified ranker, trade signals, early-hours
   spotter, yesterday's own candidate list) have this name flagged in advance?
2. ATTRIBUTION — which observable precursors were present the day BEFORE the
   move, across the whole universe? Rolling lift per precursor tells us which
   setups actually precede big moves here, not in a textbook.
3. WRONG-DIRECTION — the sharper failure than a plain miss: a flyer that was
   classified Sell/Strong Sell the day before (rallied against our own call),
   or a diver (big down-move / fresh 52w low) that was classified Buy/Strong
   Buy (crashed after our own call). Plain recall only asks "did anything
   flag this"; it never catches the opposite-signed call. See the 2026-08-06
   CELLO incident (Sell called, then +15.69%) for why this matters.

Only two-tail directional lifts score TODAY's liquid active-equity universe. The
result stays a shadow research list until its next-open, cost-aware promotion gate
proves edge; tomorrow's run grades it and closes the loop.

Tables (self-created, like early_hours_predictions):
  high_flyer_retrospective  one row per (flyer, day): return, how it was missed/caught
  high_flyer_daily_stats    one row per day: recall by source + precursor counts
  high_flyer_candidates     one row per (as-of day, symbol): shadow research list

Run:  python high_flyer_retrospective.py            # latest completed session
      python high_flyer_retrospective.py --date 2026-07-08
"""

import argparse
import sys
import json
import math

import pandas as pd

from db_compat import connect, read_df, translate, safe_alter

RET_THRESHOLD = 0.04        # +4% day move
VOL_RATIO_THRESHOLD = 1.5   # on >=1.5x 20d avg volume
MIN_PRICE = 20.0            # skip penny noise
# The floor uses the prior close, the only price known before the open; reports without this tag
# used the evaluated day's own close (AF-20261030-09). flyer_classifier's labels still do.
PRICE_FLOOR_BASIS = "prior_close_v1"
MIN_BARS = 60               # need history for vol avg / 52w high
LIFT_WINDOW_DAYS = 60       # rolling window (trading days) for precursor lift
MIN_SUPPORT = 30            # flyer-occurrences of a precursor before its lift is trusted
MIN_LIFT = 1.15             # precursor must beat base rate by 15% to score candidates
MIN_DIRECTION_T = 2.90      # conservative family-wise gate for the fixed precursor set
MIN_DIRECTION_DATES = 20    # independent samples are dates, not correlated stocks
MAX_CANDIDATES = 30
FRESHNESS_SESSIONS = 5      # a candidate needs a trusted precursor newly active vs 5 sessions ago
TRADEABLE_ADT = 100_000_000 # Rs10cr/day, measured platform-wide user-grade liquidity floor
ROUND_TRIP_COST_PCT = 0.30  # slippage + fees; candidate turnover is effectively daily
MIN_EDGE_DATES = 40
CANDIDATE_METHOD_VERSION = "two_tail_date_cluster_v1"


def ensure_schema(con) -> None:
    cur = con.cursor()
    # `date` is DATE, not TEXT, and this body must keep matching db/schema.postgres.sql.
    # CREATE TABLE IF NOT EXISTS no-ops on an existing table, so a stale body here is invisible
    # for as long as the table survives -- and then silently UNDOES a migration the moment the
    # table is recreated. That happened: 20260903150000 converted this column TEXT -> DATE, the
    # table was later dropped from live, this DDL recreated it as TEXT, and `pgmigrations` still
    # read as if the conversion held (AF-20260917-19).
    cur.execute(translate("""
        CREATE TABLE IF NOT EXISTS high_flyer_retrospective (
            symbol       TEXT NOT NULL,
            date         DATE NOT NULL,
            return_pct   REAL NOT NULL,
            volume_ratio REAL,
            new_52w_high INTEGER DEFAULT 0,
            predicted_by TEXT,
            precursors   TEXT,
            open_to_close_pct REAL,
            adt_20d      DOUBLE PRECISION,
            computed_at  TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, date)
        )
    """))
    # direction/wrong_call added after the table's initial ship — safe_alter is a no-op
    # once applied, so this stays correct on every run against an already-migrated DB.
    # These pass `cur` deliberately: the CREATE above is still uncommitted on THIS connection,
    # and until 2026-09-17 safe_alter ignored the argument and opened its own, so the ALTERs
    # could not see the table and were swallowed into a warning (AF-20260917-19).
    safe_alter(cur, "ALTER TABLE high_flyer_retrospective ADD COLUMN IF NOT EXISTS direction TEXT DEFAULT 'up'")
    safe_alter(cur, "ALTER TABLE high_flyer_retrospective ADD COLUMN IF NOT EXISTS wrong_call INTEGER DEFAULT 0")
    safe_alter(cur, "ALTER TABLE high_flyer_retrospective ADD COLUMN IF NOT EXISTS prior_classification TEXT")
    # AF-20261007-06: the capturable half of the move, and the liquidity to judge it by.
    safe_alter(cur, "ALTER TABLE high_flyer_retrospective ADD COLUMN IF NOT EXISTS open_to_close_pct REAL")
    safe_alter(cur, "ALTER TABLE high_flyer_retrospective ADD COLUMN IF NOT EXISTS adt_20d DOUBLE PRECISION")
    cur.execute(translate("""
        CREATE TABLE IF NOT EXISTS high_flyer_daily_stats (
            date                  DATE PRIMARY KEY,
            universe_n            INTEGER,
            flyer_n               INTEGER,
            recall_json           TEXT,
            precursor_counts_json TEXT,
            diver_n               INTEGER,
            diver_precursor_counts_json TEXT,
            computed_at           TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """))
    safe_alter(cur, "ALTER TABLE high_flyer_daily_stats ADD COLUMN IF NOT EXISTS diver_n INTEGER")
    safe_alter(cur, "ALTER TABLE high_flyer_daily_stats ADD COLUMN IF NOT EXISTS diver_precursor_counts_json TEXT")
    cur.execute(translate("""
        CREATE TABLE IF NOT EXISTS high_flyer_candidates (
            date        DATE NOT NULL,
            symbol      TEXT NOT NULL,
            score       REAL NOT NULL,
            precursors  TEXT,
            method_version TEXT NOT NULL DEFAULT 'legacy',
            computed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (date, symbol)
        )
    """))
    safe_alter(cur, "ALTER TABLE high_flyer_candidates ADD COLUMN IF NOT EXISTS "
                    "method_version TEXT NOT NULL DEFAULT 'legacy'")
    con.commit()


# ── pure core ────────────────────────────────────────────────────────────────

def detect_flyers(close: pd.DataFrame, volume: pd.DataFrame, day) -> pd.DataFrame:
    """close/volume: dates x symbols frames covering >= MIN_BARS sessions up to `day`
    (inclusive). Returns DataFrame(symbol, return_pct, volume_ratio, new_52w_high)."""
    if day not in close.index:
        return pd.DataFrame(columns=["symbol", "return_pct", "volume_ratio", "new_52w_high"])
    hist = close.loc[:day]
    vhist = volume.loc[:day]
    enough = hist.notna().sum() >= MIN_BARS
    prev_close = hist.iloc[:-1].ffill().iloc[-1]
    ret = hist.iloc[-1] / prev_close - 1.0
    vol_avg20 = vhist.iloc[:-1].tail(20).mean()
    vol_ratio = vhist.iloc[-1] / vol_avg20.where(vol_avg20 > 0)
    high_252 = hist.iloc[:-1].tail(252).max()
    new_high = (hist.iloc[-1] > high_252) & (ret > 0)
    is_flyer = enough & (prev_close >= MIN_PRICE) & (
        ((ret >= RET_THRESHOLD) & (vol_ratio >= VOL_RATIO_THRESHOLD)) | new_high
    )
    out = pd.DataFrame({
        "symbol": close.columns,
        "return_pct": (ret * 100).round(2),
        "volume_ratio": vol_ratio.round(2),
        "new_52w_high": new_high.astype(int),
    })
    return out[is_flyer.reindex(close.columns).fillna(False).values].reset_index(drop=True)


def detect_divers(close: pd.DataFrame, volume: pd.DataFrame, day) -> pd.DataFrame:
    """Mirror of detect_flyers for big DOWN moves / fresh 52w lows. Same shape output
    (return_pct is negative, new_52w_high is repurposed as new_52w_low)."""
    if day not in close.index:
        return pd.DataFrame(columns=["symbol", "return_pct", "volume_ratio", "new_52w_high"])
    hist = close.loc[:day]
    vhist = volume.loc[:day]
    enough = hist.notna().sum() >= MIN_BARS
    prev_close = hist.iloc[:-1].ffill().iloc[-1]
    ret = hist.iloc[-1] / prev_close - 1.0
    vol_avg20 = vhist.iloc[:-1].tail(20).mean()
    vol_ratio = vhist.iloc[-1] / vol_avg20.where(vol_avg20 > 0)
    low_252 = hist.iloc[:-1].tail(252).min()
    new_low = (hist.iloc[-1] < low_252) & (ret < 0)
    is_diver = enough & (prev_close >= MIN_PRICE) & (
        ((ret <= -RET_THRESHOLD) & (vol_ratio >= VOL_RATIO_THRESHOLD)) | new_low
    )
    out = pd.DataFrame({
        "symbol": close.columns,
        "return_pct": (ret * 100).round(2),
        "volume_ratio": vol_ratio.round(2),
        "new_52w_high": new_low.astype(int),   # column name kept for schema reuse; means "new low" here
    })
    return out[is_diver.reindex(close.columns).fillna(False).values].reset_index(drop=True)


def entry_metrics(close: pd.DataFrame, volume: pd.DataFrame,
                  open_px: pd.DataFrame, day) -> pd.DataFrame:
    """The part of `day`'s move a reader of this report could actually have bought, plus the
    liquidity needed to judge whether the name is tradeable at all. AF-20261007-06.

    `return_pct` is close(D-1) -> close(D). A call published the evening before can be entered
    no earlier than D's OPEN, so the overnight gap is not capturable — and measured live
    2026-10-07 the gap is where the whole apparent edge of `high_flyer_candidates` sits
    (close-to-close +0.254% = gap +0.515% + open-to-close -0.253%). Storing open(D) -> close(D)
    beside it makes that visible every day instead of once, in a session.

    `adt_20d` is the trailing 20 sessions BEFORE `day` (close x volume), exclusive — a mover's
    own volume spike must not inflate the liquidity figure used to judge it. The flyer
    definition has a price floor and no ADT floor, which is why the report's population is
    microcap-dominated (`measurement.md`'s panel spec wants both).
    """
    cols = ["symbol", "open_to_close_pct", "adt_20d"]
    if day not in close.index:
        return pd.DataFrame(columns=cols)
    c_day = close.loc[day]
    o_day = open_px.loc[day] if day in open_px.index else pd.Series(index=close.columns, dtype=float)
    o_day = o_day.reindex(close.columns)
    # .where(> 0) rather than a guard per symbol: a 0 or NaN open yields NaN, never an inf.
    o2c = (c_day / o_day.where(o_day > 0) - 1.0) * 100
    hist_c = close.loc[:day].iloc[:-1].tail(20)
    hist_v = volume.loc[:day].iloc[:-1].tail(20)
    adt = (hist_c * hist_v).mean()
    return pd.DataFrame({
        "symbol": close.columns,
        "open_to_close_pct": o2c.round(2).values,
        "adt_20d": adt.reindex(close.columns).values,
    })


def ohlcv_precursor_flags(close: pd.DataFrame, volume: pd.DataFrame, asof) -> pd.DataFrame:
    """Price/volume-derived precursor flags as of `asof` (exclusive of any later data).
    Returns bool DataFrame indexed by symbol."""
    hist = close.loc[:asof]
    vhist = volume.loc[:asof]
    last = hist.ffill().iloc[-1]
    high_252 = hist.tail(252).max()
    sma200 = hist.tail(200).mean()
    ret21 = last / hist.iloc[:-21].ffill().iloc[-1] - 1.0 if len(hist) > 21 else last * float("nan")
    vol5 = vhist.tail(5).mean()
    vol20 = vhist.tail(20).mean()
    rng10 = (hist.tail(10).max() - hist.tail(10).min()) / last
    flags = pd.DataFrame({
        "near_52w_high": last >= 0.95 * high_252,
        "above_sma200": last > sma200,
        "up_21d": ret21 > 0.05,
        "vol_buildup_5v20": vol5 >= 1.3 * vol20.where(vol20 > 0),
        "tight_range_10d": rng10 <= 0.06,
    })
    return flags.fillna(False).astype(bool)


def ts_precursor_flags(ts: pd.DataFrame) -> pd.DataFrame:
    """Feature-store precursor flags from the latest technical_signals row per symbol.
    ts columns: symbol + feature cols. Returns bool DataFrame indexed by symbol."""
    if ts.empty:
        return pd.DataFrame()
    ts = ts.set_index("symbol")
    num = lambda c: pd.to_numeric(ts.get(c), errors="coerce")
    flags = pd.DataFrame({
        "rs_rank_63d_top": num("rs_rank_63d") >= 0.8,
        "rs_rank_21d_top": num("rs_rank_21d") >= 0.8,
        "adx_trending": num("adx") >= 25,
        "high_delivery": num("delivery_pct") >= 60,
        "calib_winprob_55": num("calibrated_win_probability") >= 0.55,
        "screener_bull_3plus": num("screener_bull_count") >= 3,
        "eps_beat_last_q": num("eps_beat_last_q") >= 1,
        "insider_buying": num("insider_buy_flag") >= 1,
    }, index=ts.index)
    return flags.fillna(False).astype(bool)


def compute_lifts(daily_stats: list[dict]) -> dict:
    """Estimate movement and directional precursor lift from both outcome tails.

    ``lift`` is the geometric mean of within-date P(flag|flyer) / P(flag|diver),
    with Jeffreys-style smoothing.  Comparing within each date removes broad market
    regime as a confound; the t statistic treats dates, not correlated stocks, as
    independent observations.
    The old winner-only ratio is retained as ``flyer_lift`` and a both-tail
    ``movement_lift`` diagnostic, but neither can authorize a bullish candidate.
    """
    tot_fly = sum(r["flyer_n"] for r in daily_stats)
    tot_div = sum(r.get("diver_n", 0) for r in daily_stats)
    tot_uni = sum(r["universe_n"] for r in daily_stats)
    if not tot_fly or not tot_div or not tot_uni:
        return {}
    out = {}
    names = {p for r in daily_stats for p in r["precursor_counts"]}
    for p in names:
        fly_p = sum(r["precursor_counts"].get(p, {}).get("flyers", 0) for r in daily_stats)
        div_p = sum(r["precursor_counts"].get(p, {}).get("divers", 0) for r in daily_stats)
        uni_p = sum(r["precursor_counts"].get(p, {}).get("universe", 0) for r in daily_stats)
        if uni_p == 0:
            continue
        p_given_fly = fly_p / tot_fly
        p_given_uni = uni_p / tot_uni
        if p_given_uni > 0:
            day_diffs, day_log_lifts = [], []
            for r in daily_stats:
                nf, nd = r["flyer_n"], r.get("diver_n", 0)
                if not nf or not nd:
                    continue
                pc = r["precursor_counts"].get(p, {})
                pf, pd_ = pc.get("flyers", 0), pc.get("divers", 0)
                day_diffs.append(pf / nf - pd_ / nd)
                day_log_lifts.append(math.log((pf + 0.5) / (nf + 1.0))
                                     - math.log((pd_ + 0.5) / (nd + 1.0)))
            n_dates = len(day_diffs)
            mean_diff = sum(day_diffs) / n_dates if n_dates else 0.0
            if n_dates >= MIN_DIRECTION_DATES:
                variance = sum((x - mean_diff) ** 2 for x in day_diffs) / (n_dates - 1)
                se = math.sqrt(variance / n_dates)
                direction_t = mean_diff / se if se > 0 else (99.0 if mean_diff > 0 else 0.0)
            else:
                direction_t = 0.0
            directional_lift = math.exp(sum(day_log_lifts) / n_dates) if n_dates else 1.0
            movement_rate = (fly_p + div_p) / (tot_fly + tot_div)
            out[p] = {
                "lift": round(directional_lift, 3),
                "support": fly_p + div_p,
                "flyer_support": fly_p,
                "diver_support": div_p,
                "direction_t": round(direction_t, 3),
                "direction_dates": n_dates,
                "mean_direction_diff_pp": round(100 * mean_diff, 3),
                "flyer_lift": round(p_given_fly / p_given_uni, 3),
                "movement_lift": round(movement_rate / p_given_uni, 3),
            }
    return out


def score_candidates(flags: pd.DataFrame, lifts: dict,
                     prev_flags: pd.DataFrame | None = None) -> pd.DataFrame:
    """Score every symbol by the sum of log-lifts of its active, trusted precursors.

    When `prev_flags` (same shape, ~5 sessions earlier) is given, only symbols with at
    least one NEWLY-activated trusted precursor qualify — walk-forward validation showed
    the unconditioned top-N degenerates into a static extended-momentum basket with zero
    next-day alpha; breakouts follow fresh setups, not chronic strength.
    Returns DataFrame(symbol, score, precursors) sorted desc, top MAX_CANDIDATES."""
    trusted = {p: v["lift"] for p, v in lifts.items()
               if v["lift"] >= MIN_LIFT and v["support"] >= MIN_SUPPORT
               and v.get("direction_t", 0.0) >= MIN_DIRECTION_T and p in flags.columns}
    if not trusted or flags.empty:
        return pd.DataFrame(columns=["symbol", "score", "precursors"])
    weights = {p: math.log(l) for p, l in trusted.items()}
    score = sum(flags[p].astype(float) * w for p, w in weights.items())
    active = flags[list(trusted)].apply(lambda r: ",".join(r.index[r]), axis=1)
    out = pd.DataFrame({"symbol": flags.index, "score": score.round(4), "precursors": active})
    if prev_flags is not None and not prev_flags.empty:
        prev = prev_flags.reindex(index=flags.index, columns=list(trusted)).fillna(False)
        fresh = (flags[list(trusted)] & ~prev.astype(bool)).any(axis=1)
        out = out[fresh.values]
    out = out[out["score"] > 0].sort_values("score", ascending=False).head(MAX_CANDIDATES)
    return out.reset_index(drop=True)


def eligible_candidate_flags(flags: pd.DataFrame, close: pd.DataFrame,
                             volume: pd.DataFrame, asof,
                             active_equities: set[str] | None = None) -> pd.DataFrame:
    """Keep only seasoned, liquid equities using information known by ``asof``."""
    if flags.empty or asof not in close.index:
        return flags.iloc[0:0].copy()
    hist_c = close.loc[:asof]
    hist_v = volume.loc[:asof]
    last = hist_c.ffill().iloc[-1]
    traded_value = hist_c * hist_v
    # Exclude the signal day: a one-day mover-volume spike must not manufacture
    # the liquidity used to call the following session tradeable.
    prior_value = traded_value.iloc[:-1].tail(20)
    adt20 = prior_value.mean()
    observations = prior_value.notna().sum()
    eligible = (last >= MIN_PRICE) & (adt20 >= TRADEABLE_ADT) & (observations >= 20)
    if active_equities is not None:
        eligible &= eligible.index.to_series().isin(active_equities)
    return flags.loc[flags.index.intersection(eligible.index[eligible])]


def summarize_candidate_edge(rows: pd.DataFrame) -> dict:
    """Cost-aware, next-open edge verdict with one independent observation per date."""
    if rows.empty:
        return {"is_edge": False, "n_dates": 0, "reason": "no_resolved_candidates"}
    daily = rows.groupby("signal_date", as_index=False).agg(
        gross_pct=("return_pct", "mean"), excess_pct=("excess_pct", "mean"),
        candidate_n=("symbol", "count"))
    excess = pd.to_numeric(daily["excess_pct"], errors="coerce").dropna()
    gross = pd.to_numeric(daily["gross_pct"], errors="coerce").dropna()
    n = len(excess)
    mean_excess = float(excess.mean()) if n else float("nan")
    net_excess = mean_excess - ROUND_TRIP_COST_PCT if n else float("nan")
    sd = float(excess.std(ddof=1)) if n > 1 else float("nan")
    t_stat = net_excess / (sd / math.sqrt(n)) if n > 1 and sd > 0 else 0.0
    is_edge = bool(n >= MIN_EDGE_DATES and net_excess > 0 and t_stat >= 2.0)
    return {
        "is_edge": is_edge,
        "n_dates": n,
        "n_candidates": int(daily["candidate_n"].sum()),
        "gross_pct": round(float(gross.mean()), 4) if len(gross) else None,
        "excess_pct": round(mean_excess, 4) if n else None,
        "cost_pct": ROUND_TRIP_COST_PCT,
        "net_excess_pct": round(net_excess, 4) if n else None,
        "net_excess_t": round(t_stat, 3),
        "entry": "next_session_open",
        "exit": "next_session_close",
    }


def _candidate_edge_rows(day: str) -> pd.DataFrame:
    cutoff = (pd.Timestamp(day) - pd.Timedelta(days=250)).strftime("%Y-%m-%d")
    rows = read_df("""
        WITH sessions AS (
          SELECT date, LEAD(date) OVER (ORDER BY date) AS next_date
          FROM (SELECT DISTINCT date FROM stock_ohlcv
                WHERE date >= ? AND date <= ? AND COALESCE(is_suspect, 0) = 0) d
        )
        SELECT c.date AS signal_date, c.symbol, c.computed_at, s.next_date,
               100.0 * (o.close / o.open - 1.0) AS return_pct,
               100.0 * ((o.close / o.open) - (n.close / n.open)) AS excess_pct
        FROM high_flyer_candidates c
        JOIN sessions s ON s.date = c.date
        JOIN stock_ohlcv o ON o.symbol = c.symbol AND o.date = s.next_date
                            AND COALESCE(o.is_suspect, 0) = 0
        JOIN stock_ohlcv n ON n.symbol = 'NIFTY50' AND n.date = s.next_date
                            AND COALESCE(n.is_suspect, 0) = 0
        WHERE c.date >= ? AND c.date < ? AND c.method_version = ?
          AND o.open > 0 AND o.close > 0 AND n.open > 0 AND n.close > 0
    """, (cutoff, day, cutoff, day, CANDIDATE_METHOD_VERSION))
    # A list written after the open it is graded at (outage catch-up, --backfill) was never a forecast.
    observed = pd.to_datetime(rows["computed_at"], format="mixed", utc=True, errors="coerce")
    opens = pd.to_datetime(rows["next_date"].map(lambda d: _session_open_utc(str(d)[:10])), utc=True)
    return rows[observed < opens]


# ── I/O + orchestration ──────────────────────────────────────────────────────

def _session_open_utc(day: str) -> pd.Timestamp:
    return (pd.Timestamp(day).tz_localize('Asia/Kolkata') +
            pd.Timedelta(hours=9, minutes=15)).tz_convert('UTC')


def _symbols_observed_before_open(df: pd.DataFrame, cutoff: pd.Timestamp) -> set:
    if df.empty:
        return set()
    # Naive/invalid timestamps do not establish when the system knew the value.
    raw = df['computed_at'].astype('string')
    zoned = raw.str.contains(r'(?:Z|[+-]\d{2}(?::?\d{2})?)$', regex=True, na=False)
    observed = pd.to_datetime(raw.where(zoned), format='mixed', utc=True, errors='coerce')
    return set(df.loc[observed < cutoff, 'symbol'])


def _load_predicted_sets(con, day: str, prev_day: str, prior_class=None) -> dict:
    """Symbols each source had flagged BEFORE the session of `day`."""
    sets = {}
    cutoff = _session_open_utc(day)
    prior = prior_class if prior_class is not None else _load_prior_classification(con, day)
    sets["unified"] = {symbol for symbol, classification in prior.items()
                       if classification in _BUY_CLASSES}
    df = read_df(
        "SELECT DISTINCT symbol FROM unified_signals "
        "WHERE signal_date >= ? AND signal_date < ? AND signal_generated_at < ? AND created_at < ?",
        ((pd.Timestamp(day) - pd.Timedelta(days=5)).strftime("%Y-%m-%d"), day,
         cutoff.isoformat(), cutoff.isoformat()))
    sets["signals"] = set(df["symbol"]) if not df.empty else set()
    df = read_df("SELECT symbol, computed_at FROM early_hours_predictions WHERE date = ?", (day,))
    sets["early_hours"] = _symbols_observed_before_open(df, cutoff)
    df = read_df("SELECT symbol, computed_at FROM high_flyer_candidates WHERE date = ?", (prev_day,))
    sets["candidates"] = _symbols_observed_before_open(df, cutoff)
    return sets


def _load_prior_batch(con, day: str) -> tuple[dict, str | None]:
    """Classifications and identity of the last batch available before the session opens."""
    cutoff = _session_open_utc(day).isoformat()
    df = read_df(
        "SELECT symbol, classification, generated_at FROM unified_recommendations_history WHERE generated_at = "
        "(SELECT MAX(generated_at) FROM unified_recommendations_history "
        "WHERE computed_at <= ? AND generated_at < ?)", (day, cutoff))
    if df.empty:
        return {}, None
    return dict(zip(df["symbol"], df["classification"])), pd.Timestamp(df.iloc[0]["generated_at"]).isoformat()


def _load_prior_classification(con, day: str) -> dict:
    return _load_prior_batch(con, day)[0]


MAX_CATCH_UP = 10


def sessions_to_grade(index, day: str, backfill: int, last_stored: str | None):
    """The sessions one run grades, oldest first: `day`, plus every session since the last stored one, so a lost
    night does not leave a hole. Those have no candidate rows yet, so no list made before an open is rewritten."""
    pos = index.get_loc(day)
    if not backfill and last_stored in index:
        backfill = min(MAX_CATCH_UP, max(0, pos - index.get_loc(last_stored) - 1))
    return index[max(1, pos - backfill): pos + 1]


def run(target_date: str | None = None, backfill: int = 0) -> dict:
    con = connect()
    ensure_schema(con)

    ohlcv = read_df(
        "SELECT symbol, date, open, close, volume FROM stock_ohlcv "
        "WHERE date >= ? AND COALESCE(is_suspect, 0) = 0 ORDER BY date",
        ((pd.Timestamp.today() - pd.Timedelta(days=420)).strftime("%Y-%m-%d"),))
    if ohlcv.empty:
        print("[HFR] No OHLCV data.")
        return {}
    ohlcv["date"] = pd.to_datetime(ohlcv["date"]).dt.strftime("%Y-%m-%d")
    close = ohlcv.pivot_table(index="date", columns="symbol", values="close").sort_index()
    volume = ohlcv.pivot_table(index="date", columns="symbol", values="volume").sort_index()
    # Reindexed onto `close`'s axes so entry_metrics always aligns, even for a symbol/day with
    # no open (a NULL open must read as "not capturable", never as a 0 that divides).
    open_px = ohlcv.pivot_table(index="date", columns="symbol", values="open")         .reindex(index=close.index, columns=close.columns)

    day = target_date or close.index[-1]
    if day not in close.index:
        print(f"[HFR] {day} not in OHLCV.")
        return {}
    day_pos = close.index.get_loc(day)
    if day_pos < 1:
        print("[HFR] Not enough history before target day.")
        return {}

    last_stored = None
    if target_date is None and not backfill:
        row = con.execute(translate("SELECT MAX(date) AS d FROM high_flyer_daily_stats WHERE date < ?"), (day,)).fetchone()
        last_stored = str(row["d"])[:10] if row and row["d"] else None
    days = sessions_to_grade(close.index, day, backfill, last_stored)
    result = {}
    for d in days:
        result = _process_day(con, close, volume, open_px, d, close.index[close.index.get_loc(d) - 1])
    con.close()
    return result


_SELL_CLASSES = {"Sell", "Strong Sell"}
_BUY_CLASSES = {"Buy", "Strong Buy"}


def _entry_row(entry: pd.DataFrame, symbol: str) -> tuple:
    """(open_to_close_pct, adt_20d) for one symbol, NaN -> None. A missing row is not an error:
    entry_metrics covers the whole universe, but a symbol with no open that day has neither."""
    if symbol not in entry.index:
        return (None, None)
    r = entry.loc[symbol]
    return (None if pd.isna(r.open_to_close_pct) else float(r.open_to_close_pct),
            None if pd.isna(r.adt_20d) else float(r.adt_20d))


def _process_day(con, close, volume, open_px, day, prev_day) -> dict:
    # 1. RECALL — today's flyers vs what we had flagged in advance
    flyers = detect_flyers(close, volume, day)
    divers = detect_divers(close, volume, day)
    entry = entry_metrics(close, volume, open_px, day).set_index("symbol")
    prior_class, prior_generated_at = _load_prior_batch(con, day)
    predicted = _load_predicted_sets(con, day, prev_day, prior_class)

    # Precursor flags as of the PREVIOUS session, whole universe
    px_flags = ohlcv_precursor_flags(close, volume, prev_day)
    flags = px_flags.join(ts_precursor_flags(_latest_ts(con, prev_day)), how="left") \
        .fillna(False).astype(bool)

    cur = con.cursor()
    recall_hits = {k: 0 for k in predicted}
    any_hits = 0
    wrong_bearish_miss = 0   # flyer that rallied despite a prior Sell/Strong Sell call
    for r in flyers.itertuples(index=False):
        srcs = [k for k, syms in predicted.items() if r.symbol in syms]
        any_hits += bool(srcs)
        for k in srcs:
            recall_hits[k] += 1
        pc = prior_class.get(r.symbol)
        wrong = bool(pc in _SELL_CLASSES)
        wrong_bearish_miss += wrong
        active = ",".join(flags.columns[flags.loc[r.symbol]]) if r.symbol in flags.index else ""
        cur.execute(translate(
            "INSERT INTO high_flyer_retrospective "
            "(symbol, date, return_pct, volume_ratio, new_52w_high, predicted_by, precursors, "
            "direction, wrong_call, prior_classification, open_to_close_pct, adt_20d) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT (symbol, date) DO UPDATE SET return_pct = excluded.return_pct, "
            "volume_ratio = excluded.volume_ratio, new_52w_high = excluded.new_52w_high, "
            "predicted_by = excluded.predicted_by, precursors = excluded.precursors, "
            "direction = excluded.direction, wrong_call = excluded.wrong_call, "
            "prior_classification = excluded.prior_classification, "
            "open_to_close_pct = excluded.open_to_close_pct, adt_20d = excluded.adt_20d"),
            (r.symbol, day, float(r.return_pct),
             None if pd.isna(r.volume_ratio) else float(r.volume_ratio),
             int(r.new_52w_high), ",".join(srcs), active, "up", int(wrong), pc,
             *_entry_row(entry, r.symbol)))

    # WRONG-DIRECTION (bullish miss): today's divers that were classified Buy/Strong Buy
    # the session before — crashed right after our own bullish call.
    wrong_bullish_miss = 0
    for r in divers.itertuples(index=False):
        pc = prior_class.get(r.symbol)
        wrong = bool(pc in _BUY_CLASSES)
        wrong_bullish_miss += wrong
        active = ",".join(flags.columns[flags.loc[r.symbol]]) if r.symbol in flags.index else ""
        cur.execute(translate(
            "INSERT INTO high_flyer_retrospective "
            "(symbol, date, return_pct, volume_ratio, new_52w_high, predicted_by, precursors, "
            "direction, wrong_call, prior_classification, open_to_close_pct, adt_20d) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT (symbol, date) DO UPDATE SET return_pct = excluded.return_pct, "
            "volume_ratio = excluded.volume_ratio, new_52w_high = excluded.new_52w_high, "
            "predicted_by = excluded.predicted_by, precursors = excluded.precursors, "
            "direction = excluded.direction, wrong_call = excluded.wrong_call, "
            "prior_classification = excluded.prior_classification, "
            "open_to_close_pct = excluded.open_to_close_pct, adt_20d = excluded.adt_20d"),
            (r.symbol, day, float(r.return_pct),
             None if pd.isna(r.volume_ratio) else float(r.volume_ratio),
             int(r.new_52w_high), "", active, "down", int(wrong), pc,
             *_entry_row(entry, r.symbol)))

    n_fly = len(flyers)
    recall = {k: round(v / n_fly, 3) if n_fly else None for k, v in recall_hits.items()}
    recall["any"] = round(any_hits / n_fly, 3) if n_fly else None
    recall["recommendation_basis"] = "pre_open_history_v1"
    recall["recommendation_generated_at"] = prior_generated_at
    # Precision: of everything a source had flagged, how much actually flew — recall
    # alone rewards firehoses (a source flagging 2000 names "catches" most flyers).
    tradeable = set(close.columns[close.loc[:day].iloc[:-1].ffill().iloc[-1] >= MIN_PRICE])
    recall["price_floor_basis"] = PRICE_FLOOR_BASIS
    recall["precision"] = {
        k: round(recall_hits[k] / len(syms & tradeable), 3) if syms & tradeable else None
        for k, syms in predicted.items()
    }
    recall["flagged_n"] = {k: len(syms & tradeable) for k, syms in predicted.items()}
    recall["wrong_bearish_miss"] = wrong_bearish_miss   # flyers we had called Sell/Strong Sell on
    recall["wrong_bullish_miss"] = wrong_bullish_miss   # divers we had called Buy/Strong Buy on
    recall["diver_n"] = len(divers)

    # 2. ATTRIBUTION — per-precursor counts for today, then rolling lift
    fly_syms = set(flyers["symbol"])
    div_syms = set(divers["symbol"])
    fly_flags = flags.loc[flags.index.isin(fly_syms)]
    div_flags = flags.loc[flags.index.isin(div_syms)]
    counts = {p: {"universe": int(flags[p].sum()), "flyers": int(fly_flags[p].sum()),
                  "divers": int(div_flags[p].sum())}
              for p in flags.columns}
    cur.execute(translate(
        "INSERT INTO high_flyer_daily_stats "
        "(date, universe_n, flyer_n, recall_json, precursor_counts_json, diver_n, "
        "diver_precursor_counts_json) VALUES (?,?,?,?,?,?,?) "
        "ON CONFLICT (date) DO UPDATE SET universe_n = excluded.universe_n, "
        "flyer_n = excluded.flyer_n, recall_json = excluded.recall_json, "
        "precursor_counts_json = excluded.precursor_counts_json, diver_n = excluded.diver_n, "
        "diver_precursor_counts_json = excluded.diver_precursor_counts_json"),
        (day, int(len(flags)), n_fly, json.dumps(recall), json.dumps(counts), len(divers),
         json.dumps({p: int(div_flags[p].sum()) for p in flags.columns})))

    stats = read_df(
        "SELECT flyer_n, universe_n, precursor_counts_json, diver_n, "
        "diver_precursor_counts_json FROM high_flyer_daily_stats "
        "WHERE date <= ? ORDER BY date DESC LIMIT ?", (day, LIFT_WINDOW_DAYS,))
    # SKIP rows with no precursor counts rather than coercing them: read_df returns a pandas
    # frame, so a SQL NULL arrives as float NaN and json.loads(NaN) raises TypeError, killing
    # the whole run. Live production has at least one such row (2026-08-11), and it aborted
    # every high_flyer_retrospective run in ml-daily-ops. Skipping is the right call, not
    # defaulting to {} -- an empty counts dict would be indistinguishable from a real day on
    # which no precursor fired, and would silently dilute the lift denominators.
    usable, skipped = [], 0
    for s in stats.itertuples(index=False):
        raw = s.precursor_counts_json
        if not isinstance(raw, str) or not raw.strip():
            skipped += 1
            continue
        counts_row = json.loads(raw)
        # Rows written by the old winner-only learner have no loser-tail counts.  They
        # are excluded from directional learning rather than silently treating zero as
        # evidence; --backfill repopulates them from point-in-time source data.
        if pd.isna(s.diver_n) or not isinstance(s.diver_precursor_counts_json, str):
            skipped += 1
            continue
        diver_counts = json.loads(s.diver_precursor_counts_json)
        for p in counts_row:
            counts_row[p]["divers"] = int(diver_counts.get(p, counts_row[p].get("divers", 0)))
        usable.append({"flyer_n": int(s.flyer_n), "diver_n": int(s.diver_n),
                       "universe_n": int(s.universe_n), "precursor_counts": counts_row})
    if skipped:
        print(f"[HighFlyer] skipped {skipped}/{len(stats)} stat day(s) with no "
              f"precursor_counts_json when computing lifts", file=sys.stderr)
    lifts = compute_lifts(usable)
    cur.execute(translate(
        'INSERT INTO app_settings (key, value) VALUES (?, ?) '
        'ON CONFLICT (key) DO UPDATE SET value = excluded.value'),
        ("high_flyer_precursor_lift", json.dumps({"as_of": day, "lifts": lifts})))

    # 3. SHADOW CANDIDATES — stored and graded daily; API exposure is promotion-gated
    today_flags = ohlcv_precursor_flags(close, volume, day).join(
        ts_precursor_flags(_latest_ts(con, day)), how="left").fillna(False).astype(bool)
    active_equities = set(read_df(
        "SELECT symbol FROM nse_stocks WHERE status = 'ACTIVE' "
        "AND COALESCE(instrument_type, 'equity') = 'equity'"
    )["symbol"])
    today_flags = eligible_candidate_flags(
        today_flags, close, volume, day, active_equities=active_equities)
    pos = close.index.get_loc(day)
    ref_day = close.index[max(0, pos - FRESHNESS_SESSIONS)]
    ref_flags = ohlcv_precursor_flags(close, volume, ref_day).join(
        ts_precursor_flags(_latest_ts(con, ref_day)), how="left").fillna(False).astype(bool)
    ref_flags = ref_flags.reindex(index=today_flags.index).fillna(False).astype(bool)
    cands = score_candidates(today_flags, lifts, prev_flags=ref_flags)
    cur.execute(translate("DELETE FROM high_flyer_candidates WHERE date = ?"), (day,))
    for r in cands.itertuples(index=False):
        cur.execute(translate(
            "INSERT INTO high_flyer_candidates (date, symbol, score, precursors, method_version) "
            "VALUES (?,?,?,?,?) ON CONFLICT (date, symbol) DO UPDATE SET "
            "score = excluded.score, precursors = excluded.precursors, "
            "method_version = excluded.method_version"),
            (day, r.symbol, float(r.score), r.precursors, CANDIDATE_METHOD_VERSION))
    edge = summarize_candidate_edge(_candidate_edge_rows(day))
    edge["as_of"] = day
    cur.execute(translate(
        'INSERT INTO app_settings (key, value) VALUES (?, ?) '
        'ON CONFLICT (key) DO UPDATE SET value = excluded.value'),
        ("high_flyer_candidate_edge", json.dumps(edge)))
    con.commit()

    print(f"[HFR] {day}: {n_fly} flyers, {len(divers)} divers | recall {json.dumps(recall)} | "
          f"wrong-direction: {wrong_bearish_miss} bearish-miss, {wrong_bullish_miss} bullish-miss | "
          f"{len(lifts)} precursor lifts | {len(cands)} shadow candidates | "
          f"edge={'PROVEN' if edge['is_edge'] else 'NOT PROVEN'}")
    if not cands.empty:
        top = ", ".join(f"{r.symbol}({r.score:.2f})" for r in cands.head(10).itertuples(index=False))
        print(f"[HFR] Top candidates: {top}")
    return {"date": day, "flyers": n_fly, "recall": recall, "candidates": len(cands)}


def _pg(con) -> bool:
    from db_compat import use_postgres
    return use_postgres()


def _latest_ts(con, asof: str) -> pd.DataFrame:
    cutoff = (pd.Timestamp(asof) - pd.Timedelta(days=4)).strftime("%Y-%m-%d")
    if _pg(con):
        return read_df(
            "SELECT DISTINCT ON (symbol) symbol, rs_rank_63d, rs_rank_21d, adx, delivery_pct, "
            "calibrated_win_probability, screener_bull_count, eps_beat_last_q, insider_buy_flag "
            "FROM technical_signals WHERE date <= ? AND date >= ? ORDER BY symbol, date DESC",
            (asof, cutoff))
    return _latest_ts_sqlite(asof)


def _latest_ts_sqlite(asof: str) -> pd.DataFrame:
    cutoff = (pd.Timestamp(asof) - pd.Timedelta(days=4)).strftime("%Y-%m-%d")
    return read_df(
        "SELECT t.symbol, t.rs_rank_63d, t.rs_rank_21d, t.adx, t.delivery_pct, "
        "t.calibrated_win_probability, t.screener_bull_count, t.eps_beat_last_q, t.insider_buy_flag "
        "FROM technical_signals t JOIN (SELECT symbol, MAX(date) AS d FROM technical_signals "
        "WHERE date <= ? AND date >= ? GROUP BY symbol) m ON m.symbol = t.symbol AND m.d = t.date",
        (asof, cutoff, ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="High-flyer retrospective + precursor learning")
    parser.add_argument("--date", help="Target session date YYYY-MM-DD (default: latest in OHLCV)")
    parser.add_argument("--backfill", type=int, default=0,
                        help="Also process the N sessions before the target day (bootstraps lift stats)")
    args = parser.parse_args()
    run(target_date=args.date, backfill=args.backfill)
