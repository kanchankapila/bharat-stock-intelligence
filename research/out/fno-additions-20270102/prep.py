"""Prepare price arrays once. Same preparation as research/out/edge-tests-20261229/run.py. prep.py <shares.pkl> <out.npz>"""
import sys,time
import numpy as np,pandas as pd,psycopg2
t0=time.time(); sys.path.insert(0,"src/server")
from db_compat import database_url
con=psycopg2.connect(database_url().replace("+psycopg2",""),options="-c statement_timeout=90000 -c default_transaction_read_only=on")
def sql(q):
    cur=con.cursor(); cur.execute(q); return pd.DataFrame(cur.fetchall(),columns=[c[0] for c in cur.description])
adj=sql("SELECT symbol, ex_date, factor::float8 AS f FROM ohlcv_adjustment_factors WHERE factor > 0"); adj["ex_date"]=pd.to_datetime(adj.ex_date)
al=sql("SELECT a.nse_symbol AS old, c.nse_symbol AS cur FROM semantic.symbol_alias a JOIN semantic.symbol_alias c USING (instrument_id) WHERE c.is_current_listing_symbol AND NOT a.is_current_listing_symbol AND a.nse_symbol <> c.nse_symbol").drop_duplicates("old")
al.to_csv(sys.argv[2]+".alias.csv",index=False); al=al.set_index("old").cur
px=pd.read_pickle(sys.argv[1]); print("columns",list(px.columns),len(px),"%.0fs"%(time.time()-t0))
if "isin" in px: px=px[~px["isin"].astype(str).str.startswith("INF")]
px=px[["symbol","date","o","h","l","c","pc","val"]]
px=px[(px.o>0)&(px.c>0)&(px.pc>0)]
k,u=pd.factorize(px.symbol.astype(str)); cur=pd.Series(u).map(al); px=px.assign(name=cur.fillna(pd.Series(u)).values[k],alias=cur.notna().values[k])
d=pd.to_datetime(px.date.astype(str)); px["date"]=d
px=px.sort_values("alias",kind="stable").drop_duplicates(["date","name"])
D=pd.DatetimeIndex(sorted(px.date.unique())); cnt=px.date.value_counts(); D=D[cnt.reindex(D).values>600]
names=np.array(sorted(px.name.unique())); px=px[px.date.isin(D)]
i=D.get_indexer(px.date); j=np.searchsorted(names,px.name.values.astype(str))
def M(c):
    a=np.full((len(D),len(names)),np.nan,"float32"); a[i,j]=px[c].values; return a
o,c,pc,V=(M(x) for x in("o","c","pc","val"))
F=np.full(o.shape,np.nan); a=adj.drop_duplicates(["symbol","ex_date"]); q=pd.Index(names).get_indexer(a.symbol); w=D.get_indexer(a.ex_date); ok=(q>=0)&(w>=0); F[w[ok],q[ok]]=a.f.values[ok]
with np.errstate(all="ignore"):
    b=np.abs(np.log(o/(pc*F)))<np.abs(np.log(o/pc)); pc=np.where(b,pc*F,pc); R=np.log(c/pc)
    L=np.cumsum(np.where(np.isnan(R),0,R),axis=0); LO=np.log(o/pc)+np.vstack([np.zeros(L.shape[1]),L[:-1]])
    adv=pd.DataFrame(V).rolling(20,min_periods=15).mean().values
h,l=M("h"),M("l"); np.savez(sys.argv[2],D=D.values,names=names.astype(str),o=o,c=c,R=R.astype("float32"),L=L,LO=LO,adv=adv.astype("float32"),locked=(h==l))
print("sessions",len(D),D[0].date(),D[-1].date(),"names",len(names),"%.0fs"%(time.time()-t0))
