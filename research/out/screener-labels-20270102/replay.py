"""Rules fixed before running: 2026-12-13 harness, old_arm only, before = live labels, after = live + CSV corrections.
HARMFUL if either half has t <= -2; LOW-DATA under 20 dates. Shared MoneyControl ids are dropped by the harness."""
# Run 2027-01-02 before the labels were applied; the live labels now equal the corrections, so a rerun compares them with themselves.
import csv, datetime as dt, json, sys
import numpy as np, pandas as pd
sys.path[:0]=["scripts","src/server"]
import screener_membership_replay as R, screener_features_fetcher as F
from db_compat import connect
SINCE,UNTIL,COST=dt.date(2026,9,1),dt.date(2026,12,30),0.32
SIG={"bullish":2.0,"neutral":1.0,"bearish":0.0}
fix={(r['source'],r['screener_id']):r['corrected_bias'] for r in csv.DictReader(open('src/server/config/screener_bias_corrections.csv',encoding='utf-8'))}
con=connect(); con.execute("SET TRANSACTION READ ONLY"); con.execute("SET LOCAL statement_timeout='300s'")
ep=R.attach_last_seen(R.drop_shared(R.load_episodes(con,SINCE),R.shared_screener_ids(con)),R.load_last_seen(con))
px=pd.DataFrame([tuple(r) for r in con.execute("SELECT symbol,date::date,open,close,volume FROM stock_ohlcv WHERE date>=? AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0",((SINCE-dt.timedelta(days=60)).isoformat(),)).fetchall()],columns=["symbol","date","open","close","volume"])
px["date"]=pd.to_datetime(px["date"]).dt.date; px=px.sort_values(["symbol","date"])
px["adt"]=(px["close"]*px["volume"]).groupby(px["symbol"]).transform(lambda x:x.rolling(20,min_periods=20).mean())/1e7
px["next"]=px.groupby("symbol")["date"].shift(-1)
ses=sorted(px["date"].unique()); by={d:g.set_index("symbol") for d,g in px.groupby("date")}
base=F._name_to_signal; rows=[]
for i,day in enumerate(ses[:-1]):
    if not SINCE<=day<=UNTIL: continue
    meta=F.load_screener_meta(con,as_of=day.isoformat())
    chg={k:fix[k] for k in meta if k in fix and meta[k]["sentiment"]!=fix[k]}
    names={meta[k]["name"]:b for k,b in chg.items()}
    after_meta={k:({**m,"sentiment":chg[k]} if k in chg else m) for k,m in meta.items()}
    mem=R.old_arm(ep,day)
    F._name_to_signal=base; b=R.features(mem,meta,F.compute_features)
    F._name_to_signal=lambda n:SIG[names[n]] if n in names else base(n); a=R.features(mem,after_meta,F.compute_features)
    F._name_to_signal=base
    e=by[ses[i+1]]; adt=by[day]["adt"]; r=(e["close"]/e["open"]-1)*100
    p=pd.DataFrame({"ret":r,"adt":adt,"b":b["screener_momentum_score"],"a":a["screener_momentum_score"]}).dropna()
    p=p[(p.adt>=1)&(p.ret.abs()<=40)]
    if len(p)<50: continue
    rows.append({"d":str(day),"n":len(p),"chg":int((p.a!=p.b).sum()),"lists":len(chg),"b":p.b.corr(p.ret,method="spearman"),"a":p.a.corr(p.ret,method="spearman"),
      "tb":p.nlargest(50,"b").ret.mean()-p.ret.mean()-COST,"ta":p.nlargest(50,"a").ret.mean()-p.ret.mean()-COST})
con.rollback()
d=[x["a"]-x["b"] for x in rows]; h=len(d)//2
print(json.dumps({"dates":len(rows),"lists":rows[-1]["lists"],"mean_changed":np.mean([x["chg"] for x in rows]),"mean_n":np.mean([x["n"] for x in rows]),
 "before":R.paired_stats([x["b"] for x in rows]),"after":R.paired_stats([x["a"] for x in rows]),"delta":R.paired_stats(d),"half1":R.paired_stats(d[:h]),"half2":R.paired_stats(d[h:]),"top50_delta":R.paired_stats([x["ta"]-x["tb"] for x in rows])},indent=1,default=float))
