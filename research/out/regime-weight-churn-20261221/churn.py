import sys,os; sys.path.insert(0,'D:/Github/bharat-stock-intelligence/src/server'); os.chdir('src/server')
import numpy as np,pandas as pd
from db_compat import read_df
d=read_df("select h.symbol,h.generated_at::text g,h.confluence_score c,h.technical_score t,h.unified_score u,h.classification k,h.penalties::jsonb->>'pre_penalty_score' p from unified_recommendations_history h join nse_stocks n on n.symbol=h.symbol and n.core_universe where h.generated_at>='2026-11-12' and h.generated_at<'2026-12-22' and h.technical_score is not null and h.confluence_score is not null")
d['p']=d.p.astype(float); d=d.dropna(subset=['p','u'])
gs=[g for g,x in d.groupby('g') if len(x)>500]
# keep the last batch per IST session evening to avoid same-day reruns
def lab(s): return np.where(s>=70,1,np.where(s<=30,-1,0))
rows=[];prev=None
for g in gs:
    x=d[d.g==g].drop_duplicates('symbol').set_index('symbol')
    b=np.linalg.lstsq(np.c_[x.c,x.t].astype(float),x.p,rcond=None)[0]
    mult=(x.u/x.p).clip(0,1)
    fixed=(0.5556*x.c+0.4444*x.t)*mult
    L=pd.DataFrame({'pub':x.k.map(lambda k:1 if 'Buy' in k else -1 if 'Sell' in k else 0),'live':lab(x.u),'fix':lab(fixed)},index=x.index)
    if prev is not None:
        j=L.join(prev[0],rsuffix='0',how='inner')
        rows.append((prev[1][:16],g[:16],round(prev[2],2),round(b[0],2),len(j),*(round(100*(j[c]!=j[c+'0']).mean(),1) for c in ('pub','live','fix')),(L['pub']==1).sum(),(L.live==1).sum(),(L.fix==1).sum()))
    prev=(L,g,b[0])
r=pd.DataFrame(rows,columns='from to w0 w1 n pub_churn live_churn fixed_churn pubBuy liveBuy fixBuy'.split())
r['switch']=(r.w0-r.w1).abs()>.02
print(r.to_string()); print(r.groupby('switch')[['pub_churn','live_churn','fixed_churn']].mean().round(1))
