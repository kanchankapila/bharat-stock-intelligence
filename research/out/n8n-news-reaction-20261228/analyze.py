"""Pre-registered in PREREG.md. Usage: analyze.py <cache_dir>. Prints aggregates and writes results.json here."""
import sys, os, json, collections
import numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from indian_market_costs import round_trip_cost_bps
C, HERE = sys.argv[1], os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(20261228)
NB, L, LIQ, H = 25, 20, 5e7, 3
OUT = {}

# ---------- price panel ----------
b = pd.read_pickle(C + '/bars.pkl')
ist = b.datetime.dt.tz_convert('Asia/Kolkata')
mins = ist.dt.hour * 60 + ist.dt.minute - 555
ok = (ist.dt.second == 0) & (mins % 15 == 0) & mins.between(0, 360) & (b.close > 0) & (b.open > 0)
b, ist, mins = b[ok], ist[ok], mins[ok]
day = ist.dt.strftime('%Y-%m-%d')
cnt = day.groupby(day).size(); days = sorted(cnt[cnt > 0.3 * cnt.median()].index)   # drops special short sessions
DI = {d: i for i, d in enumerate(days)}
syms = sorted(b.symbol.unique()); SI = {s: i for i, s in enumerate(syms)}
keep = day.isin(DI).values; b, day, mins = b[keep], day[keep], mins[keep]
S, D = len(syms), len(days)
cl, op, hi, lo = (np.full((S, D * NB), np.nan) for _ in range(4))
r = b.symbol.map(SI).values; c = day.map(DI).values * NB + (mins // 15).values
for a, col in ((cl, 'close'), (op, 'open'), (hi, 'high'), (lo, 'low')): a[r, c] = b[col].values
d = pd.read_pickle(C + '/daily.pkl').sort_values(['symbol', 'date'])
d = d[(d.is_suspect != 1) & (d.close > 0)]
d['adt'] = (d.close * d.volume).groupby(d.symbol).transform(lambda x: x.rolling(20, min_periods=15).median().shift(1))
adt, dcl = np.full((S, D), np.nan), np.full((S, D), np.nan)
d = d[d.symbol.isin(SI) & d.date.isin(DI)]
adt[d.symbol.map(SI), d.date.map(DI)] = d.adt; dcl[d.symbol.map(SI), d.date.map(DI)] = d.close
last = cl[:, NB - 1::NB]
bad = np.abs(last / dcl - 1) > 0.03
bv = pd.read_pickle(C + '/bad.pkl')
for s, x in zip(bv.symbol, bv.d):
    if s in SI and x in DI: bad[SI[s], DI[x]] = True
badbar = np.repeat(bad, NB, axis=1)
for a in (cl, op, hi, lo): a[badbar] = np.nan
last = cl[:, NB - 1::NB]
liquid = adt >= LIQ
ca = pd.read_pickle(C + '/ca.pkl'); ca = ca[ca.action_type.str.upper().str.contains('SPLIT|BONUS|RIGHTS')]
exd = collections.defaultdict(list)
for s, x in zip(ca.symbol, ca.ex_date): exd[s].append(pd.Timestamp(x))
def ca_near(s, di):
    t = pd.Timestamp(days[di]); return any(-15 <= (t - x).days <= 31 for x in exd.get(s, []))
print(f'panel {S} stocks x {D} sessions {days[0]}..{days[-1]}; bad stock-sessions dropped {bad.sum()}; liquid per day {int(np.median(liquid.sum(0)[25:]))}')

# ---------- returns ----------
_m = {}
def win(pre, end, j=None, how='median'):
    """Stock return from the close of flat bar `pre` to the close of `end`, minus the universe's."""
    k = (pre, end, how)
    if k not in _m:
        x = cl[:, end] / cl[:, pre] - 1; x[np.abs(x) > 0.6] = np.nan
        u = x[liquid[:, end // NB]]
        _m[k] = (x - (np.nanmedian(u) if how == 'median' else np.nanmean(u)), x)
    return _m[k]
def visible(s, pre, end):
    """(AR, bigger than on all previous 20 sessions, that threshold) for the same clock window."""
    if pre - NB * L < 0: return None
    x = win(pre, end)[0][s]; h = np.array([abs(win(pre - NB * j, end - NB * j)[0][s]) for j in range(1, L + 1)])
    h = h[np.isfinite(h)]
    if not np.isfinite(x) or len(h) < 18: return None
    return x, abs(x) > h.max(), h.max()
_e = {}
def held(ent, hold):
    """(mean-benchmarked return, raw) for all stocks: open of flat bar `ent` to the close of the hold-th session."""
    k = (ent, hold)
    if k not in _e:
        end = (ent // NB + hold - 1) * NB + NB - 1
        if end >= D * NB: _e[k] = None
        else:
            x = cl[:, end] / op[:, ent] - 1; x[np.abs(x) > 0.6] = np.nan
            _e[k] = (x - np.nanmean(x[liquid[:, ent // NB]]), x)
    return _e[k]

# ---------- event placement ----------
def place(t0):
    """session, last bar ended by t0 (flat), end of the 60-minute window, entry bar, in-session flag"""
    t = pd.Timestamp(t0).tz_convert('Asia/Kolkata'); x = t.strftime('%Y-%m-%d'); m = t.hour * 60 + t.minute + t.second / 60 - 555
    if x in DI and 0 <= m < 375:
        di = DI[x]; k = int(m // 15); f = di * NB + k
        ent = di * NB + int(np.ceil((m + 20) / 15)) if m <= 340 else (di + 1) * NB
        return di, f - 1, min(f + 3, di * NB + NB - 1), ent, True
    di = DI[x] if x in DI and m < 0 else next((i for i, q in enumerate(days) if q > x), None)
    if di is None or di == 0: return None
    ent = di * NB + (1 if x in DI and x == days[di] and m > -20 else 0)
    return di, di * NB - 1, di * NB + 3, ent, False
def build(rows):
    out = []
    for e in rows:
        if e['symbol'] not in SI: continue
        p = place(e['t0'])
        if p is None: continue
        s, (di, pre, end, ent, ins) = SI[e['symbol']], p
        if not liquid[s, di] or ca_near(e['symbol'], di): continue
        out.append(dict(e, s=s, di=di, pre=pre, end=end, ent=ent, ins=ins))
    return pd.DataFrame(out)
def one_per(df, cols): return df.sort_values('t0').drop_duplicates(cols)

ev = json.load(open(C + '/events.json'))
allf = build(ev)
ASKED = ('news verification', 'rumour verification', 'price movement', 'spurt in volume')
allf['asked'] = allf.kind.str.startswith(ASKED)
maj = allf[allf.major]
majset = collections.defaultdict(list)
for s, di, t in zip(maj.s, maj.di, maj.t0): majset[(s, di)].append(pd.Timestamp(t))
kinds = one_per(maj, ['s', 'di', 'kind'])
head = one_per(maj[~maj.asked], ['s', 'di'])
print(f'filings on liquid stocks {len(allf)}, major {len(maj)}, stock-sessions {len(head)} (in session {head.ins.mean():.0%})')

# ---------- visible effect and matched control ----------
def measure(df):
    R = []
    for e in df.itertuples():
        v = visible(e.s, e.pre, e.end)
        if v is None: continue
        q = None
        if (e.s, e.di - 7) not in majset and (e.s, e.di - 8) not in majset: q = visible(e.s, e.pre - 7 * NB, e.end - 7 * NB)
        dayend = e.di * NB + NB - 1
        ard, rawd = win(e.pre, dayend)[0][e.s], win(e.pre, dayend)[1][e.s]
        cross = np.nan
        if v[1]:
            for f in range(e.pre + 1, e.end + 1):
                a = win(e.pre, f)[0][e.s]
                if np.isfinite(a) and a * np.sign(v[0]) > v[2]: cross = f - e.pre; break
        pers = {n: (win(e.pre, dayend + n * NB)[0][e.s] if dayend + n * NB < D * NB else np.nan) for n in (0, 3, 5, 10)}
        R.append(dict(di=e.di, ins=e.ins, kind=e.kind, ar=v[0], vis=v[1], cvis=np.nan if q is None else float(q[1]), ard=ard, rawd=rawd, cross=cross,
                      sentiment=e.sentiment, **{f'p{n}': x for n, x in pers.items()}))
    return pd.DataFrame(R)
def ci(R):
    """matched excess visible rate with a date-cluster bootstrap 95% interval"""
    P = R.dropna(subset=['cvis']); g = P.assign(x=P.vis.astype(float) - P.cvis).groupby('di').x.agg(['sum', 'size']).values
    if len(g) < 5: return np.nan, np.nan, np.nan
    i = rng.integers(0, len(g), (2000, len(g))); bs = g[i, 0].sum(1) / g[i, 1].sum(1)
    return g[:, 0].sum() / g[:, 1].sum(), *np.percentile(bs, [2.5, 97.5])
def summary(R, name):
    x, l, u = ci(R)
    o = dict(name=name, n=len(R), dates=R.di.nunique(), visible=R.vis.mean(), control=R.cvis.mean(), excess=x, lo=l, hi=u,
             up=(R.ard > 0).mean(), up_raw=(R.rawd > 0).mean(), mean_ar=R.ard.mean(), med_abs=R.ard.abs().median(), vis_up=(R[R.vis].ar > 0).mean() if R.vis.any() else np.nan)
    print(f"{name[:44]:44s} n={o['n']:5d} d={o['dates']:3d} visible {o['visible']:.1%} control {o['control']:.1%} excess {x:+.1%} [{l:+.1%},{u:+.1%}] | beat mkt {o['up']:.0%} rose {o['up_raw']:.0%} meanAR {o['mean_ar']:+.2%} med|AR| {o['med_abs']:.2%} visible-up {o['vis_up']:.0%}")
    return o
print('\n== visible effect (first major filing per stock-session) ==')
Rh = measure(head); Rk = measure(kinds)
OUT['headline'] = [summary(Rh, 'ALL major filings'), summary(Rh[Rh.ins], ' in session'), summary(Rh[~Rh.ins], ' overnight')]
minor = one_per(allf[~allf.major & ~allf.asked], ['s', 'di'])
minor = minor[[(s, di) not in majset for s, di in zip(minor.s, minor.di)]]
OUT['headline'].append(summary(measure(minor), 'filings n8n ignores (routine)'))
print('-- by kind'); OUT['kinds'] = [summary(Rk[Rk.kind == k], k) for k, n in Rk.kind.value_counts().items() if n >= 15]
print('-- by the site sentiment label'); OUT['sentiment'] = [summary(g, 'label ' + str(k)) for k, g in Rh.groupby('sentiment')]

print('\n== timing ==')
V = Rh[Rh.vis]
for nm, g in (('in session', V[V.ins]), ('overnight', V[~V.ins])):
    c = g.cross.value_counts(normalize=True).sort_index(); print(nm, 'visible events', len(g), 'first bar in which it became visible:', {int(k): f'{x:.0%}' for k, x in c.items()})
    OUT['cross_' + nm] = {int(k): float(x) for k, x in c.items()}
    for sg, w in ((1, 'up'), (-1, 'down')):
        q = g[np.sign(g.ar) == sg]; vals = {n: float((q[f'p{n}'] * sg).mean()) for n in (0, 3, 5, 10)}
        same = float((q.p5 * sg > 0).mean()); print(f'   visible {w} n={len(q)}: mean move at 60 min {(q.ar*sg).mean():.2%}, day close {vals[0]:.2%}, +3 {vals[3]:.2%}, +5 {vals[5]:.2%}, +10 {vals[10]:.2%}; same side after 5 days {same:.0%}')
        OUT[f'path_{nm}_{w}'] = dict(n=len(q), m60=float((q.ar * sg).mean()), **{f'd{n}': x for n, x in vals.items()}, same5=same)
def bar_ratio(df, off, shift=0):
    a = []; h = []
    for e in df.itertuples():
        f = e.pre + 1 + off - shift * NB
        if f // NB != e.di - shift or f % NB == 0 or f - NB * L < 1: continue
        x = win(f - 1, f)[0][e.s]; q = [abs(win(f - 1 - NB * j, f - NB * j)[0][e.s]) for j in range(1, L + 1)]
        if np.isfinite(x) and np.isfinite(q).sum() >= 15: a.append(abs(x)); h.append(np.nanmean(q))
    return np.mean(a) / np.mean(h), len(a)
ins = head[head.ins & (head.pre % NB != NB - 1)]
print('15-minute bars, move size against normal (event | control 7 sessions earlier); bar 0 holds the publication')
OUT['bars'] = {}
for o in range(-4, 13):
    x, n = bar_ratio(ins, o); y, _ = bar_ratio(ins, o, 7); OUT['bars'][o] = (x, y, n); print(f'  bar {o:+d}: {x:.2f} | {y:.2f}  n={n}')
def day_ratio(df, off, shift=0):
    a = []; h = []
    for e in df.itertuples():
        i = e.di + off - shift
        if i < L + 6 or i >= D: continue
        f = i * NB + NB - 1; x = win(f - NB, f)[0][e.s]; base = e.di - shift - 6
        q = [abs(win((base - j) * NB + NB - 1 - NB, (base - j) * NB + NB - 1)[0][e.s]) for j in range(0, L) if (base - j) >= 1]
        if np.isfinite(x) and np.isfinite(q).sum() >= 10: a.append(abs(x)); h.append(np.nanmean(q))
    return np.mean(a) / np.mean(h), len(a)
OUT['days'] = {}; print('by day (0 = the reaction session)')
for o in range(-5, 11):
    x, n = day_ratio(head, o); OUT['days'][o] = (x, n); print(f'  day {o:+d}: {x:.2f} n={n}')

# ---------- primary tests ----------
def nw(x, lag):
    x = np.asarray(x, float); n = len(x); m = x.mean(); e = x - m; v = e @ e / n
    for j in range(1, lag + 1): v += 2 * (1 - j / (lag + 1)) * (e[j:] @ e[:-j]) / n
    return m, m / np.sqrt(v / n) if v > 0 else np.nan
def test(name, df, hold=H, cost=True, sign=1, col=None):
    R = []
    for e in df.itertuples():
        z = held(e.ent, hold) if e.ent < D * NB else None
        if z is None or not np.isfinite(z[0][e.s]): continue
        if hi[e.s, e.ent] == lo[e.s, e.ent] and abs(op[e.s, e.ent] / cl[e.s, e.ent - 1] - 1) > 0.015: continue
        g = z[0][e.s] if col is None else getattr(e, col)
        k = round_trip_cost_bps(trade_type='delivery', adt=adt[e.s, e.di]) if cost else 0
        R.append((e.ent // NB, g, g - k, z[1][e.s]))
    if len(R) < 10: print(f'{name}: only {len(R)}'); return dict(name=name, n=len(R))
    R = pd.DataFrame(R, columns=['di', 'g', 'net', 'raw']); G = R.groupby('di')[['g', 'net']].mean()
    mg, tg = nw(G.g, hold); mn, tn = nw(G.net, hold); h = len(G) // 2
    o = dict(name=name, hold=hold, n=len(R), dates=len(G), windows=len(G) / hold, gross=mg, t_gross=tg, net=mn, t_net=tn, h1=G.net[:h].mean(), h2=G.net[h:].mean(), win_net=(R.net > 0).mean(), rose=(R.raw > 0).mean())
    print(f"{name[:46]:46s} h={hold:2d} n={o['n']:4d} dates={o['dates']:3d} gross {mg:+.2%} (t {tg:+.2f}) net {mn:+.2%} (t {tn:+.2f}) halves {o['h1']:+.2%}/{o['h2']:+.2%} beat mkt after cost {o['win_net']:.0%} rose {o['rose']:.0%}")
    return o
orders = one_per(maj[maj.kind == 'order'], ['s', 'di'])
trig = head.copy(); trig['ent'] = np.where(trig.ent == trig.di * NB, trig.ent + 1, trig.ent)
tv = [visible(e.s, e.pre, e.ent - 1) for e in trig.itertuples()]
trig['tr'] = [0 if v is None or not v[1] else np.sign(v[0]) for v in tv]
rec = pd.read_pickle(C + '/recs.pkl'); rec['g'] = pd.to_datetime(rec.generated_at, utc=True, format='ISO8601')
lists = sorted(((g, set(x.symbol.map(SI).dropna().astype(int))) for g, x in rec.groupby('g') if len(x) >= 20), key=lambda z: z[0])
def p4(hold):
    R = []
    for e in head.itertuples():
        t = pd.Timestamp(e.t0); L_ = [x for x in lists if x[0] < t]
        if not L_ or (t - L_[-1][0]).days > 4 or e.s not in L_[-1][1] or e.ent >= D * NB: continue
        z = held(e.ent, hold)
        if z is None: continue
        o = [z[1][s] for s in L_[-1][1] if s != e.s and liquid[s, e.di] and not any(q <= t for q in majset.get((s, e.di), []))]
        o = [x for x in o if np.isfinite(x)]
        if len(o) >= 10 and np.isfinite(z[1][e.s]): R.append(dict(s=e.s, di=e.di, ent=e.ent, diff=z[1][e.s] - np.mean(o)))
    return pd.DataFrame(R)
calls = build(json.load(open(C + '/calls.json')))
calls = calls.sort_values('t0'); calls = calls[calls.groupby('s').di.diff().fillna(99) > 5]
calls['ent'] = [(e.di + 1) * NB if e.ins else e.di * NB for e in calls.itertuples()]
P = []
print('\n== harness check: random stocks, same dates and entry bars =='); q = pd.concat([orders] * 20)
q = q.assign(s=[rng.choice(np.where(liquid[:, x])[0]) for x in q.di]); OUT['harness'] = test('random stocks', q)
print('\n== primary tests, 3 sessions, bar |t| >= 2.58 ==')
SETS = [('P1 order wins, buy', orders, True, None), ('P2 already visibly up, buy', trig[trig.tr > 0], True, None), ('P3 already visibly down (avoid?)', trig[trig.tr < 0], False, None), ('P5 broker buy-call headlines, buy', calls, True, None)]
for n, x, c_, k in SETS: P.append(test(n, x, cost=c_, col=k))
P.append(test('P4 picks with a filing minus other picks', p4(H), cost=False, col='diff'))
print('-- secondary horizons')
for h_ in (1, 5, 10):
    for n, x, c_, k in SETS: P.append(test(n, x, h_, c_, k))
    P.append(test('P4 picks with a filing minus other picks', p4(h_), h_, False, 'diff'))
OUT['tests'] = P

# ---------- if n8n were the only source ----------
print('\n== coverage of large moves ==')
med = pd.read_pickle(C + '/media.pkl')
med['tags'] = med.symbols_json.map(json.loads); med = med[med.tags.map(len) == 1]
DIRECT = {'Hindu BusinessLine', 'ET Stocks in News', 'ET Stock Ideas', 'LiveMint Markets', 'CNBC TV18 Markets', 'Tradebrains', 'Business Standard Markets'}
med = build([dict(symbol=t[0], t0=p, source=s, kind='headline', sentiment=None) for t, p, s in zip(med.tags, med.published_at, med.source)])
have = {'major filing': set(majset), 'any filing': set(zip(allf.s, allf.di)), 'n8n own papers': set(zip(med[med.source.isin(DIRECT)].s, med[med.source.isin(DIRECT)].di)), 'other site feeds': set(zip(med[~med.source.isin(DIRECT)].s, med[~med.source.isin(DIRECT)].di))}
mv, nm = [], []
for i in range(L + 10, D):
    f = i * NB + NB - 1; x = win(f - NB, f)[0]
    h_ = np.nanmax(np.abs(np.array([win(f - NB - NB * j, f - NB * j)[0] for j in range(1, L + 1)])), axis=0)
    for s in np.where(liquid[:, i] & np.isfinite(x))[0]:
        if ca_near(syms[s], i): continue
        (mv if abs(x[s]) >= 0.05 and abs(x[s]) > h_[s] else nm).append((s, i))
print('large moves', len(mv), 'other stock-sessions', len(nm)); cov = {}
have['filing or n8n paper'] = have['any filing'] | have['n8n own papers']; have['anything'] = have['filing or n8n paper'] | have['other site feeds']
for k, z in have.items():
    cov[k] = (np.mean([q in z for q in mv]), np.mean([q in z for q in nm])); print(f'  {k:22s} on large moves {cov[k][0]:.0%} | on other days {cov[k][1]:.0%}')
OUT['coverage'] = dict(n=len(mv), **{k: tuple(map(float, x)) for k, x in cov.items()})
paper = one_per(med[med.source.isin(DIRECT)], ['s', 'di']); other = one_per(med[~med.source.isin(DIRECT)], ['s', 'di'])
OUT['media'] = [summary(measure(paper), 'n8n own newspaper headlines'), summary(measure(other), 'other site headlines')]
pi = paper[paper.ins & (paper.pre % NB != NB - 1)]; OUT['paper_bars'] = {}
print('  headline timing, bar move size against normal:', end=' ')
for o in range(-4, 9): x, n = bar_ratio(pi, o); OUT['paper_bars'][o] = (x, n); print(f'{o:+d}:{x:.2f}', end=' ')
print()
json.dump(OUT, open(HERE + '/results.json', 'w'), indent=1, default=lambda x: x.item() if hasattr(x, 'item') else str(x))
