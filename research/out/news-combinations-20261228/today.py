"""Part B: what was known before 09:15 about risers, 2026-08-12 on and today. Usage: today.py <cache> <calls.json>"""
import sys, os, json, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; p = load(C); dn = np.array(p.days); D0 = np.searchsorted(dn, '2026-08-12'); TD = p.D - 1; OPEN = (pd.to_datetime(pd.Series(dn)) + pd.Timedelta(hours=9, minutes=15)).values
n = pd.read_csv(C + '/news.csv'); n['ts'] = pd.to_datetime(n.ts.str[:19]); n = n[n.ts.dt.strftime('%H:%M:%S') != '00:00:00']; n['tags'] = n.symbols_json.map(json.loads); a = n[n.source == 'NSE Announcements'].copy(); a['s'] = a.tags.str[0]
a[['s', 'txt']].assign(ts=a.ts.astype(str)).to_json(C + '/ann.json', orient='records'); subprocess.run(['node', os.path.join(C, '..', 'today_prep.mjs'), C + '/ann.json', C + '/ann2.json'], check=True); a = pd.read_json(C + '/ann2.json'); a['ts'] = pd.to_datetime(a.ts)
hd = n[(n.source != 'NSE Announcements') & (n.source != 'BSE Announcements') & (n.tags.map(len) <= 2)].explode('tags').rename(columns={'tags': 's'})
def sess(ts): return np.searchsorted(OPEN, ts.values, 'right')     # first session that opens after it was published
for x in (a, hd): x['t'] = sess(x.ts)
def flag(df, back=0):
    M_ = np.zeros((p.S, p.D), bool)
    for s, t in zip(df.s, df.t):
        if s in p.SI:
            for k in range(back + 1):
                if t + k < p.D: M_[p.SI[s], t + k] = True
    return M_
kd = a.kind.fillna(''); FL = {'results or board outcome filed': flag(a[kd == 'board']), 'order win filed': flag(a[kd == 'order']), 'any major filing': flag(a[a.major]), 'any filing': flag(a), 'headline since last close': flag(hd), 'headline in 5 sessions': flag(hd, 4), 'positive headline since last close': flag(hd[hd.sentiment_score > .2]), 'negative headline since last close': flag(hd[hd.sentiment_score < -.2])}
bc = pd.DataFrame(json.load(open(sys.argv[2]))); bc['s'] = bc.symbol; bc['t'] = sess(pd.to_datetime(bc.t0.str[:19]) + pd.Timedelta(minutes=330)); FL['broker buy headline in 5 sessions'] = flag(bc, 4)
cal = pd.read_csv(C + '/cal.csv'); cal['k'] = pd.to_datetime(cal.known.str[:19]) + pd.Timedelta(minutes=330); cal['s'] = cal.symbol; cal['t'] = [p.DI.get(str(x)[:10], 10 ** 6) for x in cal.result_date]; cal = cal[cal.t < p.D]; cal = cal[cal.k.values < OPEN[cal.t.values]]; FL['results due today'] = flag(cal)
rk = pd.read_csv(C + '/rank.csv'); rk['g'] = pd.to_datetime(rk.g.str[:19]) + pd.Timedelta(minutes=330); gs = np.sort(rk.g.unique()); sz = rk.groupby('g').size(); full = np.array([g for g in gs if sz[g] > 800]); RK = {}
buy, rnk = np.zeros((p.S, p.D), bool), np.full((p.S, p.D), np.nan)
for t in range(D0, p.D):
    q = full[(full < OPEN[t]) & (full > OPEN[t] - np.timedelta64(100, 'h'))]
    if len(q): d = rk[rk.g == q[-1]].drop_duplicates('symbol'); d = d[d.symbol.isin(p.SI)]; k = d.symbol.map(p.SI).values; buy[k, t] = d.classification.isin(['Buy', 'Strong Buy']).values; rnk[k, t] = d.unified_score.rank(pct=True).values; RK[t] = str(q[-1])
FL['our Buy label'] = buy; FL['our top 10% score'] = rnk >= .9
def st(k, th, up=True): x = np.asarray(p.F[k]); y = np.zeros_like(x, bool); y[:, 1:] = (x[:, :-1] >= th) if up else (x[:, :-1] <= th); return y
FL['volume 2x yesterday'] = st('volume_over_20d', 2); FL['up 3%+ yesterday'] = st('ret_1d', .03); FL['down 3%+ yesterday'] = st('ret_1d', -.03, False); FL['up 20%+ in 20 sessions'] = st('ret_20d', .2); FL['within 2% of 250-day high'] = st('dist_high_250d', -.02); FL['volatile (3%+ a day)'] = st('volatility_20d', .03); FL['delivery 10 points above normal'] = st('delivery_vs_20d', 10); FL['delivery 60%+'] = st('delivery_pct', 60); FL['quiet range (5d under 70% of 20d)'] = st('range_5_over_20', .7, False)
ca = pd.read_csv(C + '/px.csv', nrows=1); r = p.C / np.concatenate([np.full((p.S, 1), np.nan), p.C[:, :-1]], 1) - 1; r[np.abs(r) > .35] = np.nan; liq = np.zeros_like(p.liq); liq[:, 1:] = p.liq[:, :-1]
hi250 = pd.DataFrame(p.H.T).rolling(250, min_periods=120).max().shift().values.T; hi20 = pd.DataFrame(p.H.T).rolling(20).max().shift().values.T
gapm = p.O / np.concatenate([np.full((p.S, 1), np.nan), p.C[:, :-1]], 1) - 1; oc = p.C / p.O - 1
OUT = {}
def tab(T_, nm, target):
    R = []
    for k, M_ in FL.items():
        A = [];
        for t in T_:
            m = liq[:, t] & np.isfinite(r[:, t]); u = m & target(t); d = m & (r[:, t] <= -.04); rest = m & ~u
            if M_[:, t].sum() == 0 or not u.any(): continue
            A.append((M_[u, t].mean(), M_[rest, t].mean(), M_[d, t].mean() if d.any() else np.nan, u[M_[:, t] & m].mean() if (M_[:, t] & m).any() else np.nan, u.sum() / m.sum(), np.nanmean(oc[M_[:, t] & m, t]) - np.nanmean(oc[m, t]) if (M_[:, t] & m).any() else np.nan))
        if not A: continue
        A = np.array(A); e = A[:, 5]; e = e[np.isfinite(e)]; R.append(dict(sign=k, days=len(A), risers=A[:, 0].mean(), others=A[:, 1].mean(), fallers=np.nanmean(A[:, 2]), chance=np.nanmean(A[:, 3]), base=A[:, 4].mean(), after_open=e.mean(), t_after=e.mean() / e.std(ddof=1) * np.sqrt(len(e)) if len(e) > 20 else np.nan))
    D = pd.DataFrame(R); print('\n' + nm); print('  risers/others/fallers = share of each group showing the sign beforehand; chance = P(target | sign), base = P(target)'); print(D.round(3).to_string(index=False)); OUT[nm] = D.to_dict('records')
past = range(D0, TD); g4 = lambda t: r[:, t] >= .04; nh = lambda t: p.C[:, t] > hi250[:, t]
bar = pd.read_csv(C + '/today.csv').bar.max(); print('today to bar starting', bar, 'UTC; last ranking used', RK.get(TD))
m = liq[:, TD] & np.isfinite(r[:, TD]); print('today liquid', m.sum(), 'up 4%+', (m & g4(TD)).sum(), 'down 4%+', (m & (r[:, TD] <= -.04)).sum(), 'new 250d high', (m & nh(TD)).sum(), 'touched', (m & (p.H[:, TD] > hi250[:, TD])).sum(), 'new 20d high', (m & (p.C[:, TD] > hi20[:, TD])).sum(), 'median move', f'{np.nanmedian(r[m, TD]):+.2%}')
tab([TD], 'TODAY, up 4%+', g4); tab(past, 'LAST 91 SESSIONS, up 4%+', g4); tab([TD], 'TODAY, at a new 250-day high', nh); tab(past, 'LAST 91 SESSIONS, closing at a new 250-day high', nh)
a_ = [(np.nanmean(gapm[liq[:, t] & g4(t), t]), np.nanmean(oc[liq[:, t] & g4(t), t]), np.mean(gapm[liq[:, t] & g4(t), t] > .02)) for t in past]; print('\nrisers, last 91 sessions: opening gap', f'{np.mean([x[0] for x in a_]):+.1%}', 'after the open', f'{np.mean([x[1] for x in a_]):+.1%}', 'gapped 2%+', f'{np.mean([x[2] for x in a_]):.0%}')
NAMES = ['any major filing', 'any filing', 'headline since last close', 'headline in 5 sessions', 'results due today', 'our Buy label', 'volume 2x yesterday', 'up 3%+ yesterday', 'within 2% of 250-day high', 'delivery 10 points above normal', 'volatile (3%+ a day)']
u = np.where(m & (g4(TD) | nh(TD)))[0]; u = u[np.argsort(-r[u, TD])]; sub = a[a.major & (a.t == TD)].groupby('s').subj.first(); T_ = []
for s in u: T_.append(dict(stock=p.syms[s], move=f'{r[s, TD]:+.1%}', gap=f'{gapm[s, TD]:+.1%}', after_open=f'{oc[s, TD]:+.1%}', high250=bool(nh(TD)[s]), rank=None if np.isnan(rnk[s, TD]) else int(rnk[s, TD] * 100), filing=sub.get(p.syms[s], ''), signs='; '.join(k for k in NAMES if FL[k][s, TD])))
Z = pd.DataFrame(T_); print('\nTODAY by name (', len(Z), ')'); print(Z.head(45).to_string(index=False)); info = ['any filing', 'headline since last close', 'results due today']; print('risers of 4%+ with no filing, headline or results date beforehand:', np.mean([not any(FL[k][s, TD] for k in info) for s in np.where(m & g4(TD))[0]]).round(2))
OUT['names'] = T_; json.dump(OUT, open(C + '/../out_today.json', 'w'), indent=1, default=float)
