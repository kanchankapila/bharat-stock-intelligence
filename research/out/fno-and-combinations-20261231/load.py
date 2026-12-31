"""Cache what study.py reads. Read-only. Usage: python load.py <cache folder>   (run from the repository root)"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg2
from dotenv import dotenv_values

C, U = sys.argv[1], dotenv_values(".env")["POSTGRES_URL"]
Q = {
    "fut": "SELECT symbol,trade_date::text d,expiry::text e,instrument,expiry_rank rk,close,open_interest oi,contracts_traded vol FROM stock_futures_eod_history WHERE trade_date<='2026-12-24'",
    "opt": "SELECT symbol,trade_date::text d,expiry::text e,instrument,days_to_expiry dte,atm_iv,iv_put_95,iv_call_105,pcr_oi,pcr_vol,total_oi,illiquid FROM stock_option_features_history WHERE trade_date<='2026-12-24'",
    "nifty": "SELECT date::text d,open,close FROM stock_ohlcv WHERE symbol='NIFTY50' AND date>='2020-12-01' AND date<='2026-12-24'",
    "vix": "SELECT date::text d,close vix FROM macro_asset_prices WHERE symbol='INDIAVIX' AND date<='2026-12-24'",
    "res": "SELECT symbol,(min(broadcast_ts) AT TIME ZONE 'Asia/Kolkata')::text ts FROM nse_results_filings WHERE period_end>=broadcast_ts::date-100 GROUP BY symbol,period_end",
    "pat": "SELECT symbol,basis,period_end::text p,max(reported_pat) pat FROM cmots_quarterly_results WHERE period_end>='2014-01-01' GROUP BY 1,2,3 HAVING count(DISTINCT reported_pat)=1",
    "factors": "SELECT symbol,ex_date::text date,factor FROM ohlcv_adjustment_factors",
}


def run(kv):
    n, q = kv
    t, k = time.time(), psycopg2.connect(U)
    k.set_session(readonly=True)
    c = k.cursor()
    c.execute("SET statement_timeout='110s'")
    with open(f"{C}/{n}.csv", "w", encoding="utf-8", newline="") as f:
        c.copy_expert(f"COPY ({q}) TO STDOUT WITH CSV HEADER", f)
    k.close()
    return f"{n}: {os.path.getsize(f'{C}/{n}.csv') / 1e6:.1f} MB, {time.time() - t:.0f}s"


with ThreadPoolExecutor(3) as ex:
    for x in ex.map(run, Q.items()):
        print(x, flush=True)
