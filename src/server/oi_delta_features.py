"""
OI-Change Delta Feature Engine
================================
Computes day-over-day net open-interest change from stock_options_oi and
writes oi_net_change_pct into technical_signals for today's date.

  oi_net_change_pct = (total_oi_today - total_oi_prev) / total_oi_prev * 100

  Both totals are for the same expiry and one session apart; otherwise the value stays blank
  (AF-20261231-12). So it is blank on the day a stock's chain moves to the next contract, and
  after a session whose chain was not collected.

  > 0 : OI expanding → directional conviction in current move
  < 0 : OI contracting → position unwinding / lower conviction
  Combined with PCR: rising OI + PCR > 1 = put-heavy buildup (bearish institutional hedge)
                     rising OI + PCR < 1 = call-heavy buildup (bullish institutional positioning)

Depends on pcr_fetcher.py and stock_option_chain_fetcher.py having run (they fill stock_options_oi).

Run:  python oi_delta_features.py
      python oi_delta_features.py --date 2026-06-25
"""

import argparse

import pandas as pd

from db_compat import connect
from as_of import logical_write_floor


def compute_oi_delta(conn, date_str: str) -> pd.DataFrame:
    """Return DataFrame(symbol, oi_net_change_pct) for symbols with a row for the same expiry on
    date_str and on the session before it."""
    # Suspect bars and weekend dates in stock_ohlcv are not sessions.
    rows = conn.execute("""
        SELECT DISTINCT ON (t.symbol) t.symbol,
               (t.total_call_oi + t.total_put_oi)           AS oi_today,
               (p.total_call_oi + p.total_put_oi)           AS oi_prev
        FROM stock_options_oi t
        JOIN stock_options_oi p
          ON p.symbol = t.symbol
         AND p.expiry = t.expiry
         AND p.date = (
               SELECT MAX(date) FROM stock_ohlcv
               WHERE date < ? AND COALESCE(is_suspect, 0) = 0
                 AND EXTRACT(ISODOW FROM date) < 6
             )
        WHERE t.date = ?
          AND (t.total_call_oi + t.total_put_oi) > 0
          AND (p.total_call_oi + p.total_put_oi) > 0
          -- both totals unchanged: the vendor served the previous session again
          AND NOT (t.total_call_oi = p.total_call_oi AND t.total_put_oi = p.total_put_oi)
        ORDER BY t.symbol, t.expiry
    """, (date_str, date_str)).fetchall()

    if not rows:
        return pd.DataFrame(columns=['symbol', 'oi_net_change_pct'])

    results = []
    for sym, oi_today, oi_prev in rows:
        oi_today = float(oi_today)
        oi_prev  = float(oi_prev)
        pct = round((oi_today - oi_prev) / oi_prev * 100, 4)
        results.append({'symbol': sym, 'oi_net_change_pct': pct})

    return pd.DataFrame(results)


def write_features(conn, date_str: str, df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    cur = conn.cursor()
    cur.executemany(
        "UPDATE technical_signals SET oi_net_change_pct = ? WHERE symbol = ? AND date = ?",
        [(row['oi_net_change_pct'], row['symbol'], date_str) for _, row in df.iterrows()],
    )
    conn.commit()
    return cur.rowcount


def run(date_str: str | None = None) -> None:
    conn = connect()
    try:
        # The date the chain steps store their rows under, never date.today(): the job can run
        # past midnight or catch up on a closed day.
        date_str = date_str or logical_write_floor(conn)
        df = compute_oi_delta(conn, date_str)
        n = write_features(conn, date_str, df)
        print(f"[OI-DELTA] {date_str}: computed {len(df)} symbols, "
              f"updated {n} technical_signals rows")
    finally:
        conn.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='OI-change delta feature engine')
    parser.add_argument('--date', default=None, help='Signal date (YYYY-MM-DD, default last session)')
    args = parser.parse_args()
    run(date_str=args.date)
