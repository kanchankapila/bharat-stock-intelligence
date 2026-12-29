#!/usr/bin/env python3
"""
Reconcile stock_ohlcv against the exchange's own bhavcopy
===========================================================
stock_ohlcv's daily EOD row is written by liveStockData.ts's fetchAndPersistOHLCVData()
(the 'refresh-all-daily' BullMQ job, 16:00 IST) from Yahoo Finance's batch quote endpoint.
Live-verified 2026-09-03 (AF-20260903-01): when Yahoo's batch fetch misses more than
MAX_INDIVIDUAL_FALLBACKS symbols in one pass, the per-symbol fallback is skipped entirely
for ALL of them -- RELIANCE, NSE's single most liquid stock, was one of 412/2550 symbols
silently dropped from that day's persisted row, with no error.

nse_bhavcopy_fetcher.py already runs daily (inside ml-daily-ops, after stock-refresh) and
writes nse_universe_history from NSE's own official bhavcopy -- a same-day cross-check
confirmed its O/H/L/C/V values match Yahoo's to the decimal for RELIANCE, and it covers a
BROADER universe (3,300+ symbols/day vs Yahoo's ~2,550). It is the authoritative source for
what actually traded; this script reconciles stock_ohlcv against it every evening, filling
anything Yahoo missed and correcting anything it got wrong (overwrite=True is the default,
matching the same-day case where no split/dividend adjustment gap can yet exist between the
two sources -- see mc_ohlcv_backfill.py's adjustment_basis discontinuity note for why that
caveat does NOT apply here, only to older historical rows). A tracked symbol's row that is
absent from every series of the official file is retained for forensics but quarantined
(is_suspect=1, suspect_reason=GHOST_REASON) when it is malformed (CCAVENUE 2026-10-13: stale
O/L/V stitched to a new-scale close) OR, on a complete file, when the symbol is a real
listing -- then it did not trade and the bar is a forward-filled ghost however normal it looks
(CCAVENUE 2026-10-14). See ghost_bar_symbols(). ohlcv_quality.flag_bad_prints' reset preserves
this reason; scripts/repair/flag_ghost_bars.py applies the same rule to history.

Dual-write validation phase (2026-09-03): this runs ALONGSIDE the existing Yahoo write, not
in place of it -- see AF-20260903-01. Once proven clean over several sessions, Yahoo's own
stock_ohlcv write in liveStockData.ts can be retired and this becomes the sole EOD writer.

Deliberately does NOT touch a day with no bhavcopy rows (holiday, upstream outage) -- see
recurring-bugs.md's "date >= floor THEN ... ELSE NULL erases history" class. A missing
source day is a clean no-op, never a wipe.

Run:
  python reconcile_stock_ohlcv_from_bhavcopy.py                    # latest bhavcopy date
  python reconcile_stock_ohlcv_from_bhavcopy.py --date 2026-09-02  # a specific day
  python reconcile_stock_ohlcv_from_bhavcopy.py --overwrite=false  # fill gaps only, never correct
  python reconcile_stock_ohlcv_from_bhavcopy.py --closing-file     # today's closes from NSE's 16:33 file
"""

import argparse
import csv
import io
import math
import sys
import time
import zipfile
from datetime import date, datetime, timedelta

import requests

from db_compat import connect, ConnWrapper
from nse_symbol_isin_fetcher import UDIFF, _get

GHOST_REASON = 'absent_from_official_bhavcopy'
# A day's official file is complete when it lists at least this many distinct symbols (live:
# ~3,400/day); a partial or staged file proves nothing about absence. Same floor as the
# ohlcv-unflagged-ghost-bar data-quality check.
COMPLETE_FILE_MIN_SYMBOLS = 1500


def file_is_complete(conn: ConnWrapper, trade_date: str) -> bool:
    row = conn.execute("SELECT count(DISTINCT symbol) FROM nse_universe_history WHERE date = ?",
                       (trade_date,)).fetchone()
    return bool(row) and (row[0] or 0) >= COMPLETE_FILE_MIN_SYMBOLS


def ghost_bar_symbols(conn: ConnWrapper, trade_date: str, only: list[str] | None = None) -> list[str]:
    """nse_stocks symbols whose trade_date bar has no official row of ANY series and is not
    already quarantined by this rule.

    The bar must also look broken (shape rule) unless the day's official file is complete and
    the symbol is a real listing (it has an official row on an earlier date). Then absence means
    it did not trade (halt, suspension, record-date freeze), and the bar is a forward-filled
    ghost however normal it looks (CCAVENUE 2026-10-14). The listing test keeps aliases that
    never appear in any file (KOTAK, INDUSIND, JIOFINANCIAL: real prices, 0 bhavcopy rows ever)
    out of the quarantine. `only` limits the search to those symbols.
    """
    ghost = ("o.close <= 0 OR o.low <= 0 OR o.high < o.low OR o.high / NULLIF(o.low, 0) > 3")
    params: list = [trade_date, trade_date]
    if file_is_complete(conn, trade_date):
        ghost += (" OR EXISTS (SELECT 1 FROM nse_universe_history h "
                  "            WHERE h.symbol = o.symbol AND h.date < ?)")
        params.append(trade_date)
    params.append(GHOST_REASON)
    if only:
        params.append(only)
    rows = conn.execute(
        "SELECT o.symbol FROM stock_ohlcv o JOIN nse_stocks m ON m.symbol = o.symbol "
        "WHERE o.date = ? "
        "AND NOT EXISTS (SELECT 1 FROM nse_universe_history n "
        "                WHERE n.date = ? AND n.symbol = o.symbol AND n.close > 0) "
        f"AND ({ghost}) "
        "AND (COALESCE(o.is_suspect, 0) = 0 OR o.suspect_reason IS DISTINCT FROM ?) "
        f"{'AND o.symbol = ANY(?) ' if only else ''}"
        "ORDER BY o.symbol",
        tuple(params)).fetchall()
    return [r[0] for r in rows]


def quarantine(conn: ConnWrapper, trade_date: str, symbols: list[str]) -> int:
    """Flag (never rewrite) one date's bars; the predicate is that date plus the symbol list."""
    if not symbols:
        return 0
    marks = ",".join("?" * len(symbols))
    cur = conn.execute(
        f"UPDATE stock_ohlcv SET is_suspect = 1, suspect_reason = ? "
        f"WHERE date = ? AND symbol IN ({marks})",
        (GHOST_REASON, trade_date, *symbols))
    return max(cur.rowcount, 0)


def reconcile(conn: ConnWrapper, trade_date: str | None = None, overwrite: bool = True) -> dict:
    """Upsert stock_ohlcv for trade_date from nse_universe_history's EQ-series rows,
    scoped to nse_stocks (this platform's canonical ~2,366-name master).

    That scoping is load-bearing, not cosmetic: nse_universe_history's EQ series alone
    (live-checked 2026-09-03, date 2026-09-02) carries 2,646 symbols against stock_ohlcv's
    2,436 -- but 209 of that 210-row gap are ETFs (ABSLBANETF, AONEGOLD, ...) and micro-caps
    outside nse_stocks entirely, which must NOT be silently added to stock_ohlcv's universe.
    Joining against nse_stocks collapses that to exactly 1 real gap for that date (PAYTM) --
    a second, independent confirmation of the RELIANCE-style Yahoo-drop bug (AF-20260903-01),
    not evidence the universe should widen.

    trade_date defaults to MAX(date) in nse_universe_history (the logical write floor --
    never date.today(), see recurring-bugs.md) so this always reconciles whatever
    nse_bhavcopy_fetcher.py most recently wrote, including when NSE's own file was staged/
    late and got walked back to an earlier session.
    """
    if trade_date is None:
        row = conn.execute("SELECT MAX(date) AS d FROM nse_universe_history").fetchone()
        trade_date = dict(row)["d"] if row else None
    if not trade_date:
        return {"trade_date": None, "read": 0, "written": 0, "skipped": "nse_universe_history is empty"}

    src = conn.execute(
        "SELECT n.symbol, n.open, n.high, n.low, n.close, n.volume FROM nse_universe_history n "
        "JOIN nse_stocks m ON m.symbol = n.symbol "
        "WHERE n.date = ? AND n.series = 'EQ' AND n.close IS NOT NULL AND n.close > 0",
        (trade_date,),
    ).fetchall()
    if not src:
        return {"trade_date": trade_date, "read": 0, "written": 0,
                 "skipped": f"no EQ-series bhavcopy rows for {trade_date}"}

    quarantined, held_non_eq = 0, []
    if overwrite:
        # A stock outside EQ on the day (trade-to-trade, surveillance, SME) is corrected only where a bar is
        # already held, so the universe does not widen. Left out before, BE bars kept Yahoo's prices (AF-20261222-70).
        held_non_eq = conn.execute(
            "SELECT DISTINCT ON (n.symbol) n.symbol, n.open, n.high, n.low, n.close, n.volume FROM nse_universe_history n "
            "JOIN nse_stocks m ON m.symbol = n.symbol JOIN stock_ohlcv o ON o.symbol = n.symbol AND o.date = ? "
            "WHERE n.date = ? AND n.series IN ('BE', 'BZ', 'SM', 'ST') AND n.open > 0 AND n.close > 0 "
            "AND NOT EXISTS (SELECT 1 FROM nse_universe_history e WHERE e.date = n.date AND e.symbol = n.symbol "
            "AND e.series = 'EQ' AND e.close > 0) ORDER BY n.symbol, n.series", (trade_date, trade_date)).fetchall()
        quarantined = quarantine(conn, trade_date, ghost_bar_symbols(conn, trade_date))

    conflict = ("DO UPDATE SET open=excluded.open, high=excluded.high, low=excluded.low, "
                "close=excluded.close, volume=excluded.volume, "
                "adjustment_basis=excluded.adjustment_basis, is_suspect=excluded.is_suspect, "
                "suspect_reason=excluded.suspect_reason" if overwrite else "DO NOTHING")
    sql_ohlcv = ("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, "
                 "adjustment_basis, is_suspect, suspect_reason) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (symbol, date) " + conflict)

    # Ensure stock_delivery_volume exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_delivery_volume (
            symbol          TEXT NOT NULL,
            date            TEXT NOT NULL,
            series          TEXT,
            qty_traded      BIGINT,
            deliverable_qty BIGINT,
            delivery_pct    REAL,
            fetched_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sdv_date ON stock_delivery_volume(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sdv_symbol ON stock_delivery_volume(symbol, date DESC)")

    deliv_conflict = ("DO UPDATE SET qty_traded=excluded.qty_traded, "
                      "deliverable_qty=excluded.deliverable_qty, delivery_pct=excluded.delivery_pct, "
                      "fetched_at=CURRENT_TIMESTAMP" if overwrite else "DO NOTHING")
    sql_deliv = ("INSERT INTO stock_delivery_volume (symbol, date, series, qty_traded, deliverable_qty, delivery_pct, fetched_at) "
                 "VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP) ON CONFLICT (symbol, date) " + deliv_conflict)

    src_full = conn.execute(
        "SELECT n.symbol, n.open, n.high, n.low, n.close, n.volume, n.series, n.deliv_qty, n.deliv_pct "
        "FROM nse_universe_history n "
        "JOIN nse_stocks m ON m.symbol = n.symbol "
        "WHERE n.date = ? AND n.series = 'EQ' AND n.close IS NOT NULL AND n.close > 0",
        (trade_date,),
    ).fetchall()

    ohlcv_batch = []
    deliv_batch = []
    for r in src_full:
        r = dict(r)
        ohlcv_batch.append((r["symbol"], trade_date, r["open"], r["high"], r["low"],
                            r["close"], r["volume"], "nse_bhavcopy_raw", 0, None))
        if r.get("deliv_pct") is not None:
            deliv_batch.append((r["symbol"], trade_date, r.get("series", "EQ"),
                                r.get("volume"), r.get("deliv_qty"), r.get("deliv_pct")))

    eq_written = len(ohlcv_batch)
    ohlcv_batch += [(r[0], trade_date, *tuple(r)[1:], "nse_bhavcopy_raw", 0, None) for r in held_non_eq]

    if hasattr(conn, "executemany"):
        conn.executemany(sql_ohlcv, ohlcv_batch)
        if deliv_batch:
            conn.executemany(sql_deliv, deliv_batch)
    else:
        for item in ohlcv_batch:
            conn.execute(sql_ohlcv, item)
        for item in deliv_batch:
            conn.execute(sql_deliv, item)
    conn.commit()

    # Backfill technical_signals.delivery_pct where null for this session
    tech_filled = 0
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE technical_signals
            SET delivery_pct = (
                SELECT delivery_pct FROM stock_delivery_volume
                WHERE symbol = technical_signals.symbol AND date = ?
                LIMIT 1
            )
            WHERE date = ? AND delivery_pct IS NULL
        """, (trade_date, trade_date))
        tech_filled = cur.rowcount
        conn.commit()
    except Exception as te:
        print(f"[RECONCILE] technical_signals delivery_pct backfill skipped: {te}", file=sys.stderr)

    return {
        "trade_date": trade_date,
        "read": len(src_full),
        "written": eq_written,
        "corrected_non_eq": len(held_non_eq),
        "quarantined": quarantined,
        "quality": {trade_date: quarantined},
        "deliv_written": len(deliv_batch),
        "tech_filled": max(tech_filled, 0),
    }



# AF-20261228-09. NSE publishes its closing-price file at 16:33 IST (8 of 8 sessions measured); its prices and volumes equal
# those of the evening file read above, which adds delivery. Without it, 16:33 to 19:30 ran on a vendor quote.
CLOSING_FILE_DUE = (16, 33)
CLOSING_FILE_TRIES = 10


def parse_closing_file(text: str, day: date) -> list:
    """[(symbol, series, open, high, low, close, volume)]; empty for a short file or one dated another day."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if r["TradDt"].strip() != day.isoformat():
            return []
        if r["SctySrs"].strip() in ("EQ", "BE", "BZ", "SM", "ST") and float(r["ClsPric"] or 0) > 0:
            out.append((r["TckrSymb"].strip().upper(), r["SctySrs"].strip(), *(float(r[k]) for k in ("OpnPric", "HghPric", "LwPric", "ClsPric")),
                        int(float(r["TtlTradgVol"] or 0))))
    return out if len({r[0] for r in out}) >= COMPLETE_FILE_MIN_SYMBOLS else []


def wait_for_closing_file(now: datetime, fetch=None, sleep=time.sleep):
    """Rows of today's file, 'not due' before it is published (a catch-up run in the morning), None if it never came."""
    if (now.hour, now.minute) < CLOSING_FILE_DUE:
        return "not due"
    fetch = fetch or (lambda d: _get(UDIFF.format(ymd=d.strftime("%Y%m%d"))))
    for n in range(CLOSING_FILE_TRIES):
        try:
            text = fetch(now.date())
            rows = parse_closing_file(text, now.date()) if text else []
        except (requests.RequestException, zipfile.BadZipFile) as e:
            print(f"[CLOSING FILE] try {n + 1}: {type(e).__name__}", file=sys.stderr)
            rows = []
        if rows:
            return rows
        if n < CLOSING_FILE_TRIES - 1:
            sleep(60)
    return None


def apply_closing_file(conn: ConnWrapper, day: date, rows: list) -> dict:
    """Same scope as reconcile(): EQ for every stock in nse_stocks, other series only where a bar is already held."""
    master = {r[0] for r in conn.execute("SELECT symbol FROM nse_stocks").fetchall()}
    held = {r[0]: r[1] for r in conn.execute("SELECT symbol, close FROM stock_ohlcv WHERE date = ?", (day,)).fetchall()}
    eq = {r[0] for r in rows if r[1] == "EQ"}
    keep = [r for r in rows if r[0] in master and (r[1] == "EQ" or (r[0] in held and r[0] not in eq and r[2] > 0))]
    conn.executemany(
        "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, adjustment_basis, is_suspect, suspect_reason) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 'nse_bhavcopy_raw', 0, NULL) ON CONFLICT (symbol, date) DO UPDATE SET open=excluded.open, "
        "high=excluded.high, low=excluded.low, close=excluded.close, volume=excluded.volume, adjustment_basis=excluded.adjustment_basis, "
        "is_suspect=0, suspect_reason=NULL", [(r[0], day, *r[2:]) for r in keep])
    conn.commit()
    changed = sum(1 for r in keep if held.get(r[0]) and abs(r[5] / held[r[0]] - 1) > 0.0005)
    return {"written": len(keep), "added": sum(1 for r in keep if r[0] not in held), "changed": changed}


GAP_LOOKBACK_DAYS = 400     # over a year of sessions: what every long rolling feature reads
GAP_BASIS_TOL = 0.005

_GAPS_SQL = """
    WITH raw AS (
        SELECT DISTINCT ON (u.symbol, u.date) u.symbol, u.date, u.open, u.high, u.low, u.close, u.volume
          FROM nse_universe_history u JOIN nse_stocks m ON m.symbol = u.symbol
         WHERE u.date >= CAST(? AS DATE) AND u.series IN ('EQ', 'BE') AND u.close > 0
         ORDER BY u.symbol, u.date, u.series DESC),          -- EQ before BE
    j AS (
        SELECT r.*, o.symbol IS NOT NULL AS held,
               CASE WHEN o.close > 0 AND COALESCE(o.is_suspect, 0) = 0 THEN o.close / r.close END AS k
          FROM raw r LEFT JOIN stock_ohlcv o
            ON o.symbol = r.symbol AND o.date = r.date AND o.date >= CAST(? AS DATE)),
    g AS (
        SELECT j.*, COUNT(k) OVER (PARTITION BY symbol ORDER BY date) AS before,
               COUNT(k) OVER (PARTITION BY symbol ORDER BY date DESC) AS after
          FROM j)
    SELECT symbol, date, open, high, low, close, volume,
           MAX(k) OVER (PARTITION BY symbol, before) AS k_prev,
           MAX(k) OVER (PARTITION BY symbol, after) AS k_next,
           MAX(date) FILTER (WHERE k IS NOT NULL) OVER (PARTITION BY symbol, before) AS d_prev,
           MAX(date) FILTER (WHERE k IS NOT NULL) OVER (PARTITION BY symbol, after) AS d_next, held
      FROM g
"""


def fill_gaps(conn: ConnWrapper, days: int = GAP_LOOKBACK_DAYS) -> dict:
    """Insert the sessions the exchange file has and stock_ohlcv lacks (AF-20261220-06).

    reconcile() covers one date, so a name admitted or fetched late kept a hole behind it. Never touches a stored
    bar. stock_ohlcv is split-adjusted and the file is raw: the factor is the stored/raw close ratio of the next
    stored session times any split between the two (CORDELIA split 1:10 inside its gap). A gap the stored session
    before it contradicts is reported, not guessed."""
    last = conn.execute("SELECT MAX(date) FROM nse_universe_history").fetchone()[0]
    if not last:
        return {"filled": 0, "symbols": 0, "ambiguous": 0}
    since = date.fromisoformat(str(last)[:10]) - timedelta(days=days)
    splits = {}
    for sym, ex, factor in conn.execute("SELECT symbol, ex_date, factor FROM ohlcv_adjustment_factors "
                                        "WHERE ex_date >= ? AND factor > 0", (str(since),)).fetchall():
        splits.setdefault(sym, []).append((str(ex)[:10], factor))

    def between(sym, after, upto):
        return math.prod(f for ex, f in splits.get(sym, ()) if str(after)[:10] < ex <= str(upto)[:10])

    rows, ambiguous = [], 0
    for sym, d, o, h, lo, c, vol, k_prev, k_next, d_prev, d_next, held in conn.execute(
            f"SELECT * FROM ({_GAPS_SQL}) x WHERE NOT held", (since, since)).fetchall():
        k = k_next * between(sym, d, d_next) if k_next else k_prev / between(sym, d_prev, d) if k_prev else None
        if k is None or (k_prev and k_next
                         and abs(k_next * between(sym, d_prev, d_next) / k_prev - 1) > GAP_BASIS_TOL):
            ambiguous += 1
            continue
        raw_basis = abs(k - 1) <= GAP_BASIS_TOL
        if raw_basis:
            k = 1.0
        rows.append((sym, d, *(round(v * k, 4) if v else None for v in (o, h, lo, c)),
                     round((vol or 0) / k), "nse_bhavcopy_raw" if raw_basis else "split_only"))
    if rows:
        conn.executemany("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, adjustment_basis, "
                         "is_suspect) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0) ON CONFLICT (symbol, date) DO NOTHING", rows)
        conn.commit()
    return {"filled": len(rows), "symbols": len({r[0] for r in rows}), "ambiguous": ambiguous}


_RENAMES_SQL = """
    WITH traded AS (SELECT symbol, MIN(date) AS first, MAX(date) AS last FROM nse_universe_history
                     WHERE close > 0 AND symbol IN (SELECT symbol FROM nse_stocks) GROUP BY symbol)
    SELECT n.symbol, o.symbol, CAST(tn.first AS TEXT), CAST(o_.last AS TEXT)
      FROM nse_stocks n
      JOIN nse_stocks o ON o.isin = n.isin AND o.symbol <> n.symbol AND o.status <> 'ACTIVE'
      JOIN traded tn ON tn.symbol = n.symbol JOIN traded o_ ON o_.symbol = o.symbol
     WHERE n.status = 'ACTIVE' AND n.isin <> '' AND o_.last < tn.first
     ORDER BY 1, 4 DESC
"""


def fill_renamed_history(conn: ConnWrapper) -> dict:
    """Give a renamed stock the bars it traded under its old symbol (AF-20261222-05). KRISHNAGVK kept 3 bars while
    1,476 stayed under TAJGVK, so nothing that reads a long history could score it.

    Same ISIN only, only dates before the new symbol's first trade, and never over a stored bar. Both histories must
    be on one price scale: equal stored/raw close ratios on either side of the rename, and agreeing where they
    overlap. Otherwise the stock is reported and left alone. The old symbol's split records come along, so the bars
    are not adjusted for them a second time."""
    filled, done, skipped = 0, [], []
    for new, old, first, last in conn.execute(_RENAMES_SQL).fetchall():
        def ratio(sym, day):
            r = conn.execute("SELECT o.close / u.close FROM stock_ohlcv o JOIN nse_universe_history u ON u.symbol = o.symbol AND u.date = o.date "
                             "WHERE o.symbol = ? AND o.date = CAST(? AS DATE) AND u.close > 0 AND COALESCE(o.is_suspect, 0) = 0 LIMIT 1", (sym, day)).fetchone()
            return float(r[0]) if r and r[0] else None
        missing = conn.execute("SELECT COUNT(*) FROM stock_ohlcv o WHERE o.symbol = ? AND o.date < CAST(? AS DATE) AND o.close > 0 AND COALESCE(o.is_suspect, 0) = 0 "
                               "AND NOT EXISTS (SELECT 1 FROM stock_ohlcv x WHERE x.symbol = ? AND x.date = o.date)", (old, first, new)).fetchone()[0]
        if not missing:
            continue
        k_old, k_new = ratio(old, last), ratio(new, first)
        overlap = conn.execute("SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY a.close / b.close) FROM stock_ohlcv a JOIN stock_ohlcv b ON b.symbol = ? AND b.date = a.date "
                               "WHERE a.symbol = ? AND a.date < CAST(? AS DATE) AND a.close > 0 AND b.close > 0", (new, old, first)).fetchone()[0]
        if not k_old or not k_new or abs(k_old / k_new - 1) > GAP_BASIS_TOL or (overlap and abs(float(overlap) - 1) > GAP_BASIS_TOL):
            skipped.append(new)
            continue
        filled += conn.execute(
            "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect, adjustment_basis) "
            "SELECT ?, date, open, high, low, close, volume, 0, adjustment_basis FROM stock_ohlcv "
            "WHERE symbol = ? AND date < CAST(? AS DATE) AND close > 0 AND COALESCE(is_suspect, 0) = 0 "
            "ON CONFLICT (symbol, date) DO NOTHING", (new, old, first)).rowcount
        conn.execute("INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor, source) "
                     "SELECT ?, ex_date, factor, ? FROM ohlcv_adjustment_factors WHERE symbol = ? AND CAST(ex_date AS DATE) < CAST(? AS DATE) "
                     "ON CONFLICT (symbol, ex_date) DO NOTHING", (new, f"copied_from_{old}_rename", old, first))
        done.append(new)
    conn.commit()
    return {"filled": filled, "symbols": done, "skipped": skipped}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--overwrite", default="true")
    ap.add_argument("--closing-file", action="store_true")
    args = ap.parse_args()
    if args.closing_file:
        now = datetime.now()
        rows = wait_for_closing_file(now)
        if not isinstance(rows, list):
            print(f"[CLOSING FILE] {'not published yet, nothing to do' if rows else 'NSE did not publish it in time; the evening run corrects the closes'}")
            return 0 if rows else 1
        conn = connect()
        try:
            r = apply_closing_file(conn, now.date(), rows)
        finally:
            conn.close()
        print(f"[CLOSING FILE] {now.date()}: {r['written']} stock closes from NSE, {r['added']} were missing, "
              f"{r['changed']} differed from the stored close by more than 0.05%")
        return 0
    overwrite = args.overwrite.strip().lower() not in ("false", "0", "no")

    conn = connect()
    try:
        result = reconcile(conn, trade_date=args.date, overwrite=overwrite)
        if not args.date:
            gaps = fill_gaps(conn)
            print(f"[RECONCILE] gaps: filled {gaps['filled']} missing session(s) for {gaps['symbols']} stocks, "
                  f"{gaps['ambiguous']} left alone (no basis to adjust them by)")
            renamed = fill_renamed_history(conn)
            print(f"[RECONCILE] renames: copied {renamed['filled']} earlier bar(s) to {', '.join(renamed['symbols']) or 'no stock'}"
                  + (f"; left alone, price scales differ: {', '.join(renamed['skipped'])}" if renamed['skipped'] else ''))
    finally:
        conn.close()

    if result.get("skipped"):
        print(f"[RECONCILE] {result['skipped']}")
        return 0
    print(f"[RECONCILE] {result['trade_date']}: {result['written']}/{result['read']} "
          f"stock_ohlcv rows, {result.get('corrected_non_eq', 0)} held non-EQ bars and {result.get('deliv_written', 0)} delivery rows reconciled against nse_universe_history "
          f"({'overwrite' if overwrite else 'fill-only'}), quarantined {result.get('quarantined', 0)} "
          f"unverified rows, filled {result.get('tech_filled', 0)} technical_signals.delivery_pct")
    for d, n in result.get("quality", {}).items():
        print(f"[RECONCILE][quality] {d}: {n} bar(s) absent from the official bhavcopy quarantined "
              f"({GHOST_REASON})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

