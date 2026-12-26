import sys, os
sys.path.insert(0, r"D:/Github/bharat-stock-intelligence/src/server")
import numpy as np, pandas as pd
import forward_test_report as F, accuracy_shadow_arms as A
from signal_eval import calibrated_nw
from db_compat import connect
O=os.path.dirname(os.path.abspath(__file__))
px=pd.read_csv(f"{O}/px.csv",parse_dates=["date"]).sort_values(["symbol","date"])
sess=pd.DatetimeIndex(sorted(px[px.symbol=="NIFTY50"].date.unique()))
g=px.groupby("symbol")
H=[1,5,20]
for N in H: px[f"fwd_{N}"]=g["open"].shift(-N-1)/g["open"].shift(-1)-1
px["dv"]=px.close*px.volume
px["adt"]=g["dv"].transform(lambda s:s.rolling(20,min_periods=15).mean())
h=pd.read_csv(f"{O}/hist.csv",low_memory=False)
h["generated_at"]=pd.to_datetime(h.generated_at,utc=True,format="mixed").dt.tz_convert("Asia/Kolkata")
allruns=h.generated_at.nunique()
c=F.latest_call_per_session(h,sess); c=c[c.session>="2026-08-10"]
con=connect(); vix=A.load_ranker_vix(con); con.close()
assert vix.notna().sum()>500
c["wreg"]=A.weight_regime(c.regime,c.generated_at,vix)
cf=pd.read_csv(f"{O}/confl.csv"); cf["generated_at"]=pd.to_datetime(cf.generated_at,utc=True,format="mixed").dt.tz_convert("Asia/Kolkata")
cf["confl_at"]=pd.to_datetime(cf.computed_at,utc=True,format="mixed").dt.tz_convert("Asia/Kolkata")
c=c.merge(cf.drop(columns=["computed_at","rows"]),on=["symbol","generated_at"],how="left")
t=pd.read_csv(f"{O}/tech.csv",parse_dates=["date"]).rename(columns={"date":"session","win_probability":"wp_raw","calibrated_win_probability":"wp_cal","signal_score":"sig_raw","breakout_probability":"bo_raw","nifty_regime":"tech_reg"})
t["scored_at"]=pd.to_datetime(t.win_probability_scored_at,utc=True,format="mixed",errors="coerce")
c=c.merge(t.drop(columns=["win_probability_scored_at"]),on=["symbol","session"],how="left")
late=c.scored_at.notna()&(c.scored_at>c.generated_at.dt.tz_convert("UTC"))
c["wp_late"]=late; c["wp_pit"]=c.wp_raw.where(~late)
c=c.merge(px[["symbol","date","close","adt"]+[f"fwd_{N}" for N in H]].rename(columns={"date":"session"}),on=["symbol","session"],how="inner")
for k in ("p_red","p_hv"): c[k]=c[k].map({"true":1.0,"false":0.0,True:1.0,False:0.0})
c.to_pickle(f"{O}/panel.pkl")
print("runs",allruns,"rows",len(c),"sessions",c.session.nunique(),c.session.min().date(),c.session.max().date())
print("non-null:",{k:int(c[k].notna().sum()) for k in ["ml_score","confluence_score","technical_score","dl_score","cs_score","breakout_score","smart_money_score","screener_stock_score","pre","p_quality","p_red","p_hv","p_crowd","trend","vol","sector","fund","ml_bo","wp_raw","wp_pit","wp_cal","sig_raw","hv_20d","fwd_1","fwd_5","fwd_20"]})
def ic(d,s,N,minn=30): return A.session_ic(d,d[s],d[f"fwd_{N}"],min_n=minn)
print("REPRO no floor (stored: unified .0206/.0459, confl .0136/.0334, tech .0103/.0268, ml .016/.0343; run to 12-18)")
r=c[c.session<="2026-12-18"]
for s in ["unified_score","confluence_score","technical_score","ml_score","breakout_score","wp_raw"]:
    print(s,[ (round(ic(r,s,N).mean(),4),len(ic(r,s,N)),round(calibrated_nw(ic(r,s,N),N)["p_cal"],3)) for N in H])
