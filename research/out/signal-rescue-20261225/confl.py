import sys, os, time
sys.path.insert(0, r"D:/Github/bharat-stock-intelligence/src/server")
import pandas as pd, psycopg2
from db_compat import database_url
import forward_test_report as F
O=os.path.dirname(os.path.abspath(__file__))
h=pd.read_csv(f"{O}/hist.csv",usecols=["symbol","generated_at"])
h["generated_at"]=pd.to_datetime(h.generated_at,utc=True,format="mixed").dt.tz_convert("Asia/Kolkata")
runs=h.groupby("generated_at").size()
px=pd.read_csv(f"{O}/px.csv",usecols=["symbol","date"]); sess=pd.DatetimeIndex(sorted(pd.to_datetime(px[px.symbol=="NIFTY50"].date.unique())))
s=pd.Series({t:F.call_session(t,sess) for t in runs.index})
print("runs",len(runs),"sessions",s.nunique())
c=psycopg2.connect(database_url().replace("postgresql+psycopg2://","postgresql://",1), options="-c default_transaction_read_only=on -c statement_timeout=60000 -c work_mem=32MB -c max_parallel_workers_per_gather=0")
cur=c.cursor(); f=open(f"{O}/confl.csv","w",encoding="utf-8",newline=""); f.write("generated_at,symbol,computed_at,trend,vol,sector,fund,ml_bo,rows\n")
t0=time.time()
for t in runs.index:
    d=pd.Timestamp(t.date()); i=sess.searchsorted(d,side="left")-1; lo=pd.Timestamp(sess[i]).tz_localize("Asia/Kolkata")
    q=cur.mogrify("SELECT DISTINCT ON (symbol) %s::text g, symbol, computed_at, trend_alignment_score, volume_score, sector_strength_score, fundamental_score, ml_breakout_probability, 1 FROM confluence_signals WHERE computed_at>=%s AND computed_at<=%s AND symbol NOT LIKE '%%://%%' AND LENGTH(symbol)<=20 ORDER BY symbol, computed_at DESC",(t.isoformat(),lo.to_pydatetime(),t.to_pydatetime())).decode()
    try: cur.copy_expert(f"COPY ({q}) TO STDOUT WITH CSV",f)
    except Exception as e: print(t,type(e).__name__,str(e)[:90]); c.rollback()
f.close(); print("done",round(time.time()-t0),"s",os.path.getsize(f"{O}/confl.csv")//1024,"KB")
