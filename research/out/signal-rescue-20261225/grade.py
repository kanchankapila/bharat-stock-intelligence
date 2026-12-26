import sys, os, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, r"D:/Github/bharat-stock-intelligence/src/server")
import numpy as np, pandas as pd
import accuracy_shadow_arms as A
from unified_ranker import REGIME_WEIGHTS
from signal_eval import calibrated_nw, holm
O=os.path.dirname(os.path.abspath(__file__)); c=pd.read_pickle(f"{O}/panel.pkl").reset_index(drop=True)
g=c.groupby("session"); pct=lambda s: c[s].groupby(c.session).transform(A._pct100) if isinstance(s,str) else s.groupby(c.session).transform(A._pct100)
# blend replays: today's recipe on stored component scores, computed on every ranked name
wt=lambda e: c.wreg.map(lambda r: REGIME_WEIGHTS.get(r,REGIME_WEIGHTS["BULL"])[e])
def blend(parts):
    n=0;d=0
    for e,s in parts.items():
        v=pct(s); w=wt(e); ok=v.notna(); n=n+np.where(ok,w*v.fillna(0),0); d=d+np.where(ok,w,0)
    return pd.Series(n,index=c.index)/pd.Series(d,index=c.index).replace(0,np.nan)
c["B_live"]=blend({"confluence":c.confluence_score,"technical":c.technical_score})
c["B_ml"]=blend({"confluence":c.confluence_score,"technical":c.technical_score,"ml":c.wp_pit})
cut=g.hv_20d.transform(lambda s:s.quantile(.8)); c["B_live_hv"]=c.B_live.where(~(c.hv_20d>=cut),c.B_live*.7)
c["B_ml_hv"]=c.B_ml.where(~(c.hv_20d>=cut),c.B_ml*.7)
mul=c.p_quality.fillna(1)*np.where(c.p_red==1,.5,1)*np.where(c.p_hv==1,.7,1)*c.p_crowd.fillna(1)
c["pen_all"]=c.pre*mul
c["no_quality"]=c.pen_all/c.p_quality; c["no_red"]=c.pen_all/np.where(c.p_red==1,.5,1); c["no_hv"]=c.pen_all/np.where(c.p_hv==1,.7,1); c["no_crowd"]=c.pen_all/c.p_crowd
c["no_fund_slot"]=c[["trend","vol","sector"]].sum(axis=1,min_count=3)
c["shuffled"]=A.random_control(c.rename(columns={}),0)
d=c[(c.adt>=5e7)&(c.close>=15)].copy()
for N in (1,5,20): d[f"w{N}"]=d.groupby("session")[f"fwd_{N}"].transform(lambda s:s.clip(s.quantile(.01),s.quantile(.99)))
print("graded rows",len(d),"names/session",round(len(d)/d.session.nunique()))
def ic(x,s,N): return A.session_ic(x,x[s],x[f"w{N}"])
def top(x,s,N):
    r=[];prev=None;to=[]
    for k,q in x[["session","symbol",s,f"w{N}"]].dropna().groupby("session"):
        if len(q)<50 or q[s].nunique()<=3: continue
        m=q[f"w{N}"].mean(); T=q.nlargest(max(1,len(q)//10),s); y=T[f"w{N}"]
        r.append(((y>m).mean(),(q[f"w{N}"]>m).mean(),y.mean()-m)); st=set(T.symbol)
        if prev: to.append(1-len(st&prev)/len(st))
        prev=st
    if not r: return (np.nan,)*4
    a=np.array(r).mean(0); return a[0]*100,(a[0]-a[1])*100,a[2]*100,np.mean(to)*100 if to else np.nan
S=["unified_score","pre","B_live","B_ml","confluence_score","technical_score","ml_score","wp_pit","wp_cal","dl_score","cs_score","breakout_score","smart_money_score","screener_stock_score","fundamental_score","trend","vol","sector","fund","ml_bo","shuffled"]
rows=[]
for s in S:
    o={"score":s}
    for N in (1,5,20):
        i=ic(d,s,N)
        if len(i)<8: o[f"ic{N}"]=np.nan; continue
        o[f"ic{N}"]=i.mean(); o[f"p{N}"]=calibrated_nw(i,N)["p_cal"]; hit=top(d,s,N); o[f"hit{N}"]=hit[0]; o[f"lift{N}"]=hit[1]
        if N==5: k=len(i)//2; o.update(n=len(i),h1=i.iloc[:k].mean(),h2=i.iloc[k:].mean(),exc5=hit[2],turn=hit[3])
    o["modal"]=d.groupby("session")[s].agg(lambda x:x.value_counts(normalize=True).iloc[0] if x.notna().any() else np.nan).mean(); rows.append(o)
R=pd.DataFrame(rows); f=R.p5.notna(); R["holm5"]=False; R.loc[f,"holm5"]=np.array(holm(R.p5[f].tolist()),dtype=bool)
R.to_csv(f"{O}/grades.csv",index=False); pd.set_option("display.width",260); pd.set_option("display.max_columns",40); print(R.round(3).to_string(index=False))
print("\n>=25cr IC5:",{s:round(ic(d[d.adt>=2.5e8],s,5).mean(),3) for s in S[:7]+["wp_pit","trend","vol","sector","fund"]})
def pair(a,b,N=5,x=d):
    z=x.dropna(subset=[a,b]); i,j=ic(z,a,N),ic(z,b,N); q=(i-j).dropna()
    return f"{a} - {b}: {i.mean():+.4f} vs {j.mean():+.4f} diff {q.mean():+.4f} p {calibrated_nw(q,N)['p_cal']:.3f} n {len(q)} wins {(q>0).mean():.0%}"
P=d[d.pre.notna()]
print("\nWATERFALL 5d"); [print(pair(*z)) for z in [("B_live","confluence_score"),("B_live","technical_score"),("B_ml","B_live"),("B_live_hv","B_live"),("B_ml_hv","B_live_hv"),("unified_score","B_live"),("unified_score","B_live_hv")]]
print("since penalties recorded"); [print(pair(*z,x=P)) for z in [("pre","B_live"),("unified_score","pre"),("pen_all","no_quality"),("pen_all","no_red"),("pen_all","no_hv"),("pen_all","no_crowd")]]
print("fires %:",{k:round(100*v.mean(),1) for k,v in {"quality":P.p_quality<1,"red":P.p_red==1,"hv":P.p_hv==1,"crowd":P.p_crowd<1}.items()}, "rank corr pre/B_live",round(P[["pre","B_live"]].corr("spearman").iloc[0,1],3),"unified/pen_all",round(P[["unified_score","pen_all"]].corr("spearman").iloc[0,1],4))
print("\nboundaries IC5:",{"tech<1112":round(ic(d[d.session<"2026-11-12"],"technical_score",5).mean(),3),"tech>=1112":round(ic(d[d.session>="2026-11-12"],"technical_score",5).mean(),3),"confl<1106":round(ic(d[d.session<"2026-11-06"],"confluence_score",5).mean(),3),"confl>=1106":round(ic(d[d.session>="2026-11-06"],"confluence_score",5).mean(),3)})
K=["unified_score","confluence_score","technical_score","wp_pit","trend","vol","sector","fund","breakout_score","hv_20d"]
print("\nmean per-session rank corr"); print(pd.concat([q[K].corr("spearman") for _,q in d.groupby("session")]).groupby(level=0).mean().loc[K,K].round(2).to_string())
sd=c.groupby("session").ml_score.std(); print("\nml sd<3 sessions:",int((sd<3).sum()),"of",sd.notna().sum(),"; first of last flat run", sd[sd>=3].index.max())
b=c.assign(z=c.tech_reg).dropna(subset=["z"]).groupby("session").z.nunique(); print("sessions with >1 per-stock regime label:",int((b>1).sum()),"of",len(b)); print("late wp rows %",round(100*c.wp_late.mean(),1))
age=(c.generated_at-c.confl_at).dt.total_seconds()/3600; print("confluence age h median/p95",age.quantile([.5,.95]).round(1).tolist())
buy=d[d.classification.isin(["Buy","Strong Buy"])]
for N in (1,5,20):
    m=d.groupby("session")[f"w{N}"].mean(); y=buy.dropna(subset=[f"w{N}"]); e=y[f"w{N}"]-y.session.map(m); print(f"Buys {N}d hit {(e>0).groupby(y.session).mean().mean():.3f} base {(d[f'w{N}']>d.session.map(m))[d[f'w{N}'].notna()].groupby(d.session).mean().mean():.3f} gross excess {e.groupby(y.session).mean().mean()*100:+.3f}% sessions {y.session.nunique()}")
