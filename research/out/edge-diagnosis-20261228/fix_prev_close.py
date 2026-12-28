"""The two December studies chained returns on NSE's previous close, which is raw on split and bonus days. This writes the caches their own run.py reads, with that
corrected, so the original scripts can be re-run unchanged. Usage: fix_prev_close.py <folder with shares.pkl, factors.pkl> <output folder>"""
import sys, numpy as np, pandas as pd
T, OUT = sys.argv[1:3]
x = pd.read_pickle(T + '/shares.pkl')[['date', 'symbol', 'pc', 'o', 'h', 'l', 'c', 'v', 'val']]; x['date'] = x.date.astype(str); x['symbol'] = x.symbol.astype(str); x = x[(x.pc > 0) & (x.o > 0) & (x.c > 0)].drop_duplicates(['date', 'symbol'])
f = pd.read_pickle(T + '/factors.pkl'); f['factor'] = f.factor.astype(float); f = f[f.factor > 0].groupby(['symbol', 'date'], as_index=False).factor.prod(); k = x[['symbol', 'date']].merge(f, on=['symbol', 'date'], how='left').factor.fillna(1).values
near = (k != 1) & (np.abs(np.log(x.o / (x.pc * k))) < np.abs(np.log(x.o / x.pc))); pc = np.where(near, x.pc * k, x.pc); cut = (x.o / pc < .795) | (x.o / pc > 1.3); x['pc'] = np.where(cut, x.o, pc).astype('float32'); print('recorded adjustments', int(near.sum()), 'restarted at the open', int(cut.sum()), 'rows', len(x))
x.rename(columns={'o': 'open', 'c': 'close'})[['date', 'symbol', 'pc', 'open', 'close', 'val']].to_pickle(OUT + '/deep.pkl')
x = x[(x.h > 0) & (x.l > 0)].rename(columns={'v': 'vol'})[['date', 'symbol', 'pc', 'o', 'h', 'l', 'c', 'vol', 'val']]; x.sort_values(['symbol', 'date']).reset_index(drop=True).to_pickle(OUT + '/ohlc.pkl')
