"""AF-20261224-61: rebuild the stored NIFTY_BASIS_PCT and NIFTY_CONTANGO rows from exchange closes.

Until 2026-12-24 17:09 IST market_regime_fetcher.py compared the index with itself (NiftyTrader's last_trade_price) when
NSE failed, so stored values ran from -252 to +519% a year. The main model reads both columns. Every stored row up to
LAST_BAD_DATE is recomputed with the fetcher's own formula from the NSE F&O file (stock_futures_eod_history: nearest
contract expiring after the session, settlement price) and that session's NIFTY50 close; a row the file cannot give is
deleted, because a missing value is honest and the readers have a default for it. No new dates are added.

First fill the file's gap: `python nse_fo_bhav_history_fetcher.py --since 2026-11-13 --until 2026-12-24` (from src/server).

    python scripts/repair/repair_nifty_basis_history.py                 # dry-run
    python scripts/repair/repair_nifty_basis_history.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

LAST_BAD_DATE = "2026-12-24"
REAL = f"""(SELECT f.trade_date AS d,
        (f.price / o.close - 1) * 100 * 365.0 / (f.expiry - f.trade_date) AS basis
    FROM (SELECT DISTINCT ON (trade_date) trade_date, expiry, COALESCE(NULLIF(settle, 0), NULLIF(close, 0)) AS price
          FROM stock_futures_eod_history
          WHERE symbol = 'NIFTY' AND instrument = 'IDX' AND expiry > trade_date AND trade_date <= '{LAST_BAD_DATE}'
          ORDER BY trade_date, expiry) f
    JOIN stock_ohlcv o ON o.symbol = 'NIFTY50' AND o.date::date = f.trade_date AND o.close > 0
    WHERE f.price > 0) r"""
VALUE = {"NIFTY_BASIS_PCT": "round(r.basis::numeric, 4)::float8", "NIFTY_CONTANGO": "(CASE WHEN r.basis > 0 THEN 1.0 ELSE 0.0 END)::float8"}


def plan(conn):
    ops, notes = [], []
    for sym, value in VALUE.items():
        bad = f"m.symbol = '{sym}' AND m.date <= '{LAST_BAD_DATE}'"
        changed = f"{bad} AND r.d = m.date AND m.close IS DISTINCT FROM {value}"
        gone = f"{bad} AND NOT EXISTS (SELECT 1 FROM {REAL} WHERE r.d = m.date)"
        ops += [
            Op(sym, "rebuild", f"SELECT count(*) FROM macro_asset_prices m, {REAL} WHERE {changed}",
               f"UPDATE macro_asset_prices m SET close = {value} FROM {REAL} WHERE {changed}"),
            Op(sym, "delete", f"SELECT count(*) FROM macro_asset_prices m WHERE {gone}",
               f"DELETE FROM macro_asset_prices m WHERE {gone}"),
        ]
    for r in conn.execute(
            f"SELECT m.date, m.close, r.basis FROM macro_asset_prices m LEFT JOIN {REAL} ON r.d = m.date "
            f"WHERE m.symbol = 'NIFTY_BASIS_PCT' AND m.date <= '{LAST_BAD_DATE}' ORDER BY m.date DESC LIMIT 15").fetchall():
        notes.append(f"{str(r[0])[:10]} stored {r[1]} rebuilt {'none (row goes)' if r[2] is None else round(float(r[2]), 2)}")
    return ops, notes


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
