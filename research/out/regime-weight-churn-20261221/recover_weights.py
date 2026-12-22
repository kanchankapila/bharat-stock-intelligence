import sys; sys.path.insert(0,"D:/Github/bharat-stock-intelligence/src/server")
import os,numpy as np,pandas as pd
os.chdir('src/server')
from db_compat import connect, read_df
connect()
d=read_df("select symbol,generated_at::text g,confluence_score c,technical_score t,ml_score m,classification k,penalties::jsonb->>'pre_penalty_score' p, penalties::jsonb->>'pre_penalty_class' pk from unified_recommendations_history where generated_at>='2026-11-12' and generated_at<'2026-12-22' and technical_score is not null and confluence_score is not null")
d['p']=d.p.astype(float)
out=[]
for g,x in d.dropna(subset=['p']).groupby('g'):
    if len(x)<1000: continue
    A=np.c_[x.c,x.t,np.ones(len(x))]; b,res,*_=np.linalg.lstsq(A.astype(float),x.p,rcond=None)
    r=np.std(x.p-A.astype(float)@b)
    s=x.k.str.contains('Sell'); 
    out.append((g[:16],len(x),round(b[0],3),round(b[1],3),round(b[2],1),round(r,2),x.k.str.contains('Buy').sum(),s.sum(),(s&~x.pk.str.contains('Sell',na=False)).sum()))
print(pd.DataFrame(out,columns='gen n w_conf w_tech const resid buys sells by_penalty'.split()).to_string())
