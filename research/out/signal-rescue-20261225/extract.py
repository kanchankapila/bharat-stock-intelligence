import sys, os, time
R=r"D:/Github/bharat-stock-intelligence/src/server"; sys.path.insert(0,R)
import psycopg2
from db_compat import database_url
OUT=os.path.dirname(os.path.abspath(__file__))
c=psycopg2.connect(database_url().replace("postgresql+psycopg2://","postgresql://",1), options="-c default_transaction_read_only=on -c statement_timeout=240000 -c work_mem=32MB -c max_parallel_workers_per_gather=0")
cur=c.cursor()
Q={
"hist":"SELECT symbol,computed_at,generated_at,regime,unified_score,classification,screener_stock_score,ml_score,confluence_score,technical_score,cs_score,breakout_score,smart_money_score,dl_score,fundamental_score,engine_coverage_count,win_probability,penalties->>'pre_penalty_score' AS pre,penalties->>'quality' AS p_quality,penalties->>'red_flag' AS p_red,penalties->>'high_vol' AS p_hv,penalties->>'crowding' AS p_crowd,penalties->>'pre_penalty_class' AS pre_class FROM unified_recommendations_history WHERE generated_at>='2026-08-01'",
"px":"SELECT symbol,date,open,close,volume FROM stock_ohlcv WHERE date>='2026-06-01' AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0",
"tech":"SELECT symbol,date,signal_score,win_probability,calibrated_win_probability,win_probability_scored_at,breakout_probability,movement_probability,hv_20d,nifty_regime FROM technical_signals WHERE date>='2026-08-01'",
}
for k,q in Q.items():
    if len(sys.argv)>1 and k not in sys.argv[1:]: continue
    t=time.time(); f=open(f"{OUT}/{k}.csv","w",encoding="utf-8",newline="")
    cur.copy_expert(f"COPY ({q}) TO STDOUT WITH CSV HEADER",f); f.close()
    print(k,cur.rowcount,round(time.time()-t,1),"s",os.path.getsize(f"{OUT}/{k}.csv")//1024,"KB",flush=True)
