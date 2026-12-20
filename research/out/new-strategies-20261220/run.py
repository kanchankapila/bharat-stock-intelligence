"""Runs docs/audits/2026-12-20-new-strategy-tests-preregistration.md. Read-only."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from db_compat import read_df
from signal_eval import holm
from scipy import stats
COST = 0.30
t0 = time.time()
px = read_df("SELECT symbol, date::text AS date, open, close, volume FROM stock_ohlcv WHERE date >= '2020-10-01' AND COALESCE(is_suspect,0)=0 AND open>0 AND close>0")
px['date'] = px.date.str[:10]
O = px.pivot_table(index='date', columns='symbol', values='open'); C = px.pivot_table(index='date', columns='symbol', values='close')
V = px.pivot_table(index='date', columns='symbol', values='volume')
full = C.notna().sum(axis=1) > 500
O, C, V = O[full], C[full], V[full]; D = list(C.index)
adt = (C * V).rolling(20, min_periods=10).mean(); ELIG = (adt >= 5e7) & (C >= 15)
rv = np.log(C / C.shift(1)).rolling(20, min_periods=15).std() * np.sqrt(252)
print(f'prices {C.shape} {D[0]}..{D[-1]} {time.time()-t0:.0f}s', flush=True)

def fwd(i, h):  # signal after close of D[i]: buy open i+1, sell open i+1+h
    return (O.iloc[i + 1 + h] / O.iloc[i + 1] - 1) * 100 if i + 1 + h < len(D) else None
def clip(r): return r.clip(r.quantile(.005), r.quantile(.995))
def tt(x, sign=1):
    x = pd.Series(x).dropna(); t = x.mean() / (x.std(ddof=1) / len(x) ** .5); return x.mean(), t, 1 - stats.t.cdf(sign * t, len(x) - 1), len(x)

op = read_df("SELECT symbol, trade_date::text AS date, days_to_expiry, atm_iv, illiquid FROM stock_option_features_history WHERE instrument='OPTSTK' AND atm_iv IS NOT NULL AND days_to_expiry >= 7")
op['date'] = op.date.str[:10]; op = op[~op.illiquid.fillna(0).astype(int).astype(bool)]
op = op.sort_values('days_to_expiry').drop_duplicates(['symbol', 'date'])
iv = op.pivot(index='date', columns='symbol', values='atm_iv').reindex(index=D, columns=C.columns)
print('median atm_iv', round(float(np.nanmedian(iv.values)), 3), 'median rv20', round(float(np.nanmedian(rv.values)), 3))
if np.nanmedian(iv.values) > 3: iv = iv / 100
SIG = iv - rv

def windows(a, b, h=5, sig=None):
    sig = SIG if sig is None else sig; rows = []; prev = set()
    idx = [i for i, d in enumerate(D) if a <= d <= b]
    for i in idx[::h]:
        r = fwd(i, h)
        if r is None: break
        x = pd.DataFrame({'s': sig.iloc[i], 'r': r})[ELIG.iloc[i]].dropna()
        if len(x) < 50: continue
        x['r'] = clip(x.r); k = len(x) // 5; low = x.nsmallest(k, 's'); now = set(low.index)
        turn = 1 - len(now & prev) / k; prev = now
        rows.append((D[i], len(x), x.s.corr(x.r, method='spearman'), low.r.mean() - x.r.mean() - COST * turn, x.nlargest(k, 's').r.mean() - x.r.mean(), turn))
    return pd.DataFrame(rows, columns=['d', 'n', 'ic', 'cheap_net', 'rich_gross', 'turn'])

w0 = windows('2021-01-01', '2024-07-05'); print('REBUILD 2021-01..2024-07: IC %.4f t %.2f windows %d (gate -0.025..-0.060)' % (tt(w0.ic)[0], tt(w0.ic)[1], len(w0)))
rng = np.random.default_rng(1); rnd = pd.DataFrame(rng.normal(size=SIG.shape), index=SIG.index, columns=SIG.columns).where(SIG.notna())
print('RANDOM control IC %.4f' % windows('2024-07-08', '2026-12-31', sig=rnd).ic.mean())
w = windows('2024-07-08', '2026-12-31'); m1 = tt(w.ic, -1); m2 = tt(w.cheap_net)
print(f'P1 IC {m1[0]:.4f} t {m1[1]:.2f} p {m1[2]:.4f} windows {m1[3]} names {w.n.mean():.0f} | {w.d.min()}..{w.d.max()}')
print(f'P2 cheapest fifth, net per 5 sessions {m2[0]:+.3f}% t {m2[1]:.2f} p {m2[2]:.4f} turnover {w.turn.mean():.2f}; richest fifth gross {w.rich_gross.mean():+.3f}% t {tt(w.rich_gross)[1]:.2f}')
print('   by year', w.groupby(w.d.str[:4]).agg(ic=('ic', 'mean'), cheap_net=('cheap_net', 'mean'), rich=('rich_gross', 'mean'), n=('ic', 'size')).round(3).to_dict('index'))

ev = read_df("SELECT symbol, action_type, announce_date::text AS d FROM stock_corporate_action_history WHERE action_type IN ('bonus','split') AND announce_date IS NOT NULL AND announce_date::text >= '2021-01-01'")
ev['d'] = ev.d.str[:10]; ev = ev.drop_duplicates(['symbol', 'd', 'action_type']).sort_values(['symbol', 'd'])
kinds = ev.groupby(['symbol', 'd']).action_type.agg(lambda s: '+'.join(sorted(set(s)))).reset_index()
keep = []; last = {}
for s, d, k in kinds.itertuples(index=False):
    if s in last and (pd.Timestamp(d) - pd.Timestamp(last[s])).days < 30: continue
    last[s] = d; keep.append((s, d, k))
Da = np.array(D); dr = C / C.shift(1) - 1; rows = []; seams = []; drop = {'no price': 0, 'illiquid': 0, 'open window': 0}
for s, d, k in keep:
    if s not in C.columns: drop['no price'] += 1; continue
    i = int(np.searchsorted(Da, d, side='right')) - 1   # last session on or before the announcement date
    if i < 1 or not bool(ELIG.iloc[i][s]): drop['illiquid'] += 1; continue
    rec = {'s': s, 'd': d, 'k': k, 'entry': D[i + 1] if i + 1 < len(D) else None}
    for h in (5, 20, 60):
        r = fwd(i, h)
        if r is None or pd.isna(r.get(s)): rec[h] = np.nan; continue
        u = r[ELIG.iloc[i]].dropna(); rec[h] = float(np.clip(r[s], u.quantile(.005), u.quantile(.995)) - clip(u).mean() - COST); rec[f'raw{h}'] = r[s]
    if pd.isna(rec[20]): drop['open window'] += 1; continue
    mv = dr[s].iloc[i + 1:i + 22]
    if mv.min() < -.30 or mv.max() > .40: seams.append((s, d, round(mv.min(), 2), round(mv.max(), 2)))
    rec['pre'] = (C.iloc[i][s] / C.iloc[max(i - 5, 0)][s] - 1) * 100; rows.append(rec)
E = pd.DataFrame(rows); E.to_csv('research/out/new-strategies-20261220/events.csv', index=False)
print('events', len(keep), 'graded', len(E), drop, 'seam suspects', len(seams), seams[:12])
E['m'] = E.entry.str[:7]
def ev_stat(x, h): g = x.dropna(subset=[h]).groupby('m')[h].mean(); return tt(g)
m3 = ev_stat(E, 20); print(f'P3 20 sessions net excess {m3[0]:+.2f}% (by month) t {m3[1]:.2f} p {m3[2]:.4f} months {m3[3]}; per event {E[20].mean():+.2f}% median {E[20].median():+.2f}% hit {(E[20]>0).mean():.2f}')
for h in (5, 60): x = ev_stat(E, h); print(f'   descriptive {h} sessions {x[0]:+.2f}% t {x[1]:.2f}')
for k, g in E.groupby('k'): x = ev_stat(g, 20); print(f'   descriptive {k}: n {len(g)} {x[0]:+.2f}% t {x[1]:.2f}')
print('   by year', E.groupby(E.entry.str[:4])[20].agg(['mean', 'size']).round(2).to_dict('index'), 'run-up 5d before', round(E.pre.mean(), 2))
ps = [m1[2], m2[2], m3[2]]; print('HOLM pass P1,P2,P3:', holm(ps), [round(p, 4) for p in ps], f'{time.time()-t0:.0f}s')
