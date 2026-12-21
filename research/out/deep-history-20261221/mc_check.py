"""Does MoneyControl's December average for a name match our chained prices? Usage: mc_check.py <cache folder>"""
import sys, os, numpy as np, pandas as pd
px = pd.read_pickle(os.path.join(sys.argv[1], 'deep.pkl')); px = px[(px.close > 0) & (px.pc > 0)].drop_duplicates(['date', 'symbol'])
C = px.pivot(index='date', columns='symbol', values='close'); PC = px.pivot(index='date', columns='symbol', values='pc'); R = np.log(C / PC)
L = R.fillna(0).cumsum().where(R.notna().cummax()).ffill(); mon = pd.Series(C.index).str[:7].values
last = {}; [last.__setitem__(m, i) for i, m in enumerate(mon)]
for sym, mcavg, mcn in (('INOXWIND', 3.74, 12), ('PGEL', 10.12, 16), ('ADANIGREEN', 1.81, 9), ('GALLANTT', 11.93, 18), ('IREDA', 12.18, 4)):
    if sym not in L: print(sym, 'not in our prices'); continue
    v = []
    for y in range(2005, 2026):
        a, b = last.get(f'{y}-11'), last.get(f'{y}-12')
        if a is None or b is None or np.isnan(L[sym].iloc[a]) or np.isnan(L[sym].iloc[b]): continue
        v.append((np.exp(L[sym].iloc[b] - L[sym].iloc[a]) - 1) * 100)
    print(sym, 'ours: Decembers', len(v), 'mean', round(np.mean(v), 2) if v else None, '| MoneyControl: years', mcn, 'mean', mcavg)
