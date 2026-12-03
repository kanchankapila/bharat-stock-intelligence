"""Gate between the overnight bharat_alpha data writes and the retrain (read-only). Exit 1 stops the run."""
import datetime as dt
import os
import sys

import psycopg

sys.path.insert(0, "src")
from bharat_alpha.db import read_df  # noqa: E402
from bharat_alpha.marketdata import load_panel  # noqa: E402

c = psycopg.connect(os.environ["BQA_DATABASE_URL"])
c.read_only = True
bad = []
days = {d for d in read_df(c, "SELECT trade_date FROM alpha.trading_day WHERE trade_date IN "
                              "('2022-08-08','2024-03-02','2026-09-15')").trade_date}
if len(days) != 3:
    bad.append(f"missing sessions not all stored: {sorted(map(str, days))}")
share = read_df(c, """WITH a AS (SELECT ex_date, count(*) n FROM alpha.adjustment GROUP BY 1),
                           d AS (SELECT trade_date, count(*) bars FROM alpha.daily_bar GROUP BY 1)
                      SELECT a.ex_date, a.n, d.bars FROM a JOIN d ON d.trade_date = a.ex_date
                       WHERE a.n >= 10 AND a.n > 0.02 * d.bars ORDER BY 1""")
if len(share):
    bad.append("dates still above the 2% adjustment share: " + share.to_string(index=False))
print(read_df(c, "SELECT source, count(*) FROM alpha.adjustment GROUP BY 1 ORDER BY 2 DESC").to_string(index=False))
iid = int(read_df(c, "SELECT instrument_id FROM alpha.symbol_history WHERE symbol='BAJFINANCE' AND valid_to IS NULL").iloc[0, 0])
r = load_panel(c, dt.date(2025, 6, 1), dt.date(2025, 7, 1)).close[iid].dropna().pct_change().abs().max()
print("BAJFINANCE June-2025 largest one-day move in the panel:", round(float(r), 4))
if not r < 0.2:
    bad.append(f"BAJFINANCE still shows a {r:.0%} one-day move")
funds = read_df(c, "SELECT count(*) AS n FROM alpha.instrument WHERE left(isin, 3) = 'INF'").n[0]
print("instruments carrying a fund ISIN:", funds)
if "--after-etf" in sys.argv and funds < 300:
    bad.append(f"only {funds} fund ISINs after the ETF ingest")
print("FAIL: " + " | ".join(bad) if bad else "OK")
sys.exit(1 if bad else 0)
