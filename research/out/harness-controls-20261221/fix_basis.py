"""Data defect: count dividend-basis steps against raw exchange closes, and cache a repaired copy for a re-grade. Usage: fix_basis.py <cache dir>"""
import sys, numpy as np, pandas as pd
S = sys.argv[1]; o = pd.read_pickle(S + '/ohlcv.pkl'); b = pd.read_pickle(S + '/bhav.pkl')
for c in ('open', 'high', 'low', 'close', 'volume'): o[c] = pd.to_numeric(o[c]).astype(float)
b['raw'] = pd.to_numeric(b.close).astype(float); b = b.drop_duplicates(['symbol', 'date'])
m = o.merge(b[['symbol', 'date', 'raw']], on=['symbol', 'date'], how='left').sort_values(['symbol', 'date'])
m['k'] = (m.close / m.raw).where(m.sus == 0); m['k'] = m.groupby('symbol').k.ffill(); g = m.groupby('symbol').k
st = m.k / g.shift(1) - 1; nx = g.shift(-1) / m.k - 1; small = lambda x: x.abs().between(.001, .15)
one = small(st) & small(nx) & (((1 + st) * (1 + nx) - 1).abs() < .001)
print('bars with a small false step in:', int(small(st).sum()), '; single odd bars (step out and straight back):', int(one.sum()), 'in', m[one].symbol.nunique(), 'names')
print('   single odd bars by year', m[one].groupby(m.date.str[:4]).size().to_dict(), 'worst dates', m[one].groupby('date').size().nlargest(6).to_dict())
seam = small(st) & (m.date == '2025-05-12'); print('2025-05-12: names stepping', int(seam.sum()), 'mean step %', round(st[seam].mean() * 100, 2))
off = (m.k - 1).abs().between(.001, .15) & (m.date >= '2025-05-12'); print('bars from 2025-05-12 on, 0.1-15% off raw:', int(off.sum()), 'in', m[off].symbol.nunique(), 'names')
m['s'] = np.log1p(st.where(small(st), 0)).fillna(0); tot = m.groupby('symbol').s.transform('sum'); adj = np.exp(tot - m.groupby('symbol').s.cumsum())
for c in ('open', 'high', 'low', 'close'): m[c] = m[c] * adj
m['date'] = m.date.astype(str); m[['symbol', 'date', 'open', 'high', 'low', 'close', 'volume', 'sus']].to_pickle(S + '/fixed/ohlcv.pkl')
