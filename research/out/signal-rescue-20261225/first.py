import sys,os; sys.path.insert(0,r"D:/Github/bharat-stock-intelligence/src/server")
import numpy as np,pandas as pd, accuracy_shadow_arms as A
from signal_eval import calibrated_nw
O=os.path.dirname(os.path.abspath(__file__)); c=pd.read_pickle(f"{O}/panel.pkl"); a=pd.read_pickle(f"{O}/arms.pkl")
L=[x for x in a if x.startswith("live_")]
c["session"]=pd.to_datetime(c.session); a["session"]=pd.to_datetime(a.session)
d=c.merge(a[["symbol","session","published",*L]],on=["symbol","session"],how="left"); assert len(d)==len(c)
print("published = panel unified:",float((d.published-d.unified_score).abs().max()))
d=d[(d.adt>=5e7)&(d.close>=15)].copy()
print("sessions with values in panel:",{x:(int(d[d[x].notna()].session.nunique()),str(d[d[x].notna()].session.min().date()),str(d[d[x].notna()].session.max().date())) for x in L})
def top(x,s,q=.9): return x[s]>=x.groupby("session")[s].transform(lambda v:v.quantile(q))
rows=[]
for N in (1,5,20):
    w=d.groupby("session")[f"fwd_{N}"].transform(lambda s:s.clip(s.quantile(.01),s.quantile(.99))); d["w"]=w
    for x in L:
        e=d[d[x].notna()&d.w.notna()]
        if e.empty: continue
        i,j=A.session_ic(e,e[x],e.w),A.session_ic(e,e.published,e.w); df=(i-j).dropna(); r=calibrated_nw(df,N)
        med=e.groupby("session").w.transform("median"); hit=lambda s:(e.w>med)[top(e,s)].groupby(e.session[top(e,s)]).mean().mean()
        rows.append(dict(arm=x,h=N,sess=len(df),eff=round(len(df)/N,1),ic=i.mean(),pub_ic=j.mean(),diff=df.mean(),better=(df>0).mean(),t=r["t_nw"],p=r["p_cal"],hit=hit(x),pub_hit=hit("published")))
r=pd.DataFrame(rows); pd.set_option("display.width",220); print(r.round(4).to_string()); r.to_csv(f"{O}/live_arm_readings.csv",index=False)
def to(s):
    e=d[d[s].notna()]; q={k:set(v) for k,v in e[top(e,s)].groupby("session").symbol}; ks=sorted(q); return np.mean([1-len(q[m]&q[n])/len(q[n]) for m,n in zip(ks,ks[1:])])
print("top-decile turnover:",{s:round(to(s),3) for s in ["published",*L]} , "published on arm sessions:",round((lambda e:np.mean([1-len(m&n)/len(n) for m,n in zip(e,e[1:])]))([set(v) for k,v in d[d.live_no_volume.notna()].pipe(lambda e:e[top(e,'published')]).groupby("session").symbol]),3))
print("rank corr with published:",{x:round(d[d[x].notna()].groupby("session").apply(lambda q:q[x].rank().corr(q.published.rank())).mean(),3) for x in L}, "red-flagged share",round(d[d.pre.notna()].p_red.mean(),3))
