"""After-the-fact checks on analyze.py's readings (NOT pre-registered). Re-runs it on import. Usage: followup.py <cache_dir>"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from analyze import *
print('order wins: who loses, reader entry')
for lab, x in (('in session', orders[orders.ins]), ('overnight, buy the open', orders[~orders.ins]), ('value >= Rs 50 cr', orders[[adt[a, i] >= 5e8 for a, i in zip(orders.s, orders.di)]]), ('value 5-50 cr', orders[[adt[a, i] < 5e8 for a, i in zip(orders.s, orders.di)]])):
    test('  ' + lab, x, 1); test('  ' + lab, x, 3)
def med_(df, h):
    v = [held(e.ent, h)[0][e.s] for e in df.itertuples() if e.ent < D * NB and held(e.ent, h) is not None]; v = np.array(v); v = v[np.isfinite(v)]
    return f'median {np.median(v):+.2%}, mean without top and bottom 5% {np.sort(v)[len(v)//20:-len(v)//20].mean():+.2%}'
print('  1 session:', med_(orders, 1), '| 3 sessions:', med_(orders, 3))
Q = pd.concat([orders] * 20); Q = Q.assign(s=[rng.choice(np.where(liquid[:, x])[0]) for x in Q.di]); print('  random 1 session:', med_(Q, 1)); test('  random stocks', Q, 1)
def premove(df):
    R = []
    for e in df.itertuples():
        if e.ent >= D * NB: continue
        x = op[e.s, e.ent] / cl[e.s, e.pre] - 1
        if np.isfinite(x): R.append(x)
    return np.mean(R), np.median(R), len(R)
print('  move between publication and the reader entry (raw mean, median, n):', premove(orders))
print('\nboard meeting outcomes: size of the move by the session close')
for lab, x in (('board outcome', Rk[Rk.kind == 'board']), ('order', Rk[Rk.kind == 'order']), ('all major', Rh)):
    a = x.ard.dropna(); print(f'  {lab}: n={len(a)} |AR|>=3% {(a.abs()>=.03).mean():.0%} >=5% {(a.abs()>=.05).mean():.0%} fell 5%+ {(a<=-.05).mean():.0%} rose 5%+ {(a>=.05).mean():.0%}')
boardset = set(zip(maj[maj.kind == 'board'].s, maj[maj.kind == 'board'].di))
print('\nkinds with no board outcome in the same session')
for k in ('dividend', 'record date', 'board meeting intimation', 'acquisition', 'alteration of capital and fund raising', 'action', 'resignation of director/kmp/smp', 'news verification', 'order', 'capacity', 'merger', 'change in auditors'):
    x = kinds[kinds.kind == k]; summary(measure(x[[(s, i) not in boardset for s, i in zip(x.s, x.di)]]), k)
print('\nalert rule'); keepk, dropk = [], []
for o in OUT['kinds']:
    if o['name'].startswith(ASKED): continue
    few = o['n'] < 40; good = o['excess'] >= .05 and o['lo'] > 0
    (keepk if few or good else dropk).append((o['name'][:40], o['n'], round(o['excess'] * 100, 2), round(o['lo'] * 100, 1), round(o['hi'] * 100, 1)))
print(' keep', keepk); print(' drop', dropk, 'share of kind-events dropped', sum(x[1] for x in dropk) / len(Rk))
print('\nBSE filings, coverage of large moves')
import psycopg2; from dotenv import dotenv_values
con = psycopg2.connect(dotenv_values('.env')['POSTGRES_URL']); con.set_session(readonly=True)
z = pd.read_sql("SELECT symbols_json, published_at FROM news_sentiment_items WHERE source='BSE Announcements' AND published_at>='2026-08-12' AND published_at<'2026-12-25' AND symbols_json LIKE '[\"%%'", con)
bse = build([dict(symbol=json.loads(j)[0], t0=p, kind='bse') for j, p in zip(z.symbols_json, z.published_at)]); bs = set(zip(bse.s, bse.di))
for k, w in (('BSE filing', bs), ('NSE or BSE filing', bs | have['any filing']), ('anything + BSE', bs | have['anything'])): print(f'  {k}: large {np.mean([q in w for q in mv]):.0%} other {np.mean([q in w for q in nm]):.0%}')
mvd = pd.DataFrame(mv, columns=['s', 'di']); up = np.array([win(i * NB - 1, i * NB + NB - 1)[0][s] > 0 for s, i in mv])
print('large moves up', up.mean(), '| filing on up moves', np.mean([q in have['any filing'] for q, u in zip(mv, up) if u]), 'on down', np.mean([q in have['any filing'] for q, u in zip(mv, up) if not u]))
lg = set(mv); quiet = [q for q in mv + nm if q not in majset]
print('P(large move that session | major filing)', np.mean([(e.s, e.di) in lg for e in head.itertuples()]), '| no major filing', np.mean([q in lg for q in quiet]))
print('events used: calls', len(calls), 'P4 picks events', len(p4(3)))
