"""Part F of PREREG.md: five years of NSE filings by kind, with price conditions. Usage: filings.py <cache>"""
import sys, os, json, glob, gzip, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; H = 3
KIND = {'order win': (r'bagging|awarding of order', r'\b(bagged|received|secured|awarded|won)\b.{0,80}\b(order|contract|letter of award|loa)\b'), 'acquisition': (r'^acquisition', None), 'capacity or start of production': (r'capacity addition|commencement of commercial', r'commence(d|ment).{0,40}(commercial|production)'),
 'buyback': (r'buy-?back', r'\bbuy-?back\b'), 'bonus or split': (r'^bonus|stock split|sub-?division', r'\bbonus (issue|shares?|equity)|stock split|sub-?division'), 'dividend': (r'^dividend', None), 'raising money': (r'issue of securities|raising of funds|rights issue|allotment of securities|qualified institution', r'preferential (issue|allotment)|qualified institution'),
 'rating raised': (None, r'rating.{0,120}\bupgrade'), 'rating cut': (None, r'rating.{0,120}\bdowngrade'), 'authority order or litigation': (r'^actions?\(?s?\)? ?(taken|initiated)|orders passed|litigation', None), 'director or auditor leaves': (r'resignation', None), 'tie-up, agreement or launch': (r'^agreements|tie up|joint venture|product launch|memorandum of understanding', None),
 'licence or approval': (r'key licen', r'\busfda\b|\bfda\b.{0,60}approv'), 'merger or demerger': (r'amalgamation|merger|scheme of arrangement', r'\bdemerger'), 'insolvency or default': (r'insolvency|default', None), 'press release': (r'^press release|^media release', None), 'investor meeting or presentation': (r'investor (meet|presentation)|con\. call', None),
 'exchange asks about price or volume': (r'spurt in volume|price movement', None), 'monthly business update': (r'monthly business', None), 'stake sale or disposal': (r'^sale or disposal|takeover regulations', None)}
VAGUE = r'^(general updates?|updates?|press release|media release|disclosure of material|credit rating)'
L = []
for f in sorted(glob.glob(C + '/filings/*.gz')): L += json.load(gzip.open(f, 'rt', encoding='utf8'))
d = pd.DataFrame(L).drop_duplicates('seq_id'); d['ts'] = pd.to_datetime(d.exchdisstime.where(d.exchdisstime.str.len() > 5, d.an_dt), format='%d-%b-%Y %H:%M:%S', errors='coerce'); d = d.dropna(subset=['ts']); print('filings', len(d), d.ts.min(), d.ts.max(), d.groupby(d.ts.dt.year).size().to_dict())
p = load(C); dn = np.array(p.days); SI = {s: i for i, s in enumerate(p.syms)}; d = d[d.symbol.isin(SI)].copy(); mi = d.ts.dt.hour * 60 + d.ts.dt.minute; day = d.ts.dt.strftime('%Y-%m-%d').values
a = np.searchsorted(dn, day); same = (a < p.D) & (dn[np.minimum(a, p.D - 1)] == day); d['r'] = a + (same & (mi.values >= 930)); d['night'] = ~same | (mi.values >= 930) | (mi.values < 540); d['s'] = d.symbol.map(SI); ds, tx = d.desc.str.lower().str.strip(), d.attchmntText.str.lower()
vg = ds.str.contains(VAGUE); kinds = {}
for k, (x, y) in KIND.items(): kinds[k] = (ds.str.contains(x) if x else False) | (vg & tx.str.contains(y) if y else False)
res = set(zip(*(lambda e: (e.s, e.r))(pd.read_pickle(C + '/results.pkl')))); rb = d[tx.str.contains(r'financial results?|audited results') & (ds.str.contains('outcome of board|financial result'))]; res |= set(zip(rb.s, rb.r)); near = res | {(s, r + 1) for s, r in res} | {(s, r - 1) for s, r in res}
F = p.F; ar = F['ret_1d'] - p.mkt[0][None]; idx = np.nancumsum(np.nan_to_num(p.mkt[0])); trend = idx > pd.Series(idx).rolling(100).mean().values
q = lambda k, s, i, hi: (lambda col: (col >= np.nanquantile(col[p.liq[:, i]], .8))[s] if hi else (col <= np.nanquantile(col[p.liq[:, i]], .3))[s])(F[k][:, i])
CO = {'': lambda s, i: True, 'up 3%+': lambda s, i: ar[s, i] >= .03, 'down 3%+': lambda s, i: ar[s, i] <= -.03, 'up 3%+ on volume 2x': lambda s, i: ar[s, i] >= .03 and F['volume_over_20d'][s, i] >= 2, 'volume 2x': lambda s, i: F['volume_over_20d'][s, i] >= 2, 'delivery 10pts above normal': lambda s, i: F['delivery_vs_20d'][s, i] >= 10,
 'near 250d high': lambda s, i: F['dist_high_250d'][s, i] >= -.05, 'strong momentum': lambda s, i: F['mom_12_1'][s, i] >= Q['m'][i], 'low volatility': lambda s, i: F['volatility_20d'][s, i] <= Q['v'][i], 'market above 100d': lambda s, i: trend[i], 'under Rs 50 cr a day': lambda s, i: p.adt[s, i] < 5e8}
lq = lambda k: np.where(p.liq, F[k], np.nan); Q = {'m': np.nanquantile(lq('mom_12_1'), .8, axis=0), 'v': np.nanquantile(lq('volatility_20d'), .3, axis=0)}
FW = {}
def fw(i):
    if i not in FW: x, lk = fwd(p, H, i); FW[i] = (x, lk, np.nanmean(np.where(p.liq[:, i], x, np.nan)))
    return FW[i]
sd = np.where(p.liq, ar, np.nan); vis = np.abs(ar) >= 2 * np.asarray(F['volatility_20d']); rows, desc = {}, []
for k, m in kinds.items():
    e = d[m].groupby(['s', 'r'], as_index=False).night.min(); e = [(s, r, n) for s, r, n in e.itertuples(index=False) if 130 <= r < p.D - 1 and (s, r) not in near and p.liq[s, r]]
    if not e: continue
    s_, r_ = np.array([x[0] for x in e]), np.array([x[1] for x in e]); y = np.asarray(F['ret_1d'])[s_, r_]; z = ar[s_, r_]; w = np.isfinite(y); md = np.nanmedian(np.where(p.liq, np.asarray(F['ret_1d']), np.nan), axis=0)[r_]; od = F['day_move'][s_, r_] - np.nanmean(np.where(p.liq, F['day_move'], np.nan), axis=0)[r_]
    desc.append(dict(kind=k, n=len(e), up=np.mean(y[w] > 0), beat_median=np.mean((y > md)[w]), visible=np.mean(vis[s_, r_][w]), visible_up=np.mean(z[w & vis[s_, r_]] > 0), day_v_market=np.nanmean(z), open_to_close=np.nanmean(od)))
    for s, r, n in e:
        for back, nm in ((0, ''), (1, 'bought at the first open')):
            i = r - back
            if back and not n: continue
            if i >= p.D - 1 - H or not p.liq[s, i]: continue
            x, lk, b = fw(i)
            if lk[s] or not np.isfinite(x[s]): continue
            c = cost(p.adt[s, i])[0]
            for cn, fn in (CO.items() if not back else (('', CO['']),)):
                if fn(s, i): rows.setdefault(f"{k}{' + ' + cn if cn else ''}{', ' + nm if nm else ''}", []).append((i, x[s] - b, x[s] - b - c, x[s] - c))
base = [np.nanmean(vis[:, i][p.liq[:, i]]) for i in range(130, p.D - 1)]; print(f"\nALL YEARS, session of the filing, no results nearby. Any stock any day: visible {np.mean(base):.1%}"); print((pd.DataFrame(desc).sort_values('visible', ascending=False).round(3)).to_string(index=False))
c1, c2 = np.searchsorted(dn, '2023-12-28') - H, np.searchsorted(dn, '2024-01-01'); R = []
for k, v in rows.items():
    v = np.array(v); a = v[v[:, 0] < c1]; g = pd.DataFrame(a).groupby(0).mean() if len(a) else None
    if len(a) >= 100 and len(g) >= 40: L_ = nw_lags(len(g), H); R.append((k, g[2].mean(), newey_west_t(g[2], L_)[2], g[1].mean(), newey_west_t(g[1], L_)[2]))
print('\nrules with enough trades in discovery', len(R)); OUT = {'described': desc}
for nm, od, col, sg in (('BUY', sorted(R, key=lambda r: -r[2])[:10], 2, 1), ('AVOID', sorted(R, key=lambda r: r[4])[:10], 1, -1)):
    print(f"\n{nm}: ten chosen on 2021-2023, judged 2024 on ({'net' if sg > 0 else 'gross'} excess over 3 sessions)"); OUT[nm] = []
    for r in od:
        v = np.array(rows[r[0]]); v = v[v[:, 0] >= c2]; g = pd.DataFrame(v).groupby(0).mean(); x = calibrated_nw(g[col], H, reps=2000); ok = x['mean'] * sg > 0 and x['p_cal'] < .005; u = v[:, 3]
        print(f"  {'PASS' if ok else 'fail'} {r[0]:66s} disc {r[1] if sg > 0 else r[3]:+.2%} t {r[2] if sg > 0 else r[4]:+.1f} | later {x['mean']:+.2%} t {x['t_nw']:+.2f} p {x['p_cal']:.4f} n {len(v)} days {len(g)} | success {np.mean(u > 0):.0%} win {u[u > 0].mean():+.1%} loss {u[u <= 0].mean():+.1%}")
        OUT[nm].append(dict(rule=r[0], disc=r[1] if sg > 0 else r[3], later=x['mean'], t=x['t_nw'], p=x['p_cal'], n=len(v), days=len(g), success=float(np.mean(u > 0)), ok=bool(ok)))
json.dump(OUT, open(C + '/../out_f.json', 'w'), indent=1, default=float)
