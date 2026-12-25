"""READ-ONLY. Re-label the 22 Dec 2026 ranking with the pre-93c9f802 pattern weights on that session's scan.

From the repo root: backend-python/venv/Scripts/python.exe research/out/learned-weights-20261222/labels_20261222.py <d22.json>
"""
import json,os,sys
os.environ["PGOPTIONS"]="-c default_transaction_read_only=on"
sys.path.insert(0,"src/server")
import numpy as np
from db_compat import connect
import unified_ranker as U
con=connect(); d={r["s"]:r for r in json.load(open(sys.argv[1]))}
q=lambda s,p=():[dict(r) for r in con.execute(s,p).fetchall()]
ses=[str(r["d"])[:10] for r in q("SELECT DISTINCT date d FROM technical_signals WHERE date<='2026-12-22' ORDER BY d DESC LIMIT 4")]
rows=q("SELECT symbol,date::text d,signal_score s FROM technical_signals WHERE date>=? AND date<='2026-12-22'",(ses[-1],))
H=q("SELECT * FROM unified_recommendations_history WHERE generated_at::date='2026-12-22'")
def tech(kind):
    g={}
    for r in rows:
        v=float(r["s"] or 0)
        if r["d"][:10]=="2026-12-22" and r["symbol"] in d:
            x=d[r["symbol"]]
            if kind!="stored": v=x[kind]
            # the scan drops a stock under 2 unless its news is meaningful; it is then stored as 0
            if kind!="stored" and v<2 and not x["news"]: v=0.0
        g.setdefault(r["symbol"],[]).append(v)
    return U._normalize_to_100({k:sum(v)/len(v) for k,v in g.items()})
T={k:tech(k) for k in("stored","a","b")}
print("sessions",ses,"ranked",len(H))
h=[r for r in H if r["technical_score"] is not None and r["confluence_score"] is not None]
pre=np.array([r["penalties"]["pre_penalty_score"] for r in h]); t=np.array([r["technical_score"] for r in h]); c=np.array([r["confluence_score"] for r in h])
for k in T: 
    e=np.array([abs(T[k].get(r["symbol"],-99)-r["technical_score"]) for r in h]); print("technical_score vs published",k,"within 1 pt:",f"{(e<=1).mean():.1%}","median err",round(float(np.median(e)),2))
A=np.c_[t,c,np.ones(len(h))]; w,_,_,_=np.linalg.lstsq(A,pre,rcond=None); fit=np.abs(A@w-pre)
print("blend weights tech/conf/const",w.round(4),"| rows reproduced within 0.1:",f"{(fit<=.1).mean():.1%}")
bad=[r["symbol"] for r,f in zip(h,fit) if f>.1][:8]; print("unexplained e.g.",bad)
out=[]
for r in h:
    s=r["symbol"]
    if s not in T["a"]: continue
    dt=T["b"][s]-T["a"][s]                       # old weights minus live code, on the same inputs
    m=r["unified_score"]/r["penalties"]["pre_penalty_score"]
    new=r["unified_score"]; old=min(100,max(0,(r["penalties"]["pre_penalty_score"]+w[0]*dt)*m))
    base=U._classify(new,1,0); was=U._classify(old,1,0)
    if base==was: continue
    if abs(T["stored"].get(s,-99)-r["technical_score"])>1: print("  poorly reproduced:",s)
    held=r["classification"]!=base               # another rule already overrode the score's label
    out.append((s,r["classification"],r["classification"] if held else was,round(old,1),new,round(dt,1),held,r["penalties"]["high_vol"] or r["penalties"]["red_flag"]))
print("score label crosses a cut-off:",len(out),"| published label overridden by another rule, so unchanged:",sum(o[6] for o in out))
side=lambda x:"Buy" if "Buy" in x else "Sell" if "Sell" in x else "Hold"
ch=[o for o in out if not o[6]]
from collections import Counter
print(Counter((side(o[2])+" -> "+side(o[1])) for o in ch)); print(Counter((o[2]+" -> "+o[1]) for o in ch))
for o in sorted(ch,key=lambda o:(side(o[2]),side(o[1]),-o[4])):
    if side(o[1])!=side(o[2]): print("  ",*o[:6],"veto" if o[7] else "")
u={r["symbol"] for r in q("SELECT symbol FROM unified_recommendations")}
print("of the side changes, in the served list:",sum(1 for o in ch if side(o[1])!=side(o[2]) and o[0] in u), "| abs score move median / max:",)
mv=np.array([abs(w[0]*(T["b"][r["symbol"]]-T["a"][r["symbol"]])) for r in h if r["symbol"] in T["a"]]); print(np.median(mv).round(2),mv.max().round(2),"moved over 1 pt:",int((mv>1).sum()),"of",len(mv))
con.close()
