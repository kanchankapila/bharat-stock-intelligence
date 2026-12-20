"""EXPLORATORY, after results: is the post-announcement drop more than ordinary pullback? Each event is compared with the 20
eligible stocks on the same date with the closest 5-session and 1-session run-up, volatility and traded value."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from db_compat import read_df
px = read_df("SELECT symbol, date::text AS date, open, close, volume FROM stock_ohlcv WHERE date >= '2020-10-01' AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0")
px['date'] = px.date.str[:10]; P = {c: px.pivot_table(index='date', columns='symbol', values=c) for c in ('open', 'close', 'volume')}
f = P['close'].notna().sum(axis=1) > 500; O, C, V = P['open'][f], P['close'][f], P['volume'][f]; D = list(C.index)
adt = (C * V).rolling(20, min_periods=10).mean(); EL = (adt >= 5e7) & (C >= 15)
r1, r5 = (C / C.shift(1) - 1) * 100, (C / C.shift(5) - 1) * 100; vol = (C / C.shift(1) - 1).rolling(20, min_periods=15).std() * 100
fo = read_df("SELECT DISTINCT symbol, substr(trade_date::text,1,7) AS m FROM stock_futures_eod_history"); FO = set(zip(fo.symbol, fo.m)); print('futures months', fo.m.min(), fo.m.max(), fo.m.nunique())
E = pd.read_csv('research/out/new-strategies-20261220/events.csv'); ES = {}
for s, d in zip(E.s, E.entry): ES.setdefault(s, []).append(D.index(d))
out = []
for s, entry, k in zip(E.s, E.entry, E.k):
    i = D.index(entry) - 1
    X = pd.DataFrame({'r1': r1.iloc[i], 'r5': r5.iloc[i], 'v': vol.iloc[i], 'a': np.log(adt.iloc[i])})[EL.iloc[i]].dropna()
    if s not in X.index: continue
    Z = X.clip(X.quantile(.01), X.quantile(.99), axis=1); Z = (Z - Z.mean()) / Z.std(); dist = ((Z - Z.loc[s]) ** 2).sum(axis=1).drop(s)
    dist = dist[[n for n in dist.index if not any(abs(j - i) < 40 for j in ES.get(n, []))]]; m = dist.nsmallest(20).index; rec = {'fo': (s, D[i][:7]) in FO, 'm': entry[:7], 'k': k, 'r5': X.r5[s], 'mr5': X.r5[m].mean()}
    for h in (5, 20):
        if i + 1 + h < len(D): r = ((O.iloc[i + 1 + h] / O.iloc[i + 1] - 1) * 100).clip(-40, 60); rec[h] = r[s] - r[m].mean()
    out.append(rec)
R = pd.DataFrame(out); print('run-up event', round(R.r5.mean(), 2), 'matched', round(R.mr5.mean(), 2), 'n', len(R))
def show(name, g):
    for h in (5, 20):
        x = g.dropna(subset=[h]).groupby('m')[h].mean(); print(f'{name:22s} {h:2d} sessions vs matched {x.mean():+.2f}% t {x.mean()/(x.std()/len(x)**.5):.2f} months {len(x)} events {len(g)} median {g[h].median():+.2f}')
show('all', R); B = R[R.k.str.contains('bonus')]; show('bonus', B); show('split only', R[R.k == 'split'])
mid = sorted(B.m.unique())[B.m.nunique() // 2]; show('bonus first half', B[B.m < mid]); show('bonus second half', B[B.m >= mid])
show('F&O names', R[R.fo]); show('not F&O', R[~R.fo]); show('F&O bonus', R[R.fo & R.k.str.contains('bonus')])
y = R.groupby(R.m.str[:4])[5].agg(['mean', 'size']).round(2); print('5 sessions by year', y.to_dict('index'))
x = R[5].dropna().sort_values(); print('without the 10 worst events', round(x.iloc[10:].mean(), 2), 'share negative', round((x < 0).mean(), 2))
