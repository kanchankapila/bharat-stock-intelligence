"""Descriptive, on already-tested data: WHERE in the ranking does the skill of the everything-model sit? Read-only."""
import sys,time; sys.path[:0]=['research/out/news-combinations-20261228','src/server']
import numpy as np,pandas as pd
from panel import load,fwd
from stats import cost
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor as G
t0=time.time(); H=int(sys.argv[2]); p=load(sys.argv[1]); dn=np.array(p.days); END=np.searchsorted(dn,'2026-09-30','right')
steps=list(range(255,END-H-1,H if H>=5 else 3)); X=[];rk=[];ex=[];raw=[];ii=[];ss=[];ad=[];lk=[]
for i in steps:
    z=fwd(p,H,i); m=np.where(p.liq[:,i]&np.isfinite(z[0]))[0]
    X.append(pd.DataFrame(np.column_stack([np.asarray(p.F[k][m,i]) for k in p.feats])).rank(pct=True).values.astype('float32'))
    r=z[0][m]; raw.append(r); ex.append(r-r.mean()); rk.append(rankdata(r)/len(r)-.5); ii.append(np.full(len(m),i)); ss.append(m); ad.append(p.adt[m,i]); lk.append(z[1][m])
X=np.vstack(X); rk,ex,raw,ii,ss,ad,lk=map(np.concatenate,(rk,ex,raw,ii,ss,ad,lk)); yr=np.array([dn[i][:4] for i in ii])
for nm,y in (('ranked return',rk),('actual return, clipped 1/99%',np.clip(ex,*np.quantile(ex,[.01,.99])))):
    q=np.full(len(y),np.nan)
    for Y in ('2023','2024','2025','2026'):
        tr=ii+H+5<np.searchsorted(dn,Y+'-01-01'); te=yr==Y
        q[te]=G(max_iter=120,learning_rate=.05,max_leaf_nodes=16,min_samples_leaf=400,l2_regularization=10,random_state=0).fit(X[tr],y[tr]).predict(X[te])
    M=[];D=[];ics=[];prev=set();to=[];av=[]
    for i in steps:
        k=np.where((ii==i)&np.isfinite(q)&~lk)[0]
        if len(k)<100: continue
        b=np.minimum((rankdata(q[k])-1)*10//len(k),9).astype(int); e=raw[k]-raw[k].mean()
        M.append([e[b==d].mean() for d in range(10)]); D.append([np.median(e[b==d]) for d in range(10)]); ics.append(np.corrcoef(rankdata(q[k]),rankdata(e))[0,1])
        top=set(ss[k][b==9]); to.append(1-len(top&prev)/len(top) if prev else np.nan); prev=top; av.append(e[b>=2].mean())
    M=np.array(M); n=len(M); T=lambda x:x.mean()/x.std(ddof=1)*np.sqrt(len(x)); c=np.nanmean(to)*float(np.median(cost(ad[::50])))/1e4*(1 if np.median(cost(ad[::50]))>1 else 1e4)
    print(f"\nH={H} trained on {nm}: windows {n}, IC {np.mean(ics):+.3f} (t {T(np.array(ics)):.1f})")
    print('  decile mean   ',' '.join(f"{v*100:+.2f}" for v in M.mean(0)),'  (worst .. best, % per window, before costs)')
    print('  decile t      ',' '.join(f"{T(M[:,d]):+5.1f}" for d in range(10)))
    print('  decile median ',' '.join(f"{v*100:+.2f}" for v in np.mean(D,0)))
    print(f"  best decile: gross {M[:,9].mean()*100:+.2f}%, new names each time {np.nanmean(to):.0%}, cost on that turnover {c*100:.2f}%, net {(M[:,9].mean()-c)*100:+.2f}%   | everything except the worst two deciles: {np.mean(av)*100:+.3f}% (t {T(np.array(av)):.1f})")
print('seconds',round(time.time()-t0))
