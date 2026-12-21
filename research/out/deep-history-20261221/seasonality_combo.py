"""S4 of docs/audits/2026-12-21-seasonality-preregistration.md (addendum). Read-only. Usage: seasonality_combo.py <cache folder holding deep.pkl>"""
import sys, os, numpy as np, pandas as pd
from scipy import stats
px = pd.read_pickle(os.path.join(sys.argv[1], 'deep.pkl')); px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].drop_duplicates(['date', 'symbol'])
P = lambda c: px.pivot(index='date', columns='symbol', values=c).astype('float32')
O, C, PC, V = P('open'), P('close'), P('pc'), P('val'); D = np.array(C.index); n = len(D); mon = pd.Series(D).str[:7].values
R = np.log(C / PC); L = R.fillna(0).cumsum().where(R.notna().cummax()).ffill(); LO = np.log(O / PC) + L.shift(1).fillna(0)
EL = ((V.rolling(20, min_periods=15).mean() >= 5e7) & (C >= 15) & (R.notna().cumsum() >= 252) & R.notna()).values; Lv, LOv, Ov = L.values, LO.values, O.values
last = [i for i in range(n - 1) if mon[i] != mon[i + 1]]; kof = {mon[i]: k for k, i in enumerate(last)}
LM = np.vstack([Lv[i] for i in last]); RM = np.vstack([np.full(LM.shape[1], np.nan), np.diff(LM, axis=0)]); reb = [i for i in last if i >= 252]
def exit_log(x):
    o = LOv[x].copy(); bad = np.isnan(Ov[x]) | np.isnan(o); o[bad] = Lv[x - 1][bad]; return o
rows, prev, skipped = [], {}, 0
for j, i in enumerate(reb[:-1]):
    e, x = i + 1, reb[j + 1] + 1; el = EL[i]
    if el.sum() < 100 or mon[i] < '2015-12': continue
    k = kof[mon[i]] + 1
    r = np.expm1(exit_log(x) - LOv[e]); r = np.where(el & np.isfinite(r), r, np.nan); lo, hi = np.nanpercentile(r, [.5, 99.5]); r = np.clip(r, lo, hi)
    H = np.vstack([np.expm1(RM[k - 12 * q]) for q in range(1, 6) if k - 12 * q >= 1]); cnt = np.isfinite(H).sum(0); seas = np.where(cnt >= 4, np.nanmean(H, axis=0), np.nan)
    mom = np.where(np.isfinite(r), Lv[i - 21] - Lv[i - 252], np.nan); idx = np.where(np.isfinite(mom))[0]; q = max(int(len(idx) * .2), 20); top = idx[np.argsort(mom[idx])][-q:]
    keep = np.array([a for a in top if np.isfinite(seas[a]) and seas[a] > 0])
    if len(keep) < 20: skipped += 1; continue
    rec = {'m': mon[e]}
    for key, sel in (('U', top), ('F', keep)):
        w = {a: 1 / len(sel) for a in sel}; pw = prev.get(key, {}); prev[key] = w
        rec[key] = float(np.mean(r[sel])) * 100 - .25 * sum(abs(w.get(a, 0) - pw.get(a, 0)) for a in set(w) | set(pw)); rec[key + '_n'] = len(sel)
    rows.append(rec)
M = pd.DataFrame(rows); M = M[M.m >= '2016-01'].reset_index(drop=True); M['d'] = M.F - M.U; M['y'] = M.m.str[:4]
t = M.d.mean() / (M.d.std() / len(M) ** .5); p = stats.t.sf(t, len(M) - 1); h1, h2 = M.d[M.m <= '2020-12'], M.d[M.m > '2020-12']
print('months', len(M), 'skipped (<20 kept)', skipped, 'mean names kept', round(M.F_n.mean(), 1), 'of', round(M.U_n.mean(), 1))
print('unfiltered net', round(M.U.mean(), 3), 'filtered net', round(M.F.mean(), 3), 'diff', round(M.d.mean(), 3), 't', round(t, 2), 'p', round(p, 3), 'halves', round(h1.mean(), 3), round(h2.mean(), 3), 'years positive', round(float((M.groupby('y').d.mean() > 0).mean()), 2))
print('PASS' if (M.d.mean() > 0 and t >= 1.65 and h1.mean() > 0 and h2.mean() > 0) else 'FAIL')
