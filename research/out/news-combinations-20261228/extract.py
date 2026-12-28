"""Read-only pulls for the combination study. Usage: extract2.py <cache_dir> <inventory.json>"""
import sys, json, time, os
import psycopg2
from concurrent.futures import ThreadPoolExecutor
from dotenv import dotenv_values
C, INV = sys.argv[1], sys.argv[2]; U = dotenv_values('.env')['POSTGRES_URL']
Q = {
 'px': "SELECT symbol,date::text AS date,open,high,low,close,volume FROM stock_ohlcv WHERE coalesce(is_suspect,0)<>1 AND close>0",
 'uni': "SELECT symbol,date::text AS date,num_trades,deliv_pct,turnover_lacs FROM nse_universe_history WHERE series IN ('EQ','BE')",
 'fut': "SELECT symbol,trade_date::text AS date,sum(open_interest) AS oi,max(close) FILTER (WHERE expiry_rank=1) AS near,max(close) FILTER (WHERE expiry_rank=2) AS nxt,sum(contracts_traded) AS vol FROM stock_futures_eod_history GROUP BY 1,2",
 'opt': "SELECT DISTINCT ON (symbol,trade_date) symbol,trade_date::text AS date,days_to_expiry,atm_iv,straddle_pct,skew_95_105,pcr_oi,pcr_vol,total_oi,oi_change FROM stock_option_features_history WHERE days_to_expiry>=3 ORDER BY symbol,trade_date,days_to_expiry",
 'res': "SELECT symbol,period_end::text AS period_end,(min(broadcast_ts) AT TIME ZONE 'Asia/Kolkata')::text AS ts FROM nse_results_filings WHERE period_end>=broadcast_ts::date-100 GROUP BY 1,2",
 'dal': "SELECT symbol,period_end::text AS period_end,statement_type,revenue,net_income FROM dalalos_financial_trends_history WHERE period_type='quarterly' AND period_end>='2019-12-01'",
 'ins': "SELECT * FROM insider_trades WHERE date_iso>='2021-01-01'",
 'blk': "SELECT * FROM block_deals",
 'idx': "SELECT name,date::text AS date,price FROM marketsmojo_index_history",
 'mac': "SELECT symbol,date::text AS date,close FROM macro_asset_prices WHERE symbol IN ('CRUDE','DXY','GOLD','INDIAVIX','NIFTY50','NSEBANK','SP500','US10Y')",
 'flow': "SELECT date::text AS date,fii_net,dii_net,fii_net_all_segments,mf_equity FROM fii_dii_flow WHERE date>='2016-01-01'",
 'part': "SELECT * FROM nse_participant_positions WHERE client_type<>'TOTAL'",
 'brd': "SELECT date::text AS date,pct_above_200dma,adv_decline_ratio,pct_at_20d_high,net_highs_lows FROM market_breadth",
 'val': "SELECT index_name,date::text AS date,pe,pb,div_yield FROM index_valuation WHERE date>='2016-01-01'",
 'today': "SELECT symbol,(array_agg(open ORDER BY datetime))[1] AS open,max(high) AS high,min(low) AS low,(array_agg(close ORDER BY datetime DESC))[1] AS close,sum(volume) AS volume,max(datetime)::text AS bar FROM intraday_ohlcv WHERE interval='15m' AND datetime>='2026-12-28 03:45+00' AND close>0 GROUP BY 1",
 'news': "SELECT source,(published_at AT TIME ZONE 'Asia/Kolkata')::text AS ts,symbols_json,sentiment_score,CASE WHEN source='NSE Announcements' THEN summary ELSE title END AS txt FROM news_sentiment_items WHERE published_at>='2026-08-01' AND symbols_json LIKE '[\"%' AND fetched_at>=published_at",
 'rank': "SELECT symbol,generated_at::text AS g,classification,unified_score,screener_stock_score,ml_score,confluence_score,technical_score,breakout_score,smart_money_score,fundamental_score,win_probability FROM unified_recommendations_history",
 'cal': "SELECT symbol,result_date::text AS result_date,min(known_at)::text AS known FROM earnings_calendar_snapshots GROUP BY 1,2",
 'sec': "SELECT symbol,sector,industry FROM nse_stocks",
}
def run(kv):
    n, s = kv; t = time.time(); k = psycopg2.connect(U); k.set_session(readonly=True); c = k.cursor(); c.execute("SET statement_timeout='110s'")
    try:
        with open(f'{C}/{n}.csv', 'w', encoding='utf-8', newline='') as f: c.copy_expert(f'COPY ({s}) TO STDOUT WITH CSV HEADER', f)
        r = f'{n}: {os.path.getsize(f"{C}/{n}.csv")/1e6:.0f} MB {time.time()-t:.0f}s'
    except Exception as e: r = f'{n}: ERROR {str(e)[:140]}'
    k.close(); return r
inv = json.load(open(INV)); SKIP_T = {'technical_signals', 'feature_store', 'intraday_ohlcv', 'so_option_chain', 'stock_ohlcv', 'nse_universe_history', 'stock_futures_eod_history', 'stock_option_features_history', 'marketsmojo_financials_history', 'mc_general_metrics', 'screener_membership_snapshot', 'mover_snapshots', 'trendlyne_pe_history', 'trendlyne_pb_history', 'intraday_recommendations_history', 'signal_excursions'}
GOOD = {'?'}
con = psycopg2.connect(U); cur = con.cursor(); cur.execute("SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_schema='public'"); ty = {(a, b): c for a, b, c in cur.fetchall()}
NUM = ('double precision', 'real', 'numeric', 'integer', 'bigint', 'smallint', 'boolean'); R = {}
for r in inv:
    if r['key'] != 'symbol' or not r['date'] or r['t'] in SKIP_T or (r.get('days') or 0) < 30: continue
    if any(x in r['t'] for x in ('outcome', 'retrospective', 'shadow', 'grading', 'attribution', 'decision', 'broker_calls')): continue
    nums = [c for c in r['cols'] if ty.get((r['t'], c)) in NUM and c not in ('id',)]
    if not nums: continue
    w = r['write'] or r['date']; tsw = ty[(r['t'], w)]
    ws = f'"{w}"::timestamptz' if tsw != 'date' else f'("{w}"+interval \'1 day\')::timestamptz'
    R['rec/' + r['t']] = f'SELECT symbol,left("{r["date"]}"::text,10) AS d_,({ws} AT TIME ZONE \'Asia/Kolkata\')::text AS w_,' + ','.join(f'"{c}"::float8 AS "{c}"' for c in nums) + f' FROM "{r["t"]}" WHERE left("{r["date"]}"::text,10)>=\'2026-08-01\''
which = sys.argv[3] if len(sys.argv) > 3 else 'all'
jobs = list(Q.items()) if which == 'core' else list(R.items()) if which == 'rec' else [(k, v) for k, v in {**Q, **R}.items() if k in which.split(',')]
print(len(jobs), 'pulls')
with ThreadPoolExecutor(3) as ex:
    for x in ex.map(run, jobs): print(x, flush=True)
