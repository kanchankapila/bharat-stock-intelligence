"""Part E of PREREG.md: all pairs and triples of signs, chosen on 2021-2023, judged on 2024 on. Usage: combos.py <cache>"""
import sys, os, json, itertools, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; p = load(C); dn = np.array(p.days); F = {k: np.asarray(v) for k, v in p.F.items()}; H = 3
m = p.mkt[0]; idx = np.nancumsum(np.nan_to_num(m)); tr = idx > pd.Series(idx).rolling(100).mean().values; mv = pd.Series(m).rolling(20).std(); hv = (mv > mv.rolling(250, min_periods=120).median()).values; r5 = pd.Series(m).rolling(5).sum().values
ar = F['ret_1d'] - m[None]; ev = pd.read_pickle(C + '/results.pkl'); RX = np.full((p.S, p.D), np.nan, 'float32'); RX[ev.s, ev.r] = ar[ev.s, ev.r]
def pc(k, q, hi=True):
    x = np.where(p.liq, F[k], np.nan); r = pd.DataFrame(x).rank(pct=True).values; return r >= 1 - q if hi else r <= q
all_ = np.ones((p.S, 1), bool)
SG = {'up 3%+ today': ar >= .03, 'down 3%+ today': ar <= -.03, 'volume 2x': F['volume_over_20d'] >= 2, 'delivery 10pts above normal': F['delivery_vs_20d'] >= 10, 'delivery rising (5 vs 60)': pc('delivery_5_vs_60', .2), 'low volatility': pc('volatility_20d', .3, False), 'high volatility': pc('volatility_20d', .2),
 'near 250d high (3%)': F['dist_high_250d'] >= -.03, 'near 250d low (5%)': F['dist_low_250d'] <= .05, 'strong 12-1 momentum': pc('mom_12_1', .2), 'weak 12-1 momentum': pc('mom_12_1', .2, False), 'fell 5 days (bottom fifth)': pc('ret_5d', .2, False), 'rose 5 days (top fifth)': pc('ret_5d', .2),
 'quiet range': F['range_5_over_20'] <= .7, 'close near day high': F['close_in_range'] >= .8, 'results today: rose 3%+': RX >= .03, 'results today: fell 3%+': RX <= -.03, 'results within 20 sessions': F['days_since_results'] <= 20, 'profit up 25%+': F['results_profit_growth'] >= .25, 'profit down 25%+': F['results_profit_growth'] <= -.25,
 'futures OI up 5%+': F['fut_oi_chg_1d'] >= .05, 'high put-call volume': pc('opt_pcr_vol', .2), 'high option skew': pc('opt_skew', .2), 'market above 100d': all_ & tr[None], 'market below 100d': all_ & ~tr[None], 'market volatile': all_ & hv[None], 'market fell 3%+ in 5 days': all_ & (r5 <= -.03)[None], 'large (over Rs 50 cr)': p.adt >= 5e8}
MK = {k for k in SG if k.startswith('market')}; T = list(range(255, p.D - 2 - H)); ts, tt, ex, ab, net = [], [], [], [], []
for i in T:
    x, lk = fwd(p, H, i); k = np.where(p.liq[:, i] & np.isfinite(x) & ~lk)[0]; b = np.nanmean(np.where(p.liq[:, i], x, np.nan)); c = cost(p.adt[k, i]); ts.append(k); tt.append(np.full(len(k), i)); ex.append(x[k] - b); ab.append(x[k] - c); net.append(x[k] - b - c)
ts, tt, ex, ab, net = map(np.concatenate, (ts, tt, ex, ab, net)); B = {k: np.broadcast_to(v, (p.S, p.D))[ts, tt] for k, v in SG.items()}; disc = tt < np.searchsorted(dn, '2023-12-28') - H; conf = tt >= np.searchsorted(dn, '2024-01-01'); print('trades', len(ts), 'signs', len(SG)); L = p.D
def day(mask, v): n = np.bincount(tt[mask], minlength=L); s = np.bincount(tt[mask], v[mask], L); k = n > 0; return s[k] / n[k], int(n.sum())
def ev_(mask, v, fast=True):
    x, n = day(mask, v)
    if n < 300 or len(x) < 60: return None
    return (x.mean(), newey_west_t(pd.Series(x), nw_lags(len(x), H))[2] if fast else calibrated_nw(pd.Series(x), H, reps=2000), n, len(x))
names = list(SG); R = []; cache = {}
dm = {k: B[k] & disc for k in names}
for n in (1, 2, 3):
    for c in itertools.combinations(names, n):
        if sum(k in MK for k in c) > 1: continue
        if n == 3:
            q = cache.get(c[:2]); 
            if q is None: continue
            mk = q & B[c[2]]
        else:
            mk = dm[c[0]] if n == 1 else dm[c[0]] & B[c[1]]
            if n == 2: cache[c] = mk if mk.sum() >= 300 else None
        z = ev_(mk, net)
        if z: g = ev_(mk, ex); R.append((c, *z, g[0], g[1]))
print('combinations with enough trades in discovery:', len(R))
def pick(order, neg):
    out, use = [], collections.Counter()
    for r in order:
        ks = [tuple(sorted(x)) for x in itertools.combinations(r[0], 2)] or [r[0]]
        if any(use[k] >= 3 for k in ks): continue
        for k in ks: use[k] += 1
        out.append(r)
        if len(out) == 10: return out
import collections; OUT = {}
base = disc | conf
for nm, order, v, sg in (('BUY', sorted(R, key=lambda r: -r[2]), net, 1), ('AVOID', sorted(R, key=lambda r: r[6]), ex, -1)):
    print(f"\n{nm}: ten chosen on 2021-2023, judged 2024 on ({'net' if sg > 0 else 'gross'} excess, 3 sessions)"); OUT[nm] = []
    for r in pick(order, sg < 0):
        mk = conf.copy()
        for k in r[0]: mk &= B[k]
        z = ev_(mk, v, False); d_, t_ = (r[1], r[2]) if sg > 0 else (r[5], r[6])
        if z is None: print('  too few later:', ' + '.join(r[0])); OUT[nm].append(dict(rule=r[0], ok=None)); continue
        c = z[1]; a = ab[mk]; ok = c['mean'] * sg > 0 and c['p_cal'] < .005; ow = a[a > 0].mean(); ol = a[a <= 0].mean()
        print(f"  {'PASS' if ok else 'fail'} {' + '.join(r[0])[:82]:82s} disc {d_:+.2%} t {t_:+.1f} | later {c['mean']:+.2%} t {c['t_nw']:+.2f} p {c['p_cal']:.4f} n {z[2]} days {z[3]} | success {np.mean(a > 0):.0%} win {ow:+.1%} loss {ol:+.1%}")
        OUT[nm].append(dict(rule=r[0], disc=d_, t_disc=t_, later=c['mean'], t=c['t_nw'], p=c['p_cal'], n=z[2], days=z[3], success=float(np.mean(a > 0)), win=ow, loss=ol, ok=bool(ok)))
for nm, k in (('2021-2023', disc), ('2024 on', conf)): print(f'all liquid stocks {nm}: success {np.mean(ab[k] > 0):.1%}')
rng = np.random.default_rng(3); sh = []
for _ in range(200): k = conf & (rng.random(len(tt)) < .01); sh.append(day(k, ex)[0].mean())
print('random picks gross', f'{np.mean(sh):+.3%}'); json.dump(OUT, open(C + '/../out_e.json', 'w'), indent=1, default=float)
