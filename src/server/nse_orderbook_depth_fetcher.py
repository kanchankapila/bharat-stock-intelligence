#!/usr/bin/env python3
"""Best-five order book for F&O stocks during the continuous session -> nse_orderbook_depth.

Why: only the 09:08 pre-open snapshot was stored, so order-book imbalance in continuous trading could not be tested
at all (measurement.md 2026-12-02). Pre-registered: docs/audits/2026-12-03-orderbook-depth-preregistration.md.

Source: NSE's own quote service (GetQuoteApi getSymbolData), five bid and five ask levels plus total buy and sell
quantity. A sweep is sequential (about 1.5 s per name, 5-6 minutes for the F&O list), so every row carries its own
local and NSE observation times; rows of one sweep are NOT simultaneous. Rows are only taken between 09:15 and
15:15 IST: from 15:15 F&O names are in the closing auction.

    python nse_orderbook_depth_fetcher.py                 # one sweep of the F&O list
    python nse_orderbook_depth_fetcher.py --symbols RELIANCE TCS
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, time, timezone
from urllib.parse import quote

from db_compat import connect
from nse_filings_common import IST, BudgetExhausted, NseBlocked, NseClient, NseFetchError, parse_ts

TABLE = "nse_orderbook_depth"
PREFIX = "[NSE-DEPTH]"
URL = ("https://www.nseindia.com/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData"
       "&marketType=N&series=EQ&symbol={}")
SESSION_OPEN, SESSION_CLOSE = time(9, 15), time(15, 15)
MIN_SHARE_WRITTEN = 0.8
LEVELS = range(1, 6)
LEVEL_COLS = tuple(f"{side}_{kind}_{i}" for side in ("bid", "ask") for i in LEVELS for kind in ("price", "qty"))
COLUMNS = ("symbol", "observed_at", "nse_time", "last_price", *LEVEL_COLS, "total_buy_qty", "total_sell_qty",
           "traded_volume", "impact_cost", "cas_status")


def ensure_schema(conn) -> None:
    levels = ",\n".join(f"            {c} DOUBLE PRECISION" for c in LEVEL_COLS)
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {TABLE} (
            symbol          TEXT NOT NULL,
            observed_at     TIMESTAMPTZ NOT NULL,
            nse_time        TIMESTAMPTZ,
            last_price      DOUBLE PRECISION,
{levels},
            total_buy_qty   DOUBLE PRECISION,
            total_sell_qty  DOUBLE PRECISION,
            traded_volume   DOUBLE PRECISION,
            impact_cost     DOUBLE PRECISION,
            cas_status      BOOLEAN,
            PRIMARY KEY (symbol, observed_at)
        )""")
    conn.commit()


def _positive(v):
    """NSE sends 0 for an empty level or an unknown figure: store NULL, never a zero price or quantity."""
    return float(v) if isinstance(v, (int, float)) and v > 0 else None


def parse_depth(payload: dict, symbol: str, observed_at: datetime) -> dict | None:
    """One getSymbolData payload -> a row, or None when it carries no book for `symbol`."""
    items = (payload or {}).get("equityResponse") or []
    if not items:
        return None
    item = items[0]
    meta, book, trade = item.get("metaData") or {}, item.get("orderBook") or {}, item.get("tradeInfo") or {}
    if (meta.get("symbol") or "").upper() != symbol.upper():
        return None
    row = {"symbol": symbol.upper(), "observed_at": observed_at, "nse_time": parse_ts(item.get("lastUpdateTime")),
           "last_price": _positive(book.get("lastPrice")), "total_buy_qty": _positive(book.get("totalBuyQuantity")),
           "total_sell_qty": _positive(book.get("totalSellQuantity")),
           "traded_volume": _positive(trade.get("totalTradedVolume")), "impact_cost": _positive(trade.get("impactCost")),
           "cas_status": bool(meta.get("casStatus"))}
    for side, key in (("bid", "buy"), ("ask", "sell")):
        for i in LEVELS:
            row[f"{side}_price_{i}"] = _positive(book.get(f"{key}Price{i}"))
            row[f"{side}_qty_{i}"] = _positive(book.get(f"{key}Quantity{i}"))
    if row["bid_price_1"] is None and row["ask_price_1"] is None:
        return None
    return row


def write_row(conn, row: dict) -> None:
    conn.execute(f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))}) "
                 "ON CONFLICT (symbol, observed_at) DO NOTHING", [row[c] for c in COLUMNS])


def load_universe(conn) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM stock_futures_eod_history WHERE instrument = 'STK' AND trade_date = "
        "(SELECT MAX(trade_date) FROM stock_futures_eod_history) ORDER BY symbol").fetchall()]


def in_session(now: datetime) -> bool:
    local = now.astimezone(IST)
    return local.weekday() < 5 and SESSION_OPEN <= local.time() < SESSION_CLOSE


def run(conn, client: NseClient, symbols: list[str], clock=lambda: datetime.now(timezone.utc)) -> dict:
    stats = {"wanted": len(symbols), "written": 0, "no_book": 0, "failed": 0, "stop": None}
    for symbol in symbols:
        if not in_session(clock()):
            stats["stop"] = "session closed"
            break
        try:
            payload = client.get_json(URL.format(quote(symbol, safe="")))
        except (NseBlocked, BudgetExhausted) as exc:
            stats["stop"] = f"{type(exc).__name__}: {exc}"
            break
        except NseFetchError as exc:
            stats["failed"] += 1
            print(f"{PREFIX} {symbol}: {exc}", file=sys.stderr)
            continue
        row = parse_depth(payload, symbol, clock())
        if row is None:
            stats["no_book"] += 1
            continue
        write_row(conn, row)
        conn.commit()
        stats["written"] += 1
    return stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", nargs="*", help="default: the current F&O stock list")
    args = ap.parse_args()
    if not in_session(datetime.now(timezone.utc)):
        print(f"{PREFIX} outside the 09:15-15:15 IST continuous session: nothing to capture")
        return 0
    conn = connect()
    try:
        ensure_schema(conn)
        symbols = [s.upper() for s in args.symbols] if args.symbols else load_universe(conn)
        if not symbols:
            print(f"{PREFIX} empty universe", file=sys.stderr)
            return 1
        client = NseClient(max_requests=len(symbols) + 10, max_attempts=2, log_prefix=PREFIX)
        stats = run(conn, client, symbols)
    finally:
        conn.close()
    print(f"{PREFIX} {stats}")
    if stats["stop"] == "session closed":
        return 0 if stats["written"] else 1
    if stats["stop"] or stats["written"] < MIN_SHARE_WRITTEN * stats["wanted"]:
        print(f"{PREFIX} incomplete sweep: {stats}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
