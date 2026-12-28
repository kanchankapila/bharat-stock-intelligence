"""Descriptive, on already-tested data: WHERE in the ranking does the skill of the everything-model sit? Read-only."""
import sys,time; sys.path[:0]=['research/out/news-combinations-20261228','src/server']
import numpy as np,pandas as pd
from panel import load,fwd
from stats import cost
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor as G
t0=time.time(); H=int(sys.argv[2]); p=load(sys.argv[1]); dn=np.array(p.days); END=np.searchsorted(dn,'2026-09-30','right')
steps=list(range(255,END-H-1,H if H>=5 else 3)); X=[];rk=[];ex=[];raw=[];fo=[];ii=[];ss=[];ad=[];lk=[]
for i in steps:
    z=fwd(p,H,i); m=np.where(p.liq[:,i]&np.isfinite(z[0]))[0]
    X.append(pd.DataFrame(np.column_stack([np.asarray(p.F[k][m,i]) for k in p.feats])).rank(pct=True).values.astype('float32'))
    r=z[0][m]; raw.append(r); fo.append(np.isfinite(np.asarray(p.F['fut_carry'][m,i]))); ex.append(r-r.mean()); rk.append(rankdata(r)/len(r)-.5); ii.append(np.full(len(m),i)); ss.append(m); ad.append(p.adt[m,i]); lk.append(z[1][m])
X=np.vstack(X); rk,ex,raw,fo,ii,ss,ad,lk=map(np.concatenate,(rk,ex,raw,fo,ii,ss,ad,lk)); yr=np.array([dn[i][:4] for i in ii])

T=lambda x:x.mean()/x.std(ddof=1)*np.sqrt(len(x))
y=np.clip(ex,*np.quantile(ex,[.01,.99])); q=np.full(len(y),np.nan)
for Y in ('2023','2024','2025','2026'):
    tr=ii+H+5<np.searchsorted(dn,Y+'-01-01'); te=yr==Y
    q[te]=G(max_iter=120,learning_rate=.05,max_leaf_nodes=16,min_samples_leaf=400,l2_regularization=10,random_state=0).fit(X[tr],y[tr]).predict(X[te])
cs=np.asarray(cost(ad)); cs=cs/1e4 if np.median(cs)>1 else cs
print(f"\nH={H}; median round trip {np.median(cs)*100:.2f}%")

from indian_market_costs import round_trip_cost_bps
for nm,only in (('all four signals, stocks with futures',fo),):
  for lag_ in (0,):
    for enter,leave in ((.1,.1),(.1,.3)):
        L=set();Sx=set();R=[]
        for i in steps:
            k=np.where((ii==i)&np.isfinite(q)&only&~lk)[0]
            if len(k)<60: continue
            u=rankdata(q[k])/len(k); nL={s for s,v in zip(ss[k],u) if v>1-enter or (v>1-leave and s in L)}; nS={s for s,v in zip(ss[k],u) if v<=enter or (v<=leave and s in Sx)}
            r=dict(zip(ss[k],raw[k])); g=np.mean([r[s] for s in nL])-np.mean([r[s] for s in nS]); to=(len(nL-L)/len(nL)+len(nS-Sx)/len(nS)); R.append((g,to,len(nL),dn[i][:4],np.mean([r[s] for s in nL])-raw[k].mean(),raw[k].mean()-np.mean([r[s] for s in nS]))); L,Sx=nL,nS
        R=pd.DataFrame(R[1:],columns='g to n y lg sh'.split())
        for c in (.0010,.0020,.0030):
            net=R.g-R.to*c; print(f"  enter {enter:.0%} leave {leave:.0%} n {R.n.mean():.0f} a side: gross {R.g.mean()*100:+.3f}% (long part {R.lg.mean()*100:+.2f}, short part {R.sh.mean()*100:+.2f}), turnover both sides {R.to.mean():.0%}, round trip {c*100:.2f}% -> net {net.mean()*100:+.3f}% (t {T(net):+.1f}), a year {net.mean()*250/H*100:+.0f}%", {y:round(v*100,2) for y,v in net.groupby(R.y).mean().items()})
rng=np.random.default_rng(1); 
