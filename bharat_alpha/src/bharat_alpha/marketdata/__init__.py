"""Adjusted, quality-flagged price panels.

Corporate-action adjustment is derived from the exchange's own data: on an ex-date NSE
publishes PREV_CLOSE already adjusted, so factor_d = prev_close_d / close_{previous session
the instrument traded}. That catches splits, bonuses, rights and any other base-price
adjustment NSE made. Some bhavcopies keep PREV_CLOSE unadjusted on a bonus ex-date (live
2026-10-09: AISL, MOLDTECH, MOLDTKPAC); for those, an official NSE ratio is accepted only
when the observed raw close gap corroborates it.

Suspect bars are FLAGGED, never deleted, and excluded from the tradeable universe on that
date (legacy: one +127,900% RELIANCE bar produced an 850%-annualised phantom edge).
"""
from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
import psycopg

from bharat_alpha.db import read_df, upsert

ADJ_REL_TOL = 0.002          # ignore prev_close/close drift under 0.2% (tick rounding)
ADJ_ABS_TOL = 0.051          # … or under ~one old tick
MAX_ABS_DAILY_MOVE = 0.60    # |adjusted close/prev_close - 1| above this is physically implausible for NSE cash
EVENT_GAP_REL_TOL = 0.20     # allows an ordinary ex-date market move around the official factor
# A date on which more than this share of names "imply" a corporate action is a date whose previous
# session we lack (live 2026-12-03: 4-91% on such dates, under 1% on every other).
MISSING_SESSION_SHARE = 0.02
MISSING_SESSION_MIN_NAMES = 10   # keeps a tiny universe's two real actions from reading as a gap

log = logging.getLogger(__name__)

# The exchange's declared ratio per ex-date. A split and a bonus on one day move the price by their product
# (BOSCHLTD 2026-12-23: 0.2 x 0.25), so neither ratio may be compared with the price on its own.
DECLARED_FACTORS = """(
    SELECT instrument_id, event_date, EXP(SUM(LN((detail->>'expected_factor')::float8))) AS factor,
           STRING_AGG(event_type, '+' ORDER BY event_type) AS event_type
      FROM alpha.corporate_event
     WHERE source = 'nse_pr_bc' AND (detail->>'expected_factor')::float8 > 0
     GROUP BY 1, 2)"""


def derive_adjustments(conn: psycopg.Connection, start: dt.date | None = None) -> int:
    q = """
    WITH cal AS (
      SELECT trade_date, LAG(trade_date) OVER (ORDER BY trade_date) AS prior_session FROM alpha.trading_day
    ), b AS (
      -- Only the bar of the IMMEDIATELY preceding session can anchor an inference, and only if it is
      -- itself trustworthy: against an older close (a bad print, or a bar this store lacks while NSE's
      -- PREV_CLOSE saw the trade) the gap is an ordinary price move, not a corporate action.
      SELECT instrument_id, trade_date, close, prev_close, is_suspect, LAG(trade_date) OVER w AS last_date,
             LAG(close) OVER w AS last_close, LAG(is_suspect) OVER w AS last_suspect
      FROM alpha.daily_bar
      WINDOW w AS (PARTITION BY instrument_id ORDER BY trade_date)
    ), c AS (
      SELECT instrument_id, trade_date, close, prev_close, last_close, last_date,
             (prev_close IS NOT NULL AND prev_close > 0 AND ABS(prev_close - last_close) > %(abs)s
              AND ABS(prev_close / last_close - 1) > %(rel)s) AS implies
      FROM b
      WHERE NOT last_suspect AND NOT is_suspect AND last_close IS NOT NULL AND last_close > 0
        AND (%(start)s::date IS NULL OR trade_date >= %(start)s::date)
    ), d AS (
      SELECT c.*, COUNT(*) FILTER (WHERE implies) OVER p AS n_implied, COUNT(*) OVER p AS n_bars
      FROM c WINDOW p AS (PARTITION BY trade_date)
    )
    SELECT d.instrument_id, d.trade_date, d.prev_close, d.last_close, d.n_implied, d.n_bars
      FROM d JOIN cal ON cal.trade_date = d.trade_date
     WHERE d.implies AND d.last_date = cal.prior_session
       -- a real action puts the ex-date close on the new basis; a large PREV_CLOSE gap the close ignores
       -- is an exchange typo (TVVISION 2023-10-12: 4.00, 4.05, PREV_CLOSE 2.55)
       AND (ABS(d.prev_close / d.last_close - 1) <= %(tol)s
            OR ABS(d.close / d.prev_close - 1) < ABS(d.close / d.last_close - 1))
    """
    df = read_df(conn, q, {"abs": ADJ_ABS_TOL, "rel": ADJ_REL_TOL, "tol": EVENT_GAP_REL_TOL, "start": start})
    missing = (df.n_implied >= MISSING_SESSION_MIN_NAMES) & (df.n_implied > MISSING_SESSION_SHARE * df.n_bars)
    if missing.any():
        log.warning("derive_adjustments: %s look like the session before them is missing or partial (a real "
                    "ex-date touches ~1%% of names); nothing inferred for those dates",
                    ", ".join(f"{d} ({n}/{b})" for d, n, b in
                              df[missing][["trade_date", "n_implied", "n_bars"]].drop_duplicates().itertuples(index=False)))
    df = df[~missing]
    rows = [{"instrument_id": int(r.instrument_id), "ex_date": r.trade_date,
             "factor": float(r.prev_close / r.last_close), "source": "nse_prev_close"}
            for r in df.itertuples()]
    # This source is a full recomputation over the window: a row today's bars no longer support (a
    # missing session since stored, a bar since flagged) must go, or it applies its move twice.
    with conn.cursor() as cur:
        cur.execute("""
            DELETE FROM alpha.adjustment a
             WHERE a.source = 'nse_prev_close' AND (%(start)s::date IS NULL OR a.ex_date >= %(start)s::date)
               AND NOT EXISTS (SELECT 1 FROM unnest(%(ids)s::bigint[], %(days)s::date[]) k(i, d)
                                WHERE k.i = a.instrument_id AND k.d = a.ex_date)""",
                    {"start": start, "ids": [r["instrument_id"] for r in rows], "days": [r["ex_date"] for r in rows]})
        if cur.rowcount:
            log.warning("derive_adjustments: removed %d nse_prev_close row(s) the bars no longer support", cur.rowcount)
    written = upsert(conn, "alpha.adjustment", rows, key=("instrument_id", "ex_date"))

    # NSE occasionally leaves PREV_CLOSE on the old share basis even though the ex-date OHLC
    # is on the new basis. Do not trust the announcement alone: require a non-suspect ex-date
    # bar whose raw close/previous-close gap agrees with the official unambiguous split/bonus
    # factor. This preserves the negative case where a declared action did not affect prices.
    event_df = read_df(conn, f"""
        SELECT e.instrument_id, e.event_date, e.factor
          FROM {DECLARED_FACTORS} e
          JOIN alpha.daily_bar b
            ON b.instrument_id = e.instrument_id AND b.trade_date = e.event_date
          JOIN LATERAL (
            SELECT p.close, p.is_suspect
              FROM alpha.daily_bar p
             WHERE p.instrument_id = e.instrument_id AND p.trade_date < e.event_date
             ORDER BY p.trade_date DESC LIMIT 1
          ) prev ON true
         WHERE (%(start)s::date IS NULL OR e.event_date >= %(start)s::date)
           AND NOT b.is_suspect AND NOT prev.is_suspect
           AND b.close > 0 AND prev.close > 0
           AND ABS((b.close / prev.close) / e.factor - 1) <= %(tol)s
           AND NOT EXISTS (
             SELECT 1 FROM alpha.adjustment a
              WHERE a.instrument_id = e.instrument_id AND a.ex_date = e.event_date
           )
    """, {"start": start, "tol": EVENT_GAP_REL_TOL})
    event_rows = [{"instrument_id": int(r.instrument_id), "ex_date": r.event_date,
                   "factor": float(r.factor), "source": "nse_pr_bc_observed_gap"}
                  for r in event_df.itertuples()]
    written += upsert(conn, "alpha.adjustment", event_rows,
                      key=("instrument_id", "ex_date"), update=())

    # A declared demerger has no ratio; NSE's special pre-open sets the ex-date open, so open / last close
    # is the factor (bharat_intel's declared seam gives the same values: VERANDA 0.1335, BHAGYANGR 0.0858).
    demerger_df = read_df(conn, """
        SELECT e.instrument_id, e.event_date, b.open / prev.close AS factor
          FROM alpha.corporate_event e
          JOIN alpha.daily_bar b ON b.instrument_id = e.instrument_id AND b.trade_date = e.event_date
          JOIN LATERAL (
            SELECT p.close, p.is_suspect FROM alpha.daily_bar p
             WHERE p.instrument_id = e.instrument_id AND p.trade_date < e.event_date
             ORDER BY p.trade_date DESC LIMIT 1
          ) prev ON true
         WHERE e.source = 'nse_pr_bc' AND e.event_type = 'demerger'
           AND (%(start)s::date IS NULL OR e.event_date >= %(start)s::date)
           AND NOT b.is_suspect AND NOT prev.is_suspect AND b.open > 0 AND prev.close > 0
           AND b.open / prev.close < 1 - %(rel)s
           AND NOT EXISTS (SELECT 1 FROM alpha.adjustment a
                            WHERE a.instrument_id = e.instrument_id AND a.ex_date = e.event_date)
    """, {"start": start, "rel": ADJ_REL_TOL})
    written += upsert(conn, "alpha.adjustment",
                      [{"instrument_id": int(r.instrument_id), "ex_date": r.event_date, "factor": float(r.factor),
                        "source": "nse_pr_bc_demerger_open"} for r in demerger_df.itertuples()],
                      key=("instrument_id", "ex_date"), update=())
    return written


def flag_suspect_bars(conn: psycopg.Connection, start: dt.date | None = None) -> int:
    """Re-evaluates the flag on every bar from `start` (idempotent; clears stale flags too)."""
    q = f"""
    UPDATE alpha.daily_bar b SET is_suspect = s.bad, suspect_reason = s.reason
    FROM (
      SELECT instrument_id, trade_date,
        (reason IS NOT NULL) AS bad, reason
      FROM (
        SELECT instrument_id, trade_date,
          CASE
            WHEN close IS NULL OR close <= 0 OR open IS NULL OR open <= 0 THEN 'nonpositive_or_missing_price'
            WHEN high < low THEN 'high_below_low'
            WHEN close > high * 1.0005 OR close < low * 0.9995 THEN 'close_outside_range'
            WHEN open > high * 1.0005 OR open < low * 0.9995 THEN 'open_outside_range'
            -- A split NSE left on the old PREV_CLOSE basis is not implausible when the exchange's own
            -- PR file declares a ratio the move matches, nor is a declared demerger's ex-date; flagged,
            -- neither could ever corroborate its own action.
            WHEN prev_close > 0 AND ABS(close / prev_close - 1) > %(mx)s AND NOT EXISTS (
                   SELECT 1 FROM alpha.corporate_event e
                    WHERE e.source = 'nse_pr_bc' AND e.instrument_id = bar.instrument_id
                      AND e.event_date = bar.trade_date AND e.event_type = 'demerger'
                 ) AND NOT EXISTS (
                   SELECT 1 FROM {DECLARED_FACTORS} e
                    WHERE e.instrument_id = bar.instrument_id AND e.event_date = bar.trade_date
                      AND ABS((bar.close / bar.prev_close) / e.factor - 1) <= %(tol)s
                 ) THEN 'implausible_move'
            ELSE NULL
          END AS reason
        FROM alpha.daily_bar bar
        WHERE (%(start)s::date IS NULL OR trade_date >= %(start)s::date)
      ) x
    ) s
    WHERE b.instrument_id = s.instrument_id AND b.trade_date = s.trade_date
      AND (b.is_suspect IS DISTINCT FROM s.bad OR b.suspect_reason IS DISTINCT FROM s.reason)
    """
    with conn.cursor() as cur:
        cur.execute(q, {"mx": MAX_ABS_DAILY_MOVE, "tol": EVENT_GAP_REL_TOL, "start": start})
        return cur.rowcount


@dataclass
class Panel:
    """Wide (date x instrument) frames on the exchange's trading calendar. Prices are
    back-adjusted; NaN where the instrument did not trade or the bar is suspect."""
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    raw_close: pd.DataFrame     # unadjusted, for price-level filters (₹ floor)
    vwap: pd.DataFrame
    volume: pd.DataFrame
    turnover: pd.DataFrame
    deliv_pct: pd.DataFrame
    traded: pd.DataFrame        # bool: a (non-suspect) bar exists
    series: pd.DataFrame        # object: exchange series code
    funds: frozenset = frozenset()   # instrument ids carrying a fund (INF) ISIN: ETFs, never in the universe

    @property
    def dates(self) -> pd.DatetimeIndex:
        return self.close.index


def load_panel(conn: psycopg.Connection, start: dt.date, end: dt.date) -> Panel:
    days = read_df(conn, "SELECT trade_date FROM alpha.trading_day WHERE trade_date BETWEEN %s AND %s ORDER BY 1",
                   (start, end))
    idx = pd.DatetimeIndex(pd.to_datetime(days["trade_date"]), name="date")
    bars = read_df(conn, """
        SELECT instrument_id, trade_date, series, open, high, low, close, vwap, volume, turnover_inr, deliv_pct,
               is_suspect
        FROM alpha.daily_bar WHERE trade_date BETWEEN %s AND %s""", (start, end))
    adj = read_df(conn, "SELECT instrument_id, ex_date, factor FROM alpha.adjustment WHERE ex_date > %s", (start,))
    if bars.empty:
        raise ValueError(f"no bars between {start} and {end}")
    bars["trade_date"] = pd.to_datetime(bars["trade_date"])
    # Back-adjustment multiplier for bar t = product of factors with ex_date > t (and <= end,
    # so a panel ending at `end` never uses an adjustment that was unknowable at `end`).
    mult = pd.Series(1.0, index=bars.index)
    if not adj.empty:
        adj["ex_date"] = pd.to_datetime(adj["ex_date"])
        adj = adj[adj["ex_date"] <= pd.Timestamp(end)]
        for iid, g in adj.groupby("instrument_id"):
            m = bars["instrument_id"] == iid
            if not m.any():
                continue
            td = bars.loc[m, "trade_date"].to_numpy()
            ex = g["ex_date"].to_numpy()
            f = g["factor"].to_numpy()
            # for each bar, multiply factors whose ex_date is after the bar date
            mult.loc[m] = [float(np.prod(f[ex > t])) for t in td]
    good = ~bars["is_suspect"].astype(bool)

    def wide(col: str, adjust: bool = False, only_good: bool = True) -> pd.DataFrame:
        v = bars[col].astype(float) * (mult if adjust else 1.0)
        if only_good:
            v = v.where(good)
        w = pd.DataFrame({"d": bars["trade_date"], "i": bars["instrument_id"], "v": v}).pivot(index="d", columns="i", values="v")
        return w.reindex(idx)

    vol_adj = bars["volume"].astype(float) / mult     # share counts scale inversely to price
    volume = pd.DataFrame({"d": bars["trade_date"], "i": bars["instrument_id"], "v": vol_adj.where(good)}).pivot(
        index="d", columns="i", values="v").reindex(idx)
    series = bars.pivot(index="trade_date", columns="instrument_id", values="series").reindex(idx)
    traded = wide("close").notna()
    funds = frozenset(int(i) for i in read_df(conn, "SELECT instrument_id FROM alpha.instrument WHERE left(isin, 3) = 'INF'").instrument_id)
    return Panel(
        open=wide("open", True), high=wide("high", True), low=wide("low", True), close=wide("close", True),
        raw_close=wide("close"), vwap=wide("vwap", True), volume=volume, turnover=wide("turnover_inr"), deliv_pct=wide("deliv_pct"),
        traded=traded, series=series, funds=funds,
    )
