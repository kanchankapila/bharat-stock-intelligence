"""Part A of PREREG.md: results news combined with other data. Usage: part_a.py <cache>"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
from sklearn.ensemble import HistGradientBoostingRegressor
C = sys.argv[1]; p = load(C); F = p.F; H = 10; rng = np.random.default_rng(1); dn = np.array(p.days)
END = np.searchsorted(dn, '2026-09-18', 'right')
ar = F['ret_1d'] - p.mkt[0][None, :]
idx = np.nancumsum(np.nan_to_num(p.mkt[0])); trend = idx > pd.Series(idx).rolling(100).mean().values
def momrank(i):
    m = np.where(p.liq[:, i], F['ret_120d'][:, i], np.nan); return pd.Series(m).rank(pct=True).values
_f = {}
def fw(i):
    if i not in _f:
        z = fwd(p, H, i); _f[i] = None if z is None else (z[0], z[1], np.nanmean(np.where(p.liq[:, i], z[0], np.nan)))
    return _f[i]
_mr = {}
def table(s, r, pg=None, rg=None):
    R = []
    for k in range(len(s)):
        a, i = s[k], r[k]
        if i < 130 or i >= END or not p.liq[a, i] or not np.isfinite(ar[a, i]): continue
        z = fw(i)
        if z is None or not np.isfinite(z[0][a]): continue
        if i not in _mr: _mr[i] = momrank(i)
        R.append((a, i, ar[a, i], F['volume_over_20d'][a, i], F['close_in_range'][a, i], F['ret_20d'][a, i - 1], _mr[i][a], trend[i], F['fut_oi_chg_1d'][a, i], F['volatility_20d'][a, i], np.log(p.adt[a, i]), F['dist_high_250d'][a, i], F['delivery_vs_20d'][a, i],
                  np.nan if pg is None else pg[k], np.nan if rg is None else rg[k], z[0][a], z[0][a] - z[2], z[1][a], p.adt[a, i]))
    d = pd.DataFrame(R, columns='s i react vol cir runup mom trend oi vola size hi dlv pg rg raw ex locked adt'.split()); d['cost'] = cost(d.adt) if len(d) else []
    d['wk'] = pd.to_datetime(dn[d.i + 1]).to_period('W').astype(str); d['yr'] = [x[:4] for x in dn[d.i]]; return d
ev = pd.read_pickle(C + '/results.pkl'); E = table(ev.s.values, ev.r.values, ev.pg.values, ev.rg.values); E['q'] = E.wk.str[:7]
print(f'results events {len(E)}, locked at entry {E.locked.mean():.1%}, with profit growth {E.pg.notna().mean():.0%}'); LK = E.locked.astype(bool)
def res(d, nm, show=True):
    share = d.locked.mean() if len(d) else 0; d = d[~d.locked.astype(bool)]
    if len(d) < 30: return dict(name=nm, n=len(d))
    g = d.assign(net=d.ex - d.cost, n3=d.ex - .003, n5=d.ex - .005).groupby('wk')[['ex', 'net']].mean(); c = calibrated_nw(g.net, 2, reps=2000); t = d.raw - d.cost; w = t[t > 0]; l = t[t <= 0]
    o = dict(name=nm, n=len(d), weeks=len(g), gross=g.ex.mean(), net=g.net.mean(), t=c['t_nw'], p=c['p_cal'], event_net=(d.ex - d.cost).mean(), net30=d.ex.mean() - .003, net50=d.ex.mean() - .005, success=(t > 0).mean(), beat=((d.ex - d.cost) > 0).mean(), win=w.mean(), loss=l.mean(), avg_trade=t.mean(), locked=share)
    if show: print(f"{nm[:62]:62s} n={o['n']:5d} wk={o['weeks']:3d} net/mkt {o['net']:+.2%} t {o['t']:+.2f} p {o['p']:.3f} | per event {o['event_net']:+.2%} (at .5% cost {o['net50']:+.2%}) | success {o['success']:.1%} beat mkt {o['beat']:.1%} win {o['win']:+.1%} loss {o['loss']:+.1%} avg {o['avg_trade']:+.2%} locked {share:.0%}")
    return o
X = E; up = X.react >= .03; dnm = X.react <= -.03; g25 = X.pg >= .25
RULES = {1: ('reaction +3%', up), 2: ('+ volume 2x', up & (X.vol >= 2)), 3: ('+ profit +25%', up & (X.vol >= 2) & g25), 4: ('+ revenue +10%', up & (X.vol >= 2) & g25 & (X.rg >= .1)), 5: ('up, closed near day high', up & (X.cir >= .75)),
 6: ('up, strong momentum', up & (X.mom >= 2 / 3)), 7: ('up, market trend up', up & X.trend), 8: ('up, futures OI up', up & (X.oi > 0)), 9: ('up after a 5%+ fall', up & (X.runup <= -.05)), 10: ('no reaction, profit +25%', (X.react.abs() < .01) & g25),
 11: ('fell 3%+, profit +25%', dnm & g25), 12: ('up, vol, profit, trend, momentum', up & (X.vol >= 2) & g25 & X.trend & (X.mom >= 2 / 3))}
COLS = ['react', 'vol', 'cir', 'runup', 'mom', 'trend', 'oi', 'vola', 'size', 'hi', 'dlv', 'pg', 'rg']
disc, conf = X.yr <= '2023', X.yr >= '2024'
mk = lambda: HistGradientBoostingRegressor(max_iter=150, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=100, l2_regularization=5, random_state=0)
A = X[COLS].astype(float); y = X.ex.clip(-.3, .3); qt = pd.PeriodIndex(pd.to_datetime(dn[X.i]), freq='Q').astype(str); oof = pd.Series(np.nan, X.index)
for q in sorted(set(qt[disc])): tr = disc & (qt != q); te = disc & (qt == q); oof[te] = mk().fit(A[tr], y[tr]).predict(A[te])
thr = np.nanquantile(oof[disc], .8); full = mk().fit(A[disc], y[disc]); sc = oof.copy(); sc[conf] = full.predict(A[conf]); RULES['M'] = ('model on all inputs', sc >= thr)
OUT = {'disc': {}, 'conf': {}}
for nm, per in (('disc', disc), ('conf', conf)):
    print(f"\n== {'DISCOVERY 2021-2023' if nm == 'disc' else 'CONFIRMATION 2024 to 2026-09-18'} =="); OUT[nm]['all'] = res(X[per], 'ALL results events (news alone)')
    for k, (lab, m) in RULES.items(): OUT[nm][k] = res(X[per & m], f'{k}. {lab}')
    OUT[nm]['cov3'] = res(X[per & RULES[2][1] & X.pg.notna()], '2 where profit growth is known (compare 3)'); OUT[nm]['cov8'] = res(X[per & up & X.oi.notna()], '1 for futures stocks only (compare 8)'); OUT[nm]['cov10'] = res(X[per & (X.react.abs() < .01) & X.pg.notna()], 'no reaction, profit known (compare 10)'); OUT[nm]['cov11'] = res(X[per & dnm & X.pg.notna()], 'fell 3%+, profit known (compare 11)')
el = sorted(((OUT['disc'][k]['t'], k) for k in range(1, 13) if OUT['disc'][k].get('weeks', 0) >= 40 and OUT['disc'][k]['n'] >= 100 and OUT['disc'][k]['t'] > 1), reverse=True)[:3]; pick = [k for _, k in el] + ['M']; OUT['picked'] = pick
print('\nchosen in discovery:', pick)
for k in pick: o = OUT['conf'][k]; print(f"  CONFIRMATION TEST {k}: net {o['net']:+.2%}, t {o['t']:+.2f}, p {o['p']:.3f} -> {'PASS' if o['net'] > 0 and o['p'] < .0125 else 'FAIL'}; success {o['success']:.1%}")
print('\n== baselines ==')
B = {}; evset = set(zip(ev.s, ev.r)) | set(zip(ev.s, ev.r + 1)) | set(zip(ev.s, ev.r - 1)); a_, i_ = np.where((ar >= .03) & p.liq); k = [(q, w) not in evset for q, w in zip(a_, i_)]; a_, i_ = a_[k], i_[k]; j = rng.choice(len(a_), min(25000, len(a_)), False); N = table(a_[j], i_[j])
for nm, per in (('2021-2023', N.yr <= '2023'), ('2024-2026', N.yr >= '2024')):
    B['nonews_' + nm] = res(N[per], f'{nm} +3% day, NO results (other data alone)'); B['nonews2_' + nm] = res(N[per & (N.vol >= 2)], f'{nm} +3% and 2x volume, NO results')
for nm, per in (('2021-2023', disc), ('2024-2026', conf)):
    q = X[per]; R = pd.concat([table(np.array([rng.choice(np.where(p.liq[:, i])[0]) for i in q.i]), q.i.values) for _ in range(2)]); B['random_' + nm] = res(R, f'{nm} RANDOM stocks, same days')
OUT['base'] = B; x = X.assign(nxt=X.react); print('known-result check, reaction by profit growth: up', f"{x[x.pg > .25].react.mean():+.2%}", 'down', f"{x[x.pg < -.25].react.mean():+.2%}")
json.dump(OUT, open(C + '/../out_a.json', 'w'), indent=1, default=float)
