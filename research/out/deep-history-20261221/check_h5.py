"""Read-only diagnostic of the H5 pass: median basket, trimmed days, NIFTY50 over the same windows. Usage: check_h5.py <cache folder>"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, 'src/server'); from db_compat import read_df
px = pd.read_pickle(os.path.join(sys.argv[1], 'deep.pkl')); px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].drop_duplicates(['date', 'symbol'])
C = px.pivot(index='date', columns='symbol', values='close'); PC = px.pivot(index='date', columns='symbol', values='pc'); V = px.pivot(index='date', columns='symbol', values='val')
D = np.array(C.index); R = C / PC - 1; adt = V.rolling(20, min_periods=15).mean(); el = ((adt >= 5e7) & (C >= 15)).shift(1, fill_value=False)
rd = R.where(el)
series = {'ew_mean': rd.mean(axis=1) * 100, 'ew_median': rd.median(axis=1) * 100, 'ew_trim': rd.clip(-.2, .2).mean(axis=1) * 100}
nf = read_df("SELECT date::text AS date, close FROM stock_ohlcv WHERE symbol='NIFTY50' AND is_suspect=0 ORDER BY date"); nf['r'] = nf.close.pct_change() * 100
series['nifty50'] = nf.set_index('date').r
mon = pd.Series(D).str[:7].values
def window(s, lo, hi):
    s = s.reindex(D); out = []; last = [i for i in range(len(D) - 1) if mon[i] != mon[i + 1]]
    for k, i in enumerate(last[:-1]):
        nxt = last[k + 1]
        if i < 252 or D[i] < lo or D[i] > hi or i + 3 > nxt: continue
        days = [i, i + 1, i + 2, i + 3]; other = [d for d in range(i + 1, nxt + 1) if d not in days]
        if s.iloc[days].isna().any(): continue
        out.append(s.iloc[days].sum() - 4 * s.iloc[other].mean())
    x = pd.Series(out, dtype=float).dropna(); return (len(x), x.mean(), x.mean() / (x.std() / len(x) ** .5)) if len(x) > 2 else (len(x), np.nan, np.nan)
for name, s in series.items():
    print(name, {f'{lo[:4]}-{hi[:4]}': tuple(round(float(v), 2) for v in window(s, lo, hi)) for lo, hi in (('2011-01', '2020-12-31'), ('2021-01', '2026-12-31'), ('2011-01', '2026-12-31'))})
pos = pd.DataFrame({'r': series['ew_mean'].reindex(D).values, 'm': mon}); pos['k'] = pos.groupby('m').cumcount() + 1; pos['kb'] = pos.groupby('m').cumcount(ascending=False) + 1
print('mean daily % by session from month end (1=last):', pos.groupby('kb').r.mean().head(6).round(3).to_dict()); print('by session from month start:', pos.groupby('k').r.mean().head(6).round(3).to_dict()); print('all days', round(pos.r.mean(), 3))
