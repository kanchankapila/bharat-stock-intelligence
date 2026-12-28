"""Runs docs/audits/2026-12-28-stock-futures-long-short-preregistration.md. Read-only.
Usage: futures_test.py <folder with shares.pkl and factors.pkl from share_cache.py> [smoke]   smoke = shuffled labels only, nothing real is printed"""
import sys, os, glob, re, warnings; sys.path.insert(0, 'src/server'); warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor as G
from signal_eval import calibrated_nw
A = 'C:/Users/amitk/nse-bhav-archive'; T = sys.argv[1]; SMOKE = 'smoke' in sys.argv; H = 3
f4 = lambda a: np.asarray(a, 'float32')
def roll(a, n, f='mean', mp=None): return f4(getattr(pd.DataFrame(a.T).rolling(n, min_periods=mp or int(n * .75)), f)().values.T)
def lag(a, n=1): o = np.full_like(a, np.nan); o[:, n:] = a[:, :-n]; return o

# shares: one row per stock and session, splits taken out of the price chain
x = pd.read_pickle(T + '/shares.pkl'); n = x.date.value_counts(); days = np.array(sorted(n[n > 600].index.astype(str))); fund = set(x.symbol[x['isin'].astype(str).str.startswith('INF')].astype(str))
big = x[x.val >= 5e7].groupby('symbol', observed=True).size(); syms = np.array(sorted(s for s in big[big >= 8].index.astype(str) if s not in fund and 'NIFTY' not in s and not s.endswith('BEES')))
SI = {s: i for i, s in enumerate(syms)}; DI = {d: i for i, d in enumerate(days)}; sh = (len(syms), len(days)); code = lambda c, D: np.array([D.get(str(v), -1) for v in c.cat.categories])[c.cat.codes]; a, b = code(x.symbol, SI), code(x.date, DI); k = (a >= 0) & (b >= 0)
a, b = a[k], b[k]; M = {}
for c in ('pc', 'o', 'h', 'l', 'c', 'v', 'val', 'n', 'dp'): M[c] = np.full(sh, np.nan, 'float32'); M[c][a, b] = x[c].values[k]
del x, a, b, k
adt = roll(M['val'], 20, 'median', 15); k = np.nanmax(np.nan_to_num(adt), axis=1) >= 5e7; adt = adt[k]; syms = syms[k]; SI = {s: i for i, s in enumerate(syms)}; sh = (len(syms), len(days)); M = {c: v[k] for c, v in M.items()}; del k   # a stock never liquid cannot enter
f = pd.read_pickle(T + '/factors.pkl'); f['factor'] = f.factor.astype(float); f = f[(f.factor > 0) & f.symbol.isin(SI) & f.date.isin(DI)].groupby(['symbol', 'date'], as_index=False).factor.prod(); F1 = np.ones(sh, 'float32'); F1[f.symbol.map(SI), f.date.map(DI)] = f.factor
o, pc = M['o'], np.where(M['pc'] > 0, M['pc'], np.nan); o = np.where(o > 0, o, np.nan); near = (F1 != 1) & (np.abs(np.log(o / (pc * F1))) < np.abs(np.log(o / pc))); p2 = np.where(near, pc * F1, pc); cut = (o / p2 < .795) | (o / p2 > 1.3); p2 = np.where(cut, o, p2); adj = near | cut
lr = np.log(np.where(M['c'] > 0, M['c'], np.nan) / p2); L_ = np.cumsum(np.nan_to_num(lr.astype('float64')), axis=1); K = np.exp(L_) / M['c']   # adjusted = raw * K
Cl, O, Hi, Lo = (f4(M[c] * K) for c in 'cohl'); V = f4(M['v'] / K); bad = ~((O > 0) & (Hi > 0) & (Lo > 0)); O[bad] = Hi[bad] = Lo[bad] = np.nan
liq = (adt >= 5e7) & (M['c'] >= 15); print('stocks', sh[0], 'sessions', sh[1], days[0], days[-1], '| recorded adjustments used', int(near.sum()), '| chain restarted at the open', int(cut.sum()), 'of which tradeable', int((cut & liq).sum()))
if not SMOKE or os.path.isdir(A + '/mto'):          # delivery 2011-2020
    for q in glob.glob(A + '/mto/*.dat'):
        i = DI.get(os.path.basename(q)[:10])
        if i is None: continue
        for ln in open(q, encoding='utf-8'):
            w = ln.strip().split(',')
            if len(w) >= 7 and w[0] == '20' and w[3].strip() == 'EQ' and w[2].strip() in SI:
                try: M['dp'][SI[w[2].strip()], i] = float(w[6])
                except ValueError: pass

# futures: nearest two expiries for the inputs, every contract's open for the book
U = []
for q in sorted(glob.glob(A + '/fo/*.csv')):
    i = DI.get(os.path.basename(q)[:10])
    if i is not None: t = pd.read_csv(q, usecols=['symbol', 'expiry', 'open', 'close', 'vol', 'oi', 'lot', 'under']); t['i'] = i; t['key'] = t.expiry.str[:4].astype(int) * 100 + t.expiry.str[5:7].astype(int); t['xi'] = np.searchsorted(days, t.expiry); t['symbol'] = t.symbol.map(sys.intern); U.append(t.drop(columns='expiry'))
U = pd.concat(U, ignore_index=True); U = U.sort_values(['i', 'symbol', 'key']); U['rk'] = U.groupby(['i', 'symbol']).cumcount()
have = np.zeros(sh[1], bool); have[U.i.unique()] = True; print('sessions with a futures file by year', pd.Series(days[have]).str[:4].value_counts().sort_index().to_dict(), '| sessions without one since 2011', int((~have & (days >= '2011')).sum()))
z = U[(U.rk < 2) & U.symbol.isin(SI)]; W = {}
for nm, t in (('near', z[z.rk == 0].set_index(['symbol', 'i']).close), ('nxt', z[z.rk == 1].set_index(['symbol', 'i']).close), ('nv', z[z.rk == 0].set_index(['symbol', 'i']).vol), ('oi', z.groupby(['symbol', 'i']).oi.sum()), ('fv', z.groupby(['symbol', 'i']).vol.sum())):
    W[nm] = np.full(sh, np.nan, 'float32'); W[nm][t.index.get_level_values(0).map(SI), t.index.get_level_values(1)] = t.values
steps = np.arange(255, sh[1] - H - 1, H); U = U[U.i.isin(steps + 1)]; BK = {i: {s: g.values.tolist() for s, g in d.groupby('symbol')[['key', 'xi', 'open', 'vol', 'lot', 'under', 'close']]} for i, d in U.groupby('i')}; del U, z

# inputs, as in panel.py without options, insider and results; only the decision sessions are kept
P = lag(Cl); r1 = Cl / P - 1; r1[np.abs(r1) > .35] = np.nan; X = {}
def put(nm, a): a = f4(a[:, steps]); a[~np.isfinite(a)] = np.nan; X[nm] = a
put('ret_1d', r1)
for k in (5, 20, 60, 120, 250): a = Cl / lag(Cl, k) - 1; a[np.abs(a) > 5] = np.nan; put(f'ret_{k}d', a)
put('mom_12_1', lag(Cl, 20) / lag(Cl, 250) - 1)
for k in (20, 250): put(f'dist_high_{k}d', Cl / roll(Hi, k, 'max') - 1); put(f'dist_low_{k}d', Cl / roll(Lo, k, 'min') - 1)
g = Hi / Lo - 1; put('volatility_20d', roll(r1, 20, 'std')); put('range_5_over_20', roll(g, 5) / roll(g, 20)); put('range_today_over_20', g / roll(g, 20)); put('volume_over_20d', V / lag(roll(V, 20))); put('volume_5_over_60', roll(V, 5) / roll(V, 60))
put('close_in_range', (Cl - Lo) / (Hi - Lo)); put('gap', O / P - 1); put('day_move', Cl / O - 1); put('max_day_20d', roll(r1, 20, 'max')); put('up_days_10', roll(f4(r1 > 0), 10)); put('log_traded_value', np.log(adt))
dp, tk = M['dp'], M['val'] / M['n']; put('delivery_pct', dp); put('delivery_vs_20d', dp - lag(roll(dp, 20))); put('delivery_5_vs_60', roll(dp, 5) - roll(dp, 60)); put('ticket_over_20d', tk / lag(roll(tk, 20))); put('trades_over_20d', M['n'] / lag(roll(M['n'], 20)))
oi = W['oi']; c1 = oi / lag(oi) - 1; put('fut_oi_chg_1d', c1); put('fut_oi_chg_5d', oi / lag(oi, 5) - 1); put('fut_carry', W['nxt'] / W['near'] - 1); put('fut_volume_over_20d', W['fv'] / lag(roll(W['fv'], 20))); put('fut_buildup', np.sign(r1) * c1)
del M, W['oi'], W['fv'], Hi, Lo, V
xs, rr, jj, ss = [], [], [], []
for j, i in enumerate(steps):
    r = Cl[:, i + H] / O[:, i + 1] - 1; r[np.abs(r) > .6] = np.nan; m = np.where(liq[:, i] & np.isfinite(r))[0]
    if len(m) < 60: continue
    xs.append(f4(pd.DataFrame(np.column_stack([X[k][m, j] for k in X])).rank(pct=True).values)); rr.append(r[m]); jj.append(np.full(len(m), j)); ss.append(m)
feats = list(X); del X; xs = np.vstack(xs); rr, jj, ss = map(np.concatenate, (rr, jj, ss)); ex = rr - pd.Series(rr).groupby(jj).transform('mean').values; yr = np.array([days[i][:4] for i in steps])[jj]; print('rows', len(rr), 'inputs', len(feats), 'missing share by input', {k: round(float(v), 2) for k, v in zip(feats, np.isnan(xs).mean(0)) if v > .2})
def predict(y):
    q = np.full(len(y), np.nan)
    for Y in range(2013, 2027):
        tr = steps[jj] + H + 5 < np.searchsorted(days, f'{Y}-01-01'); te = yr == str(Y); t = np.clip(y[tr], *np.quantile(y[tr], [.01, .99]))
        q[te] = G(max_iter=120, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400, l2_regularization=10, random_state=0).fit(xs[tr], t).predict(xs[te])
    return q
def quote(s, e, xw):
    """futures open to open of the nearest contract alive at the exit session: (return, contract month) or None"""
    for key, xi, op, vol, lot, un, cl in BK.get(e, {}).get(s, ()):
        if xi >= xw:
            if not (op > 0 and vol > 0): return None
            for q in BK.get(xw, {}).get(s, ()):
                if q[0] == key: return (q[2] / op - 1, key, q[6] / cl - 1) if q[2] > 0 and q[3] > 0 else None
            return None
    return None
def book(q):
    R, mem, held, nk, st = [], (set(), set()), ({}, {}), None, dict(asked=0, lost=0, adj=0, thin=0, gap=[], gapc=[])
    ix = pd.Series(np.arange(len(q))).groupby(jj).indices
    for j, i in enumerate(steps):
        if days[i] < '2013' or i + 4 >= sh[1] or j not in ix: continue
        k = ix[j]; k = k[np.isfinite(q[k]) & (W['nv'][ss[k], i] > 0)]; e, xw = i + 1, i + 4; N = quote('NIFTY', e, xw)
        if len(k) < 60 or N is None: mem, held, nk = (set(), set()), ({}, {}), None; st['thin'] += 1; continue
        u = rankdata(q[k]) / len(k); s_ = ss[k]; new = ({s for s, v in zip(s_, u) if v > .9 or (v > .7 and s in mem[0])}, {s for s, v in zip(s_, u) if v <= .1 or (v <= .3 and s in mem[1])}); row = dict(day=days[i], names=len(k)); now = ({}, {}); 
        for d, nm in ((0, 'l'), (1, 's')):
            rs, c = [], 0
            for s in sorted(new[d]):
                st['asked'] += 1
                if adj[s, e + 1:xw + 1].any(): st['adj'] += 1; continue
                w = quote(syms[s], e, xw)
                if w is None: st['lost'] += 1; continue
                rs.append(w[0]); now[d][s] = w[1]; c += (s not in held[d]) + (s in held[d] and held[d][s] != w[1]); st['gap'].append(abs(w[0] - (O[s, xw] / O[s, e] - 1))); st['gapc'].append(abs(w[2] - (Cl[s, xw] / Cl[s, e] - 1)))
            row[nm] = np.mean(rs) if rs else 0.; row['c' + nm] = c / max(len(rs), 1); row['n' + nm] = len(rs)
        row['nifty'] = N[0]; row['cn'] = float(nk != N[1]); nk = N[1]; mem, held = new, now
        fu = pd.Series(ex[k]); row['ic'] = np.corrcoef(rankdata(q[k]), rankdata(fu))[0, 1]; R.append(row)
    R = pd.DataFrame(R); R['g1'] = R.l - R.s; R['t1'] = R.cl + R.cs; R['g2'] = R.nifty - R.s; return R, st
rng = np.random.default_rng(20261228); shuf = np.empty_like(ex)
for k in pd.Series(np.arange(len(ex))).groupby(jj).indices.values(): shuf[k] = ex[rng.permutation(k)]
C, st = book(predict(shuf)); se = C.g1.std() / np.sqrt(len(C)); ctl = abs(C.g1.mean()) < 2 * se; gap, gapo = np.nanmedian(st['gapc']), np.nanmedian(st['gap']); lost = st['lost'] / st['asked']
print(f"CONTROL shuffled labels: gross long-short {C.g1.mean():+.3%} (2 s.e. {2 * se:.3%}) -> {'ok' if ctl else 'VOID'} | windows {len(C)}, skipped {st['thin']}, a side {C.nl.mean():.0f}, names {C.names.mean():.0f} | futures v share return, median gap close to close {gap:.3%} (open to open {gapo:.3%}, the frozen check) -> {'ok' if gap < .003 else 'VOID'} | positions lost for a missing open {lost:.2%} -> {'ok' if lost <= .05 else 'VOID'}, left out for an adjustment {st['adj'] / st['asked']:.2%}")
if SMOKE: sys.exit()
q = predict(ex); R, st = book(q); R['y'] = R.day.str[:4].astype(int); R.to_csv(T + '/futures_windows.csv', index=False); gap, gapo = np.nanmedian(st['gapc']), np.nanmedian(st['gap']); lost = st['lost'] / st['asked']
print(f"\nREAL: windows {len(R)}, a side {R.nl.mean():.0f} long {R.ns.mean():.0f} short, names {R.names.mean():.0f}, median gap to the share return, close {gap:.3%}, open {gapo:.3%}, lost {lost:.2%}, left out for an adjustment {st['adj'] / st['asked']:.2%}; rank correlation 2013-2021 {R.ic[R.y <= 2021].mean():+.3f}, 2022-2026 {R.ic[R.y > 2021].mean():+.3f}")
net = lambda t, c: R.g1 - c * R.t1 if t == 1 else R.g2 - c * R.cs - .0012 * R.cn
A_, P = R.y <= 2021, {}
for t, nm in ((1, 'T1 long minus short'), (2, 'T2 short against NIFTY')):
    v = net(t, .002); c = calibrated_nw(v[A_], 1); P[t] = c['p_cal'] / 2 if c['mean'] > 0 else 1 - c['p_cal'] / 2; by = v.groupby(R.y).mean(); y9 = by[by.index <= 2021]; h1, h2 = v[R.y <= 2016].mean(), v[A_ & (R.y >= 2017)].mean(); late = v[~A_].mean()
    print(f"\n{nm}, 2013-2021: gross {R[f'g{t}'][A_].mean():+.3%}, net at 0.20% {c['mean']:+.3%} a window (t {c['t_nw']:+.2f}, one-sided p {P[t]:.4f}, n {c['n']}), about {c['mean'] * 250 / 3:+.1%} a year; halves {h1:+.3%} / {h2:+.3%}; years above zero {(y9 > 0).sum()} of {len(y9)}; 2022-2026 net {late:+.3%}")
    print('  by year, net:', {int(a): f'{b:+.2%}' for a, b in by.items()}); print('  net at other round trips, 2013-2021 | 2022-2026:', {f'{r:.2%}': f"{net(t, r)[A_].mean():+.3%} | {net(t, r)[~A_].mean():+.3%}" for r in (.001, .0015, .003)})
    w = v[A_].cumsum(); print(f"  turnover {R.t1[A_].mean() if t == 1 else R.cs[A_].mean():.0%} a window; break-even round trip {(R.g1[A_].mean() / R.t1[A_].mean()) if t == 1 else (R.g2[A_].mean() - .0012 * R.cn[A_].mean()) / R.cs[A_].mean():.3%}; worst drawdown {(w - w.cummax()).min():.1%} of one side's value; NIFTY falling {v[A_ & (R.nifty < 0)].mean():+.3%}, rising {v[A_ & (R.nifty >= 0)].mean():+.3%}")
    P[t] = (P[t], h1 > 0 and h2 > 0 and (y9 > 0).sum() >= 6 and late > 0)
lo = min(P[1][0], P[2][0]); void = not ctl or gap >= .003 or lost > .05
for t in (1, 2): sig = P[t][0] < .025 if P[t][0] == lo else (lo < .025 and P[t][0] < .05); print(f"T{t}: {'VOID' if void else 'PASS' if sig and P[t][1] else 'FAIL'} (Holm {'yes' if sig else 'no'}, other conditions {'yes' if P[t][1] else 'no'})")
last = BK[max(BK)]; lots = [w[0][4] * w[0][5] for s, w in last.items() if s != 'NIFTY' and w[0][4] > 0]; print(f"one lot of each contract today: median Rs {np.median(lots) / 1e5:.1f} lakh; {R.nl.iloc[-1] + R.ns.iloc[-1]:.0f} positions at the last window, about Rs {np.median(lots) * (R.nl.iloc[-1] + R.ns.iloc[-1]) / 1e7:.1f} crore of contracts")
