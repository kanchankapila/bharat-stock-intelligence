"""Runs docs/audits/2026-12-20-bonus-announcement-older-data-preregistration.md. Read-only. Usage: run.py <folder of NSE files>"""
import glob, io, os, sys, zipfile
import numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from db_compat import read_df
FOLDER = sys.argv[1]; cache = os.path.join(FOLDER, 'eq.pkl')
if not os.path.exists(cache):
    parts = []
    for f in sorted(glob.glob(FOLDER + '/*.zip')):
        z = zipfile.ZipFile(f); t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); t.columns = t.columns.str.strip()
        t = t[t.SERIES.str.strip() == 'EQ']
        parts.append(pd.DataFrame({'date': os.path.basename(f)[:10], 'symbol': t.SYMBOL.str.strip(), 'isin': t.ISIN.str.strip() if 'ISIN' in t else None,
                                   'open': t.OPEN.astype('float32'), 'close': t.CLOSE.astype('float32'), 'volume': t.TOTTRDQTY.astype('float32')}))
    pd.concat(parts, ignore_index=True).to_pickle(cache)
px = pd.read_pickle(cache); px = px[(px.open > 0) & (px.close > 0)].drop_duplicates(['date', 'symbol'])
O, C, V = (px.pivot(index='date', columns='symbol', values=c).astype('float32') for c in ('open', 'close', 'volume')); D = list(C.index); Da = np.array(D)
adt = (C * V).rolling(20, min_periods=10).mean(); EL = (adt >= 5e7) & (C >= 15)
d1 = C / C.shift(1) - 1; r1, r5 = d1 * 100, (C / C.shift(5) - 1) * 100; vol = d1.rolling(20, min_periods=15).std() * 100
jump = ((d1 < -.30) | (d1 > .40)).astype('int8').cumsum()   # raw prices: an ex-split day looks like a crash
print('sessions', len(D), D[0], D[-1], 'names', C.shape[1], 'longest gap days', int(pd.to_datetime(pd.Series(D)).diff().dt.days.max()))

ev = read_df("SELECT symbol, action_type, announce_date::text AS d FROM stock_corporate_action_history WHERE action_type IN ('bonus','split') AND announce_date BETWEEN '2011-01-01' AND '2020-12-31'")
ev['d'] = ev.d.str[:10]; kinds = ev.sort_values(['symbol', 'd']).groupby(['symbol', 'd']).action_type.agg(lambda s: '+'.join(sorted(set(s)))).reset_index()
keep, last = [], {}
for s, d, k in kinds.itertuples(index=False):
    if s in last and (pd.Timestamp(d) - pd.Timestamp(last[s])).days < 30: continue
    last[s] = d; keep.append((s, d, k))
ids = read_df("SELECT symbol, isin FROM nse_symbol_isin"); cur = ids.groupby('symbol').isin.agg(set).to_dict()
old = px.dropna(subset=['isin']).groupby('isin').symbol.agg(lambda x: sorted(set(x))).to_dict()
E, ES, drop = [], {}, {'not matched': 0, 'illiquid': 0}
for s, d, k in keep:
    i = int(np.searchsorted(Da, d, side='right')) - 1; row = C.iloc[i]
    names = [s] + [o for x in cur.get(s, ()) for o in old.get(x, ())]; n = next((x for x in names if x in row.index and pd.notna(row[x])), None)
    if n is None: drop['not matched'] += 1; continue
    ES.setdefault(n, []).append(i)
    if not EL.iloc[i][n]: drop['illiquid'] += 1; continue
    E.append((n, i, k))

def grade(pairs, events):
    out, why = [], {'own jump': 0, 'no window': 0}
    for s, i, k in pairs:
        if i + 6 >= len(D) or i < 21: why['no window'] += 1; continue
        rec = {'s': s, 'm': D[i + 1][:7], 'k': k}
        for h in (5, 20):
            if i + 1 + h >= len(D): continue
            clean = (jump.iloc[i + 1 + h] - jump.iloc[i - 20]) == 0
            X = pd.DataFrame({'r1': r1.iloc[i], 'r5': r5.iloc[i], 'v': vol.iloc[i], 'a': np.log(adt.iloc[i])})[EL.iloc[i] & clean].dropna()
            if s not in X.index: why['own jump'] += h == 5; continue
            Z = X.clip(X.quantile(.01), X.quantile(.99), axis=1); Z = (Z - Z.mean()) / Z.std(); dist = ((Z - Z.loc[s]) ** 2).sum(axis=1).drop(s)
            if events: dist = dist[[n for n in dist.index if not any(abs(j - i) < 40 for j in ES.get(n, []))]]
            m = dist.nsmallest(20).index; r = ((O.iloc[i + 1 + h] / O.iloc[i + 1] - 1) * 100).clip(-40, 60); rec[h] = r[s] - r[m].mean()
            if h == 5: rec['r5'], rec['mr5'] = X.r5[s], X.r5[m].mean()
        out.append(rec)
    return pd.DataFrame(out).dropna(subset=[5]), why
def t(g, h): x = g.dropna(subset=[h]).groupby('m')[h].mean(); return x.mean(), x.mean() / (x.std() / len(x) ** .5), len(x)
def show(name, g, h=5): a = t(g, h); print(f'{name:16s} {h:2d} sessions {a[0]:+.2f}% t {a[1]:.2f} months {a[2]} events {g[h].notna().sum()} median {g[h].median():+.2f} negative {(g[h] < 0).mean():.2f}')

rng = np.random.default_rng(1); pairs = []
while len(pairs) < len(E):
    i = int(rng.integers(21, len(D) - 7)); el = EL.columns[EL.iloc[i]]; pairs.append((el[int(rng.integers(len(el)))], i, 'random'))
show('RANDOM CONTROL', grade(pairs, False)[0])
R, why = grade(E, True); print('announcements', len(keep), drop, 'graded', len(R), why, '| run-up', round(R.r5.mean(), 2), 'matched', round(R.mr5.mean(), 2))
show('PRIMARY all', R); a, b = R[R.m < '2016'], R[R.m >= '2016']; show('2011-2015', a); show('2016-2020', b)
m = t(R, 5); print('VERDICT', 'VOID (<100)' if len(R) < 100 else 'PASS' if m[1] <= -1.65 and t(a, 5)[0] < 0 and t(b, 5)[0] < 0 else 'FAIL')
show('descriptive', R, 20); show('bonus', R[R.k.str.contains('bonus')]); show('split only', R[R.k == 'split'])
print('by year', R.groupby(R.m.str[:4])[5].agg(['mean', 'size']).round(2).to_dict('index'))
