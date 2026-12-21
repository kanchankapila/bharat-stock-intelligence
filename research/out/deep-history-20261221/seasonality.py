"""Runs docs/audits/2026-12-21-seasonality-preregistration.md. Read-only. Usage: seasonality.py <cache folder holding deep.pkl from run.py>"""
import sys, os, numpy as np, pandas as pd
from scipy import stats
px = pd.read_pickle(os.path.join(sys.argv[1], 'deep.pkl')); px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].drop_duplicates(['date', 'symbol'])
P = lambda c: px.pivot(index='date', columns='symbol', values=c).astype('float32')
O, C, PC, V = P('open'), P('close'), P('pc'), P('val'); D = np.array(C.index); n = len(D); mon = pd.Series(D).str[:7].values
R = np.log(C / PC); L = R.fillna(0).cumsum().where(R.notna().cummax()).ffill()
LO = np.log(O / PC) + L.shift(1).fillna(0)
EL = ((V.rolling(20, min_periods=15).mean() >= 5e7) & (C >= 15) & (R.notna().cumsum() >= 252) & R.notna()).values
Lv, LOv, Ov = L.values, LO.values, O.values
last = [i for i in range(n - 1) if mon[i] != mon[i + 1]]; lastm = [mon[i] for i in last]; kof = {m: k for k, m in enumerate(lastm)}
LM = np.vstack([Lv[i] for i in last]); RM = np.vstack([np.full(LM.shape[1], np.nan), np.diff(LM, axis=0)])   # month k log return, NaN if not yet listed
reb = [i for i in last if i >= 252]


def exit_log(x):
    o = LOv[x].copy(); bad = np.isnan(Ov[x]) | np.isnan(o); o[bad] = Lv[x - 1][bad]; return o


rng = np.random.default_rng(20261222); rows = []; prev = {}; skipped2 = 0; qual = {}
for j, i in enumerate(reb[:-1]):
    e, x = i + 1, reb[j + 1] + 1; el = EL[i]
    if el.sum() < 100 or mon[i] < '2015-12': continue
    k = kof[mon[i]] + 1                                      # the month being traded is last-session-month index k
    r = np.expm1(exit_log(x) - LOv[e]); r = np.where(el & np.isfinite(r), r, np.nan); lo, hi = np.nanpercentile(r, [.5, 99.5]); r = np.clip(r, lo, hi); bench = np.nanmean(r)
    rec = {'m': mon[reb[j + 1]] if False else mon[e], 'bench': bench}
    def hist(nyr): return np.vstack([np.expm1(RM[k - 12 * q]) for q in range(1, nyr + 1) if k - 12 * q >= 1])
    sig = {}
    for tag, nyr in (('S1', 5), ('S1_3', 3), ('S1_8', 8)):
        H = hist(nyr); cnt = np.isfinite(H).sum(0); sig[tag] = np.where(cnt >= (4 if nyr >= 5 else 3), np.nanmean(H, axis=0), np.nan)
    H8 = hist(8); c8 = np.isfinite(H8).sum(0); allpos = (np.nan_to_num(H8, nan=1.0) > 0).all(0) & (c8 >= 4); m8 = np.where(allpos, np.nanmean(H8, axis=0), np.nan)
    sig['S2'] = m8; qual[mon[e]] = int((np.isfinite(m8) & np.isfinite(r)).sum())
    for h, s in sig.items():
        v = np.where(np.isfinite(r), s, np.nan); idx = np.where(np.isfinite(v))[0]
        if len(idx) < 100 and h != 'S2': continue
        if h == 'S2':
            if len(idx) < 20: skipped2 += 1; continue
            q = min(100, len(idx))
        else: q = max(int(len(idx) * .2), 20)
        order = idx[np.argsort(v[idx])]
        for tag, sel in (('', order[-q:]), ('_bot', order[:q]), ('_rnd', rng.choice(np.where(np.isfinite(r))[0], q, replace=False))):
            w = {a: 1 / q for a in sel}; key = h + tag; pw = prev.get(key, {}); prev[key] = w
            rec[key + '_g'] = float(np.mean(r[sel])) * 100 - bench * 100; rec[key + '_t'] = sum(abs(w.get(a, 0) - pw.get(a, 0)) for a in set(w) | set(pw))
    rows.append(rec)
M = pd.DataFrame(rows); M['y'] = M.m.str[:4]; M = M[M.m >= '2016-01'].reset_index(drop=True)
print('months', len(M), 'S2 months skipped (<20 qualifiers)', skipped2, 'median qualifiers', int(np.median(list(qual.values()))))


def tt(x):
    x = x.dropna(); m = x.mean(); t = m / (x.std() / len(x) ** .5); return m, t, len(x), stats.t.sf(t, len(x) - 1)


res = {}
for h in ('S1', 'S2'):
    net = (M[h + '_g'] - .25 * M[h + '_t']).dropna(); w = net.index; m, t, k_, p = tt(net)
    ys = net.groupby(M.y[w]).mean(); h1, h2 = net[M.m[w] <= '2020-12'], net[M.m[w] > '2020-12']
    res[h] = dict(net=m, t=t, n=k_, p=p, half1=h1.mean(), half2=h2.mean(), years_pos=float((ys > 0).mean()), gross=M[h + '_g'].mean(), ctl=M[h + '_rnd_g'].mean(), turnover=M[h + '_t'].mean(),
                  bottom_gross=M[h + '_bot_g'].mean(), by_year=ys.round(2).to_dict())
for h in ('S1_3', 'S1_8'): print('descriptive', h, 'gross', round(M[h + '_g'].mean(), 3), 'net', round((M[h + '_g'] - .25 * M[h + '_t']).mean(), 3))
# S3 NIFTY month timing
import yfinance as yf
x = yf.download('^NSEI', start='2007-09-01', end='2026-12-20', auto_adjust=False, progress=False)['Close'].squeeze().dropna()
mc = x.groupby(x.index.strftime('%Y-%m')).last(); ret = mc.pct_change() * 100; ret.index = ret.index.astype(str)
yrs = np.array([int(s[:4]) for s in ret.index]); cal = np.array([int(s[5:]) for s in ret.index]); out = []; state = None
for k, s in enumerate(ret.index):
    if s < '2016-01' or s > '2026-11' or np.isnan(ret.iloc[k]): continue
    means = {}
    for c in range(1, 13):
        v = [ret.iloc[q] for q in range(k) if cal[q] == c and yrs[q] >= yrs[k] - 8 and yrs[q] < yrs[k] + (0 if c < cal[k] else 0) and (yrs[q] < yrs[k] or c < cal[k]) and not np.isnan(ret.iloc[q])]
        means[c] = np.mean(v) if len(v) >= 7 else np.nan
    if np.isnan(list(means.values())).any(): continue
    inn = cal[k] in sorted(means, key=means.get)[-6:]; sw = (state is not None and inn != state); state = inn
    out.append({'m': s, 'g': (ret.iloc[k] if inn else 0) - .5 * ret.iloc[k], 'sw': .1 if sw else 0, 'r': ret.iloc[k], 'inn': inn})
T = pd.DataFrame(out); T['y'] = T.m.str[:4]; net3 = T.g - T.sw; m, t, k_, p = tt(net3); ys = net3.groupby(T.y).mean()
res['S3'] = dict(net=m, t=t, n=k_, p=p, half1=net3[T.m <= '2020-12'].mean(), half2=net3[T.m > '2020-12'].mean(), years_pos=float((ys > 0).mean()), gross=T.g.mean(), ctl=np.nan, by_year=ys.round(2).to_dict())
may = pd.DataFrame({'r': ret}); may['mo'] = [int(s[5:]) for s in may.index]; may = may[(may.index >= '2008-01') & (may.index <= '2026-10')]
print('sell-in-May (descriptive): mean monthly NIFTY % May-Oct', round(may[may.mo.between(5, 10)].r.mean(), 2), 'Nov-Apr', round(may[~may.mo.between(5, 10)].r.mean(), 2))
order = sorted(res, key=lambda h: res[h]['p']); alive = True
for r_, h in enumerate(order): alive = alive and res[h]['p'] <= .05 / (3 - r_); res[h]['holm'] = bool(alive)
for h, d in res.items():
    ctl_ok = True if h == 'S3' else abs(d['ctl']) <= .15
    d['pass'] = bool(d['holm'] and d['net'] > 0 and d['half1'] > 0 and d['half2'] > 0 and d['years_pos'] >= .6 and ctl_ok)
    print(h, {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in d.items() if k != 'by_year'}); print('   by year', d['by_year'])
