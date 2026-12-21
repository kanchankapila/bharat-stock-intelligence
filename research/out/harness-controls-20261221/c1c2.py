"""C1 prices vs bhavcopy; C2 our momentum book vs the listed Nifty200 Momentum 30 ETF. Usage: c1c2.py <cache dir>"""
import sys, numpy as np, pandas as pd
S = sys.argv[1]; o = pd.read_pickle(S + '/ohlcv.pkl'); b = pd.read_pickle(S + '/bhav.pkl')
for d in (o, b):
    for c in d.columns:
        if c not in ('symbol', 'date', 'series'): d[c] = pd.to_numeric(d[c], errors='coerce').astype('float64')
b = b.sort_values('date').drop_duplicates(['symbol', 'date'])
sess = np.array(sorted(b.date.unique())); pos = {d: i for i, d in enumerate(sess)}
b = b.sort_values(['symbol', 'date']); b['adt'] = b.groupby('symbol').val.rolling(20, min_periods=10).median().reset_index(level=0, drop=True)
o = o.sort_values(['symbol', 'date']); o['k'] = o.date.map(pos); g = o.groupby('symbol')
o['r'] = o.close / g.close.shift(1) - 1; o['adj'] = (o.k - g.k.shift(1)) == 1; o['psus'] = g.sus.shift(1)
m = o[o.adj & (o.sus == 0) & (o.psus == 0)].merge(b[['symbol', 'date', 'pc', 'close', 'adt']].rename(columns={'close': 'bc'}), on=['symbol', 'date'])
m = m[m.adt >= 5e7]; m['br'] = m.bc / m.pc - 1; m['d'] = (m.r - m.br).abs()
print('C1 name-days', len(m), 'within 0.1pp', round((m.d <= .001).mean() * 100, 3), '% ; >1pp', round((m.d > .01).mean() * 100, 4), '% ; >5pp', int((m.d > .05).sum()))
m['y'] = m.date.str[:4]; print('   by year, % within 0.1pp', (m.assign(k=m.d <= .001).groupby('y').k.mean() * 100).round(2).to_dict())
big = m[m.d > .05]; print('   >5pp: median raw |r|', round(big.r.abs().median(), 3), 'median bhav |r|', round(big.br.abs().median(), 3), 'names', big.symbol.nunique())
print('   mean daily return, pp: ours', round(m.r.mean() * 100, 4), 'exchange', round(m.br.mean() * 100, 4))
mis = m[m.d > .001].assign(mo=lambda d: d.date.str[:7]); print('   mismatch name-days by month', mis[mis.y >= '2025'].groupby('mo').size().to_dict())
print('   worst dates', mis[mis.y >= '2025'].groupby('date').size().nlargest(12).to_dict())
mis.to_pickle(S + '/mis.pkl')
# C2
C = o[o.sus == 0].pivot(index='date', columns='symbol', values='close').reindex(sess).ffill(limit=5)
V = b.pivot(index='date', columns='symbol', values='val').reindex(sess); A = V.rolling(126, min_periods=100).median()
etfs = {'MOMOMENTUM', 'NIFTYBEES'}; R = C.pct_change(fill_method=None)
isetf = [c for c in C.columns if c.endswith(('BEES', 'ETF', 'IETF', 'GOLD', 'LIQUID')) or c.startswith(('NIFTY', 'MOM', 'LIQUID', 'SENSEX', 'INDIAVIX'))]
C = C.drop(columns=[c for c in isetf if c in C]); days = pd.Series(sess); ym = days.str[:7]
reb = [i for i in range(len(sess) - 1) if ym[i] != ym[i + 1] and ym[i][5:] in ('06', '12') and i >= 252]
w, book = {}, pd.Series(np.nan, index=sess)
for n, i in enumerate(reb):
    top = A.iloc[i].drop(labels=[c for c in isetf if c in A.columns], errors='ignore').nlargest(200).index.intersection(C.columns)
    c = C[top]; sd = R[top].iloc[i - 251:i + 1].std(); z = 0
    for lb in (126, 252):
        x = (c.iloc[i - 21] / c.iloc[max(i - 21 - lb, 0)] - 1) / sd; z = z + (x - x.mean()) / x.std()
    pick = z.dropna().nlargest(30).index; j = reb[n + 1] if n + 1 < len(reb) else len(sess) - 1
    p = C[pick].iloc[i:j + 1]; v = (p / p.iloc[0]).mean(axis=1); book.iloc[i + 1:j + 1] = (v / v.shift(1) - 1).iloc[1:].values
e = b[b.symbol.isin(etfs)].assign(r=lambda d: d.close / d.pc - 1).pivot(index='date', columns='symbol', values='r').reindex(sess)
print('C2 ETF one-day moves beyond 12%:', e[(e.abs() > .12).any(axis=1)].to_dict('index'))
# AMENDMENT after first run: bhavcopy prev_close is not adjusted for ETF unit splits, so ETF split days are dropped
e = e.mask(e.abs() > .12)
z = pd.DataFrame({'ours': book, 'etf': e.MOMOMENTUM, 'nifty': e.NIFTYBEES}).dropna(); wk = np.arange(len(z)) // 5
W = (1 + z).groupby(wk).prod() - 1; xo, xe = W.ours - W.nifty, W.etf - W.nifty
print('   weeks', len(W), 'corr total', round(W.ours.corr(W.etf), 3), 'corr EXCESS over NIFTYBEES', round(xo.corr(xe), 3))
for lag in (4, 12):
    k = np.arange(len(z)) // (5 * lag); Q = (1 + z).groupby(k).prod() - 1; print(f'   {lag}-week corr of excess', round((Q.ours - Q.nifty).corr(Q.etf - Q.nifty), 3))
tot = ((1 + z).prod() - 1) * 100; print('   total return %', z.index[0], z.index[-1], tot.round(1).to_dict())
print('   by year %', ((1 + z).groupby(z.index.str[:4]).prod().sub(1) * 100).round(1).to_dict('index'))
for s in ('MOMOMENTUM', 'HDFCMOMENT', 'MOM100', 'MOVALUE', 'MOLOWVOL', 'HDFCLOWVOL', 'LOWVOLIETF', 'ALPHA', 'ALPL30IETF', 'QUAL30IETF', 'NV20BEES', 'VAL30IETF', 'JUNIORBEES'):
    x = b[b.symbol.isin([s, 'NIFTYBEES'])].assign(r=lambda d: d.close / d.pc - 1).pivot(index='date', columns='symbol', values='r').dropna(); x = x[(x.abs() < .12).all(axis=1)]; ex = x[s] - x.NIFTYBEES
    ew = ex.groupby(np.arange(len(ex)) // 5).sum(); print(f"   {s:11s} from {x.index[0]} ann excess over NIFTYBEES {ex.mean()*252*100:6.1f}%  t {ew.mean()/ew.std()*len(ew)**.5:5.2f}  max|r| {x[s].abs().max():.2f}")
