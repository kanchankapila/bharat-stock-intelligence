"""Early gainers at 09:30 and 20% circuit stocks, inside and outside the NiftyTrader screen. Read-only (AF-20270101-12).

    python study.py <cache folder outside the repo>     # one read of production and NSE's daily files, then offline

NOT pre-registered: the owner asked for it on 2027-01-01. The rules below were written before the first run, but three inputs were corrected after
results had been seen: rows on another split basis dropped before ranking, the 20% circuit read from the price, previous close and series from NSE.
Window: sessions from 2026-06-01 with 2,000 symbols at 09:15, 09:45 and 15:00 (June is backfilled, shown apart).
Inside = ever on the NiftyTrader 09:30 screen (stored from 2026-08-25, assumed for earlier days); outside = the rest.
Tradeable = Rs 5 cr average daily value over the 20 sessions before, series EQ that day; applied before ranking.
Lists: top 20 by move at 09:30 (close of the 09:15 bar against the previous close); stocks up 10% or more without a 2, 5 or 10% band, not F&O.
Buy the 09:45 open unless locked, sell the close of the 15:00 bar. 5% high only where the band allows more. 20% circuit = high 19.5 to 20.05%, not F&O.
Main number: outside top 20 after modelled cost, and before cost against the average tradeable outside stock."""
import sys,os,pickle,bisect,importlib.util,time,zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np,pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); R=os.path.abspath(HERE+"/../../.."); sys.path.insert(0,R+"/src/server")
sp=importlib.util.spec_from_file_location("st",R+"/research/out/live-screener-early-20261230/study.py"); st=importlib.util.module_from_spec(sp); sp.loader.exec_module(st)
q=st.q; cost=st.round_trip_cost_bps; H=sys.argv[1]; P=H+"/wide.pkl"
if not os.path.exists(P):
    x={}
    x["d"]=q("SELECT symbol,date AS d,open,high,low,close,volume FROM stock_ohlcv WHERE date>='2026-04-01' AND date<='2027-01-01' AND close>0 AND coalesce(is_suspect,0)=0")
    x["b"]=q("""SELECT symbol,(datetime AT TIME ZONE 'Asia/Kolkata')::date d,to_char(datetime AT TIME ZONE 'Asia/Kolkata','HH24:MI') t,open,high,low,close FROM intraday_ohlcv
      WHERE interval='15m' AND datetime>='2026-06-01' AND datetime<'2027-01-02' AND (datetime AT TIME ZONE 'Asia/Kolkata')::time IN ('09:15','09:45','15:00')""")
    x["m"]=q("SELECT symbol,trade_date d,pct_change pct FROM mover_snapshots WHERE source ~ '^ntlive_093[01]_market$'")
    x["u"]=q("SELECT symbol,date::date d,upper_circuit uc FROM mc_pricefeed_daily WHERE date::date>='2026-06-01' AND upper_circuit>0")
    x["f"]=q("SELECT symbol,fno_eligible fno FROM nse_stocks")
    x["s"]=q("SELECT symbol,date::date d,series FROM stock_delivery_volume WHERE date::date>='2026-06-01'")
    x["ca"]=q("""SELECT symbol,ex_date::date AS d FROM corporate_actions WHERE ex_date>='2026-05-20' AND lower(action_type) SIMILAR TO '%%(split|bonus|right|demerg)%%'
      UNION SELECT symbol,record_date::date FROM stock_corporate_action_history WHERE record_date>='2026-05-20' AND action_type IN ('split','bonus','rights','demerger')""",())
    pickle.dump(x,open(P,"wb"))
x=pickle.load(open(P,"rb"))


def nse_files(days):
    """NSE's daily files: previous close and series. Our own daily table lacks the 2026-11-08 session and our delivery table has no BE or BZ row."""
    from curl_cffi import requests as rq
    os.makedirs(H+"/nse_dl",exist_ok=True)
    def get(d):
        f=f"{H}/nse_dl/{d:%Y%m%d}.zip"
        if not os.path.exists(f):
            r=rq.get(f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip",impersonate="chrome",timeout=20); r.raise_for_status()
            open(f,"wb").write(r.content); time.sleep(.3)
        with zipfile.ZipFile(f) as z: t=pd.read_csv(z.open(z.namelist()[0]),usecols=["TckrSymb","SctySrs","ClsPric","PrvsClsgPric"])
        return t.rename(columns=dict(TckrSymb="symbol",SctySrs="ser",ClsPric="nc",PrvsClsgPric="npc")).assign(d=d)
    with ThreadPoolExecutor(4) as e: n=pd.concat(e.map(get,days))
    return n[n.ser.isin(["EQ","BE","BZ","SM","ST","SZ"])].drop_duplicates(["symbol","d"])


for k in ("d","b","m","u","s","ca"): x[k]["d"]=pd.to_datetime(x[k].d)
d=x["d"].sort_values(["symbol","d"]).drop_duplicates(["symbol","d"]); g=d.groupby("symbol"); d["pc"]=g.close.shift(1)
d["adt"]=(d.close*d.volume).groupby(d.symbol).transform(lambda s:s.rolling(20,min_periods=15).mean().shift(1))
b=x["b"].drop_duplicates(["symbol","d","t"]); n=b[b.open>0].groupby(["d","t"]).symbol.nunique().unstack(); days=sorted(n[(n>=2000).all(axis=1)].index)
print("sessions",len(days),str(days[0])[:10],str(days[-1])[:10],"| dropped",[str(i)[:10] for i in n.index[n['09:15'].fillna(0)>=2000] if i not in days])
N=nse_files(days); w=d[d.d.isin(days)].merge(N,on=["symbol","d"],how="left"); o=w.pc.copy(); w["pc"]=(w.npc*w.close/w.nc).where(w.npc.gt(0),w.pc); print("NSE matched",round(100*w.npc.notna().mean(),1),"% | previous close changed >0.5%:",int(((w.pc/o-1).abs()>.005).sum()),"top dates",w[(w.pc/o-1).abs()>.005].d.dt.strftime("%Y-%m-%d").value_counts().head(4).to_dict()); w=w[w.pc.gt(0)]
p=b.pivot(index=["symbol","d"],columns="t",values=["open","high","low","close"]); p.columns=[f"{a}{c}" for a,c in p.columns]
w=w.merge(p.reset_index(),on=["symbol","d"],how="left").merge(x["f"],on="symbol",how="left").merge(x["s"].drop_duplicates(["symbol","d"]),on=["symbol","d"],how="left").merge(x["u"].drop_duplicates(["symbol","d"]),on=["symbol","d"],how="left").merge(x["m"].drop_duplicates(["symbol","d"]),on=["symbol","d"],how="left")
bad=set()
for s,a in x["ca"].itertuples(index=False):
    i=bisect.bisect_left(days,a); bad|={(s,days[j]) for j in (i-1,i,i+1) if 0<=j<len(days)}
k=np.array([(a,c) in bad for a,c in zip(w.symbol,w.d)]); print("rows",len(w),"| corporate-action rows dropped",k.sum()); w=w[~k].reset_index(drop=True)
o9=w["close09:15"]; mm=(o9<w.low*.99)|(o9>w.high*1.01); print("split-basis mismatch rows dropped before ranking",int(mm.sum())); w=w[~mm].reset_index(drop=True)
w["in"]=w.symbol.isin(set(x["m"].symbol)); w["fno"]=w.fno.fillna(0).astype(int).eq(1)
r=(w.uc/w.pc-1)*100; w["band"]=np.select([r.between(a-.35,a+.35) for a in (2,5,10,20)],[2,5,10,20],default=0).astype(float); w.loc[w.band==0,"band"]=np.nan
w=w.sort_values(["symbol","d"]); w["band"]=w.groupby("symbol").band.transform(lambda s:s.ffill(limit=10).bfill(limit=25)); w.loc[w.fno,"band"]=np.nan
w["move"]=(w["close09:15"]/w.pc-1)*100; c=w[w.pct.notna()&w.move.notna()]; print("09:30 move vs screen's own: rows",len(c),"median abs gap",round((c.move-c.pct).abs().median(),3),"within 0.5",round(100*((c.move-c.pct).abs()<.5).mean(),1),"%")
w["T2T"]=w.ser.ne("EQ")&w.ser.notna()|w.series.isin(["BE","BZ","BT","ST","SZ","SM"]); print("series known",round(100*w.series.notna().mean(),1),"%",w.series.value_counts().head(6).to_dict())
up=(w.high/w.pc-1)*100; w["wide"]=w.fno|~w.band.isin([2,5]); w["hi5"]=(up>=5)&w.wide; w["c20"]=up.between(19.5,20.05)&~w.fno; w["c20cl"]=w.c20&(w.close/w.pc-1>=.195)
print("20% highs without a 20 band:",int((up.between(19.5,20.05)&~w.c20).sum()))
w["ok"]=(w.adt>=5e7)&~w.T2T&w.move.notna()
e,z=w["open09:45"],w["close15:00"]; lim=w.pc*(1+w.band/100)
w["locked"]=(w["high09:45"]<=w["low09:45"])|(e>=lim*.998)|(~w.fno&(e>=w.pc*1.196)); inr=lambda v:(v>=w.low*.99)&(v<=w.high*1.01)
w["nobar"]=~((e>0)&(z>0)); w["misbook"]=~w.nobar&~(inr(e)&inr(z))
w["r"]=np.where(w.ok&~w.nobar&~w.misbook&~w.locked,(z/e-1)*100,np.nan)
w["cs"]=w.adt.map(lambda v:100*cost(trade_type="intraday",adt=v) if v>=5e7 else np.nan); w["net"]=w.r-w.cs; w["lowexit"]=z<=w.pc*(1-w.band/100)*1.002
for a,m in (("in20",w["in"]),("out20",~w["in"])): w[a]=w.move.where(w.ok&m).groupby(w.d).rank(ascending=False,method="first").le(20)
w["b20"]=~w.fno&~w.band.isin([2,5,10]); w["circ"]=w.ok&w.b20&(w.move>=10)
T=lambda s:s.mean()/(s.std(ddof=1)/len(s)**.5)
def row(nm,v,base):
    v0=v; gd=v.groupby("d"); s=gd.net.mean().dropna(); s5=(gd.r.mean()-.5).dropna(); ex=(gd.r.mean()-base.groupby("d").r.mean()).dropna(); cl=v.assign(r=v.r.clip(-20,20)).groupby("d").r.mean().mean(); h=len(s)//2
    print(f"{nm:24s} n={len(v):6d} hi5={100*v[v.wide].hi5.mean():5.1f}% c20={100*v[v.b20].c20.mean():5.2f}% at0930={v.move.mean():+.2f} locked={int(v.locked.sum())} nobar={int(v.nobar.sum())} mis={int(v.misbook.sum())} lowexit={int((v.lowexit&v.r.notna()).sum())} priced={v.r.notna().sum()} fell={100*(v.r<0).sum()/max(1,v.r.notna().sum()):.0f}%\n{'':10s} gross={gd.r.mean().mean():+.3f} clip={cl:+.3f} cost={v.cs.mean():.2f} NET={s.mean():+.3f} (t {T(s):+.2f}, {len(s)}d, halves {s.iloc[:h].mean():+.2f}/{s.iloc[h:].mean():+.2f}) net@.50={s5.mean():+.3f} vsAvg={ex.mean():+.3f} (t {T(ex) if ex.std()>1e-9 else 0:+.2f}, halves {ex.iloc[:len(ex)//2].mean():+.2f}/{ex.iloc[len(ex)//2:].mean():+.2f})")
def block(t,w):
    print("\n=====",t,w.d.nunique(),"sessions"); I,O=w[w.ok&w["in"]],w[w.ok&~w["in"]]
    for nm,v,base in (("outside: all tradeable",O,O),("outside: TOP20 (MAIN)",O[O.out20],O),("inside: all tradeable",I,I),("inside: top20",I[I.in20],I),("20-band up>=10%, both",w[w.circ],w[w.ok&w.b20]),("  of which outside",w[w.circ&~w["in"]],O[O.b20])): row(nm,v,base)
block("ALL",w); block("JUNE ONLY",w[w.d<"2026-07-01"]); block("FROM JULY",w[w.d>="2026-07-01"])
print("\n== 5% highs (band>=10 or F&O)")
for nm,m in (("outside",~w["in"]),("inside",w["in"])):
    h=w[m&w.hi5]; t=h[h.ok]; L="out20" if nm=="outside" else "in20"
    print(nm,"stock-days",len(h),"stocks",h.symbol.nunique(),"| tradeable",len(t),"| on top20",int(t[L].sum()),"| down at 0930",int((t.move<0).sum()),"| all tradeable rows",int((m&w.ok).sum()),"| band5 share of group",round(100*(w[m].band<=5).mean(),1),"| avg stocks tradeable/day",round((m&w.ok).sum()/len(days)))
h5=w[(w.band==5)&(up>=4.8)]; print("5%-band stocks at own circuit: stock-days",len(h5),"tradeable",int(h5.ok.sum()))
print("\n== 20% circuit")
for nm,m in (("outside",~w["in"]),("inside",w["in"]),("both",w["in"]|True)):
    h=w[m&w.c20]; t=h[h.ok]
    print(nm,"hits",len(h),"stocks",h.symbol.nunique(),"closed there",int(h.c20cl.sum()),"| tradeable",len(t),"closed there",int(t.c20cl.sum()),"| on a top20",int((t.out20|t.in20).sum()),"| on top20 AND buyable at 0945",int(((t.out20|t.in20)&t.r.notna()).sum()),"| locked at 0945",int(t.locked.sum()),"| buyable",int(t.r.notna().sum()))
    print("   move at 0930:",pd.cut(t.move,[-99,0,2,5,10,19.5,99],right=False).value_counts(sort=False).tolist(),"[<0,0-2,2-5,5-10,10-19.5,19.5+] hindsight r mean",round(t.r.mean(),2))
l=w[w.out20|w.in20]; print("20-band list members",int(l.b20.sum()),"hit 20%",int(l.c20.sum()),"| 20-band tradeable",int((w.ok&w.b20).sum()),"hit",int((w.ok&w.c20).sum()))
print("\nby month main net:",w[w.out20].groupby("d").net.mean().groupby(lambda i:i.strftime("%Y-%m")).mean().round(2).to_dict())
print("check last10 inside top20 from screen's own pct overlap:",round(100*w[w.in20&(w.d>="2026-12-18")].pct.notna().mean(),1))
