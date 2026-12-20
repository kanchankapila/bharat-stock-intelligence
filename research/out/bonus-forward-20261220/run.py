"""Forward test frozen in docs/audits/2026-12-20-bonus-caution-forward-preregistration.md. Read-only. --since is for checking the script only."""
import argparse, sys
import numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from db_compat import read_df
ap = argparse.ArgumentParser(); ap.add_argument('--since', default='2026-12-21'); since = ap.parse_args().since
start = (pd.Timestamp(since) - pd.Timedelta(days=120)).strftime('%Y-%m-%d')
px = read_df("SELECT symbol, date::text AS date, open, close, volume FROM stock_ohlcv WHERE date >= ? AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0", (start,))
px['date'] = px.date.str[:10]; O, C, V = (px.pivot_table(index='date', columns='symbol', values=c) for c in ('open', 'close', 'volume'))
f = C.notna().sum(axis=1) > 500; O, C, V = O[f], C[f], V[f]; D = list(C.index); Da = np.array(D)
adt = (C * V).rolling(20, min_periods=10).mean(); EL = (adt >= 5e7) & (C >= 15)
d1 = C / C.shift(1) - 1; r1, r5 = d1 * 100, (C / C.shift(5) - 1) * 100; vol = d1.rolling(20, min_periods=15).std() * 100
ev = read_df("SELECT symbol, announce_date::text AS d FROM stock_corporate_action_history WHERE action_type IN ('bonus','split') AND announce_date >= ?", (since,))
ES, keep, last = {}, [], {}
for s, d in sorted({(s, d[:10]) for s, d in ev.itertuples(index=False)}):
    if s in last and (pd.Timestamp(d) - pd.Timestamp(last[s])).days < 30: continue
    last[s] = d; i = int(np.searchsorted(Da, d, side='right')) - 1
    if i >= 20 and s in C.columns: ES.setdefault(s, []).append(i); keep.append((s, i))
out = []
for s, i in keep:
    if i + 6 >= len(D) or not EL.iloc[i][s]: continue
    X = pd.DataFrame({'r1': r1.iloc[i], 'r5': r5.iloc[i], 'v': vol.iloc[i], 'a': np.log(adt.iloc[i])})[EL.iloc[i]].dropna()
    if s not in X.index: continue
    Z = X.clip(X.quantile(.01), X.quantile(.99), axis=1); Z = (Z - Z.mean()) / Z.std(); dist = ((Z - Z.loc[s]) ** 2).sum(axis=1).drop(s)
    m = dist[[n for n in dist.index if not any(abs(j - i) < 40 for j in ES.get(n, []))]].nsmallest(20).index
    r = ((O.iloc[i + 6] / O.iloc[i + 1] - 1) * 100).clip(-40, 60)
    if pd.notna(r[s]): out.append((D[i + 1][:7], r[s] - r[m].mean()))
R = pd.DataFrame(out, columns=['m', 'x']); x = R.groupby('m').x.mean()
print(f'announcements {len(keep)} graded {len(R)} months {len(x)} since {since}')
if len(x) > 2:
    t = x.mean() / (x.std() / len(x) ** .5); print(f'5 sessions vs matched {x.mean():+.2f}% t {t:.2f} median {R.x.median():+.2f} negative {(R.x < 0).mean():.2f}')
    print('VERDICT', ('PASS' if t <= -1.65 and x.mean() <= -0.5 else 'FAIL') if len(R) >= 100 else f'wait ({len(R)}/100)')
