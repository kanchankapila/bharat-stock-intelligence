"""One-off bootstrap from the legacy `bharat_intel` database.

The legacy platform already holds NSE bhavcopies back to 2021 (`nse_universe_history`, the
same exchange file parsed by the same rules) and FII/DII history (`fii_dii_flow`). Importing
them through this system's own writers means day one starts with ~5 years of survivorship-free
history instead of an empty table. These are not live connectors, so they are deliberately
absent from ingest.registry (and therefore from freshness monitoring).
"""
from __future__ import annotations

import datetime as dt

import psycopg

from bharat_alpha.db import upsert
from bharat_alpha.ingest.base import Connector, Health, run_connector
from bharat_alpha.ingest.sources.nse_bhavcopy import EQUITY_SERIES, write_bars
from bharat_alpha.timeutil import eod_knowable_at

_COLS = ("symbol", "series", "prev_close", "open", "high", "low", "close", "avg_price", "volume",
         "turnover_lacs", "num_trades", "deliv_qty", "deliv_pct")


class LegacyBhavcopy(Connector):
    name = "legacy_bhavcopy"
    description = "Import of legacy nse_universe_history (same NSE file, parsed by legacy)"
    health = Health(table="alpha.daily_bar", date_column="trade_date", scope_sql="source = 'legacy_bhavcopy'")

    def __init__(self, legacy: psycopg.Connection):
        self.legacy = legacy

    def fetch(self, client, on: dt.date) -> list[tuple]:
        with self.legacy.cursor() as cur:
            cur.execute(f"SELECT {', '.join(_COLS)} FROM public.nse_universe_history WHERE date = %s",
                        (on.isoformat(),))
            return cur.fetchall()

    def parse(self, raw: list[tuple], on: dt.date) -> list[dict]:
        out = []
        for t in raw:
            r = dict(zip(_COLS, t))
            if (r["series"] or "").strip() not in EQUITY_SERIES:
                continue
            out.append({"symbol": r["symbol"].strip().upper(), "series": r["series"].strip(), "trade_date": on,
                        "prev_close": r["prev_close"], "open": r["open"], "high": r["high"], "low": r["low"],
                        "last": None, "close": r["close"], "vwap": r["avg_price"], "volume": r["volume"],
                        "turnover_lacs": r["turnover_lacs"], "trades": r["num_trades"],
                        "deliv_qty": r["deliv_qty"], "deliv_pct": r["deliv_pct"]})
        return out

    def write(self, conn: psycopg.Connection, rows: list[dict], on: dt.date) -> int:
        return write_bars(conn, rows, on, source=self.name)


def import_legacy(conn: psycopg.Connection, legacy_dsn: str, start: dt.date, end: dt.date) -> dict:
    stats = {"dates": 0, "rows": 0, "flows": 0}
    with psycopg.connect(legacy_dsn) as legacy:
        with legacy.cursor() as cur:
            cur.execute("SELECT DISTINCT date FROM public.nse_universe_history WHERE date BETWEEN %s AND %s ORDER BY 1",
                        (start.isoformat(), end.isoformat()))
            dates = [dt.date.fromisoformat(str(r[0])[:10]) for r in cur.fetchall()]
        conn_ = LegacyBhavcopy(legacy)
        for d in dates:
            status, n = run_connector(conn, conn_, d, raw=conn_.fetch(None, d))
            stats["dates"] += status == "success"
            stats["rows"] += n
        with legacy.cursor() as cur:
            cur.execute("SELECT date, fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net FROM public.fii_dii_flow "
                        "WHERE date BETWEEN %s AND %s", (start, end))
            flows = []
            for d, fb, fs, fn, db, ds, dn in cur.fetchall():
                for cat, b, s, n in (("FII", fb, fs, fn), ("DII", db, ds, dn)):
                    flows.append({"source": "legacy_fii_dii", "trade_date": d, "category": cat, "buy_cr": b,
                                  "sell_cr": s, "net_cr": n, "knowable_at": eod_knowable_at(d)})
    stats["flows"] = upsert(conn, "alpha.market_flow", flows, key=("source", "trade_date", "category"))
    conn.commit()
    return stats


# Legacy factor-table sources that come from an announcement, not from prices. A price-derived
# row matches the raw gap by construction, so the gap cannot corroborate it.
LEGACY_DECLARED_SOURCES = ("mc_corporate_action", "tej_action", "nse_action", "declared_action")


def legacy_factor(raw_gap: float, adj_gap: float | None, table_factor: float,
                  table_source: str) -> tuple[float, str] | None:
    """Factor for a legacy ex-date whose PREV_CLOSE stayed on the old basis (AF-20261104-04).

    raw_gap: our raw close / previous raw close. adj_gap: the same two closes in the legacy
    TEJ-repaired adjusted series. Preferred: raw_gap / adj_gap, accepted when the adjusted move
    is an ordinary one and the legacy factor table records an action of that size. Fallback: an
    announced ratio the raw gap corroborates, the rule `derive_adjustments` uses for nse_pr_bc."""
    from bharat_alpha.marketdata import EVENT_GAP_REL_TOL as tol

    if adj_gap is not None and adj_gap > 0 and abs(adj_gap - 1) <= tol:
        f = raw_gap / adj_gap
        if abs(f / table_factor - 1) <= tol:
            return round(f, 6), "legacy_ohlcv_implied"
    if table_source in LEGACY_DECLARED_SOURCES and abs(raw_gap / table_factor - 1) <= tol:
        return float(table_factor), "legacy_declared_ratio"
    return None


def import_legacy_adjustments(conn: psycopg.Connection, legacy: psycopg.Connection, write: bool = True) -> dict:
    """Fill alpha.adjustment for ex-dates `derive_adjustments` cannot see. Never overwrites a row."""
    from bharat_alpha.db import read_df

    with legacy.cursor() as cur:
        cur.execute("SELECT symbol, ex_date, factor, source FROM public.ohlcv_adjustment_factors WHERE factor > 0")
        table = cur.fetchall()
    if not table:
        return {"candidates": 0, "matched": 0, "written": 0}
    ours = read_df(conn, """
        WITH k(symbol, ex_date, factor, source) AS (SELECT * FROM unnest(%s::text[], %s::date[], %s::float8[], %s::text[]))
        SELECT k.*, s.instrument_id, b.close, p.trade_date AS prev_date, p.close AS prev_close
          FROM k
          JOIN alpha.symbol_history s ON s.symbol = k.symbol AND k.ex_date >= s.valid_from
                                     AND (s.valid_to IS NULL OR k.ex_date < s.valid_to)
          JOIN alpha.daily_bar b ON b.instrument_id = s.instrument_id AND b.trade_date = k.ex_date
          JOIN LATERAL (SELECT trade_date, close, is_suspect FROM alpha.daily_bar
                         WHERE instrument_id = s.instrument_id AND trade_date < k.ex_date
                         ORDER BY trade_date DESC LIMIT 1) p ON true
         WHERE b.source = 'legacy_bhavcopy' AND NOT p.is_suspect AND b.close > 0 AND p.close > 0
           AND NOT EXISTS (SELECT 1 FROM alpha.adjustment a WHERE a.instrument_id = s.instrument_id AND a.ex_date = k.ex_date)
    """, [list(c) for c in zip(*table)])
    if ours.empty:
        return {"candidates": len(table), "matched": 0, "written": 0}
    with legacy.cursor() as cur:
        cur.execute("""
            WITH k(symbol, d1, d0) AS (SELECT * FROM unnest(%s::text[], %s::date[], %s::date[]))
            SELECT k.symbol, k.d1, o1.close, o0.close FROM k
              JOIN public.stock_ohlcv o1 ON o1.symbol = k.symbol AND o1.date = k.d1
              JOIN public.stock_ohlcv o0 ON o0.symbol = k.symbol AND o0.date = k.d0""",
                    (list(ours.symbol), list(ours.ex_date), list(ours.prev_date)))
        adj = {(s, d): c1 / c0 for s, d, c1, c0 in cur.fetchall() if c0 and c1}
    rows = []
    for r in ours.itertuples():
        got = legacy_factor(r.close / r.prev_close, adj.get((r.symbol, r.ex_date)), r.factor, r.source)
        if got:
            rows.append({"instrument_id": int(r.instrument_id), "ex_date": r.ex_date, "factor": got[0], "source": got[1]})
    written = upsert(conn, "alpha.adjustment", rows, key=("instrument_id", "ex_date"), update=()) if write else 0
    by_source = {s: sum(r["source"] == s for r in rows) for s in ("legacy_ohlcv_implied", "legacy_declared_ratio")}
    return {"candidates": len(table), "matched": len(ours), "accepted": len(rows), **by_source, "written": written}
