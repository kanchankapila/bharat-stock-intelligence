import sys, time; sys.path.insert(0,'src/server')
from db_compat import read_df
S=sys.argv[1]; t=time.time()
a=read_df("SELECT symbol,date::text AS date,open,high,low,close,volume,COALESCE(is_suspect,0) AS sus FROM stock_ohlcv WHERE date>='2021-01-01' AND open>0 AND close>0")
a.to_pickle(S+'/ohlcv.pkl'); print(len(a),time.time()-t,flush=True)
b=read_df("SELECT symbol,date::text AS date,series,prev_close AS pc,open,close,turnover_lacs*1e5 AS val FROM nse_universe_history WHERE prev_close>0 AND close>0 AND series IN ('EQ','BE')")
b.to_pickle(S+'/bhav.pkl'); print(len(b),time.time()-t)
