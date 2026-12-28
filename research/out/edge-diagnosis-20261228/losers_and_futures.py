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
for lo,hi in ((.2,.2),(.2,.4)):
    held=set(); R=[]
    for i in steps:
        k=np.where((ii==i)&np.isfinite(q))[0]
        if len(k)<100: continue
        u=rankdata(q[k])/len(k); keep={s for s,v in zip(ss[k],u) if v>hi or (v>lo and s in held)}
        w=np.array([s in keep for s in ss[k]]); to=len(keep-held)/max(len(keep),1) if held else np.nan; held=keep
        R.append((raw[k][w].mean()-raw[k].mean(),to,raw[k][w].mean(),cs[k][w].mean()))
    R=np.array(R[1:]); net=R[:,0]-R[:,1]*R[:,3]
    print(f"  own all but the worst 20% (re-enter above {hi:.0%}): gross {R[:,0].mean()*100:+.3f}%  names replaced {R[:,1].mean():.0%}  net of that cost {net.mean()*100:+.3f}% (t {T(net):+.1f}); a year {net.mean()*250/H*100:+.1f}%")
for nm,mask in (('stocks with futures',fo),('stocks without futures',~fo)):
    Z=[]
    for i in steps:
        k=np.where((ii==i)&np.isfinite(q)&mask&~lk)[0]
        if len(k)<60: continue
        b=np.minimum((rankdata(q[k])-1)*5//len(k),4).astype(int); e=raw[k]-raw[k].mean(); Z.append([e[b==d].mean() for d in range(5)]+[raw[k][b==0].mean(),np.corrcoef(rankdata(q[k]),rankdata(e))[0,1]])
    Z=np.array(Z); print(f"  {nm}: windows {len(Z)}, IC {Z[:,6].mean():+.3f}; fifths worst..best",' '.join(f"{v*100:+.2f}" for v in Z[:,:5].mean(0)),f"| t worst {T(Z[:,0]):.1f} best {T(Z[:,4]):.1f} | best minus worst {(Z[:,4]-Z[:,0]).mean()*100:+.2f}% (t {T(Z[:,4]-Z[:,0]):.1f}) by year",{Y:round(100*np.mean([z[4]-z[0] for z,i in zip(Z,[i for i in steps if ((ii==i)&np.isfinite(q)&mask&~lk).sum()>=60]) if dn[i][:4]==Y]),2) for Y in ('2023','2024','2025','2026')})
