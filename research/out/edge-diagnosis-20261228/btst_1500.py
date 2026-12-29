"""Why does the 15:00 row of check_btst.py differ from December? Same rule; old v corrected previous close, by month and by date, and locked stocks apart. Read-only.

Usage: btst_1500.py <folder with fixed/ohlc.pkl> <December's ohlc.pkl>"""
import sys, numpy as np, pandas as pd, os
S=sys.argv[1]; OLD=sys.argv[2]
sys.path[:0]=['src/server','research/out/instagram-strategies-20261221']
from db_compat import read_df
from run import COST
kp=S+'/known.pkl'
if not os.path.exists(kp):
    k=read_df("""SELECT symbol, d::text AS date, last(close,datetime) FILTER (WHERE t<'15:00' AND close IS NOT NULL) px1500, max(high) FILTER (WHERE t<'15:00') hi, min(low) FILTER (WHERE t<'15:00') lo,
      sum(volume) FILTER (WHERE t<'15:00') v, min(open) FILTER (WHERE t='15:00') buy
      FROM (SELECT *, (datetime AT TIME ZONE 'Asia/Kolkata')::date d, (datetime AT TIME ZONE 'Asia/Kolkata')::time t FROM intraday_ohlcv WHERE interval='15m' AND datetime>='2025-12-01') q WHERE t<'15:15'
      GROUP BY symbol,d HAVING min(least(open,low,close))>0 AND max(high)/min(least(open,low,close))<=1.45""")
    for c in ['px1500','hi','lo','v','buy']: k[c]=k[c].astype(float)
    k.to_pickle(kp)
known=pd.read_pickle(kp)
def t(s): return s.mean()/s.std()*len(s)**.5 if len(s)>2 else float('nan')
def show(s,l):
    d=s.groupby('date').ex.mean(); m=s.groupby(s.date.str[:7]).ex.mean()
    print(f'{l:46s} n {len(s):4d} dates {len(d):3d} net {100*s.net.mean():6.2f} ex {100*s.ex.mean():6.2f} t(date) {t(d):5.2f} t(month) {t(m):5.2f} months {len(m)}')
for name,path in (('December cache, raw previous close',OLD),('corrected previous close',S+'/fixed/ohlc.pkl')):
    px=pd.read_pickle(path); px=px[px.date>='2024-01-01'].reset_index(drop=True); g=px.groupby('symbol',sort=False)
    adt=g.val.transform(lambda s:s.rolling(20,min_periods=15).mean()); vma=g.vol.transform(lambda s:s.rolling(20).mean())
    px['el']=(adt>=5e7)&(px.c>=15)&(g.cumcount()>=251)
    px['ov']=g.o.shift(-1)/g.pc.shift(-1)-1; px['c1']=g.o.shift(-1)
    bench=px[px.el].groupby('date').ov.apply(lambda s:s.clip(-.4,.4).mean())
    px['el_prev']=g.el.shift(1); px['vma_prev']=vma.groupby(px.symbol).shift(1)
    k=known.merge(px[['symbol','date','c','h','pc','ov','el_prev','vma_prev']],on=['symbol','date']).dropna(subset=['buy','ov','vma_prev'])
    k=k[(k.el_prev==True)&((k.buy/k.c-1).abs()<.15)]
    s=k[(k.px1500/k.pc-1>=.03)&(k.hi>k.lo)&(k.hi-k.px1500<=.05*(k.hi-k.lo))&(k.v>=2*k.vma_prev)].copy()
    s['net']=(1+s.ov)*s.c/s.buy-1-COST; s['ex']=s.net-bench.reindex(s.date).values
    up=s.buy/s.pc-1; lock=(s.buy>=s.hi*.9999)&np.any([(up-b).abs()<.0015 for b in (.05,.10,.20)],axis=0)
    print(name,'last date',px.date.max()); show(s,'  all'); show(s[~lock],'  can be bought at 15:00'); show(s[lock],'  locked at the limit at 15:00')
    f=s[~lock]; show(f[f.date<='2026-12-18'],'  buyable, to 18 Dec'); show(f[f.date>='2026-06-15'],'  buyable, real coverage only (15 Jun on)')
    print('  by month', {m:(len(x),round(100*x.ex.mean(),2)) for m,x in f.groupby(f.date.str[:7])})
    top=f.ex.sort_values(ascending=False); print('  buyable without its 5 best trades: ex %.2f; median net %.2f; win %.1f%%'%(100*top[5:].mean(),100*f.net.median(),100*(f.net>0).mean()))
