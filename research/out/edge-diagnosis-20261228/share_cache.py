"""Cache the 2010-2020 share archive and 2021+ universe rows once."""
import glob,io,os,sys,zipfile,numpy as np,pandas as pd; sys.path.insert(0,'src/server')
from db_compat import read_df
S=sys.argv[1]; P=[]
for f in sorted(glob.glob('C:/Users/amitk/nse-bhav-archive/20*.zip')):
    d=os.path.basename(f)[:10]
    if d>'2020-12-31': continue
    z=zipfile.ZipFile(f); t=pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); t.columns=t.columns.str.strip(); t=t[t.SERIES.astype(str).str.strip()=='EQ']
    ts=pd.to_datetime(t.TIMESTAMP.iloc[0],format='mixed',dayfirst=True).strftime('%Y-%m-%d')
    if ts!=d: print('inside date',ts,'file',d); continue
    g=lambda c:t[c] if c in t else np.nan
    P.append(pd.DataFrame({'date':d,'symbol':t.SYMBOL.str.strip(),'pc':t.PREVCLOSE,'o':t.OPEN,'h':t.HIGH,'l':t.LOW,'c':t.CLOSE,'v':t.TOTTRDQTY,'val':t.TOTTRDVAL,'n':g('TOTALTRADES'),'isin':g('ISIN')}))
a=pd.concat(P,ignore_index=True)
b=read_df("SELECT date::text AS date,symbol,prev_close AS pc,open AS o,high AS h,low AS l,close AS c,volume AS v,turnover_lacs*1e5 AS val,num_trades AS n,deliv_pct AS dp FROM nse_universe_history WHERE series='EQ' AND close>0")
x=pd.concat([a,b],ignore_index=True); 
for c in 'pc o h l c v val n dp'.split(): x[c]=pd.to_numeric(x[c],errors='coerce').astype('float32')
for c in ('date','symbol','isin'): x[c]=x[c].astype('category')
x.to_pickle(S+'/shares.pkl'); f=read_df("SELECT symbol,ex_date::text AS date,factor,source FROM ohlcv_adjustment_factors"); f.to_pickle(S+'/factors.pkl'); print(len(a),len(b),len(f),'dupes',x.duplicated(['date','symbol']).sum())
