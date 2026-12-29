"""Median quoted half-spread per turnover band, from stored NSE books and the order-flow minutes (AF-20261229-10).
Reads only prices and spreads: no order-flow or depth-imbalance reading is touched, both have frozen tests.
Run from the repo root: backend-python/venv/Scripts/python.exe research/out/spread-20261229/measure.py"""
import sys
sys.path.insert(0, "src/server")
import psycopg2
from db_compat import database_url

BOOK = """
WITH adt AS (SELECT symbol, avg(turnover_lacs) * 1e5 AS adt FROM nse_universe_history
              WHERE date >= '2026-12-01' AND series IN ('EQ', 'BE') GROUP BY 1),
s AS (SELECT symbol, observed_at::date AS d, (ask_price_1 - bid_price_1) / (ask_price_1 + bid_price_1) * 1e4 AS hs FROM nse_orderbook_depth
       WHERE bid_price_1 > 0 AND ask_price_1 > bid_price_1
         AND (observed_at AT TIME ZONE 'Asia/Kolkata')::time BETWEEN '09:20' AND '15:15'),
p AS (SELECT symbol, count(*) AS n, percentile_cont(0.5) WITHIN GROUP (ORDER BY hs) AS med FROM s GROUP BY 1)
SELECT CASE WHEN adt < 5e8 THEN 'a: Rs 10-50 cr' WHEN adt < 2.5e9 THEN 'b: Rs 50-250 cr' ELSE 'c: above Rs 250 cr' END,
       count(*), sum(n), (SELECT count(DISTINCT d) FROM s),
       percentile_cont(ARRAY[0.25, 0.5, 0.75]) WITHIN GROUP (ORDER BY med)
  FROM p JOIN adt USING (symbol) GROUP BY 1 ORDER BY 1"""
FLOW = """
SELECT count(DISTINCT symbol), count(DISTINCT minute::date), percentile_cont(ARRAY[0.25, 0.5, 0.75]) WITHIN GROUP (ORDER BY spread_bps / 2)
  FROM orderflow_minute WHERE spread_bps > 0 AND (minute AT TIME ZONE 'Asia/Kolkata')::time BETWEEN '09:20' AND '15:15'"""

with psycopg2.connect(database_url().replace("+psycopg2", ""), options="-c statement_timeout=60000") as conn:
    cur = conn.cursor()
    print("one-way half-spread in bps: quartiles over stocks of each stock's median")
    cur.execute(BOOK)
    for band, stocks, snaps, days, q in cur.fetchall():
        print(f"{band:20s} stocks {int(stocks):4d} snapshots {int(snaps):6d} days {int(days):3d}  p25 {q[0]:.2f}  median {q[1]:.2f}  p75 {q[2]:.2f}")
    cur.execute(FLOW)
    stocks, days, q = cur.fetchone()
    print(f"order-flow minutes   stocks {int(stocks):4d} days {int(days)}  p25 {q[0]:.2f}  median {q[1]:.2f}  p75 {q[2]:.2f}")
