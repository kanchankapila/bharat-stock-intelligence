"""Part G of PREREG.md: margin funding and reported short selling. Usage: positioning.py <cache>"""
import sys, os, glob, io, zipfile, csv; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; H = 5; p = load(C); SI = {s: i for i, s in enumerate(p.syms)}; dn = {d: i for i, d in enumerate(p.days)}; fl = lambda x: float(str(x).replace(',', '') or 'nan')
M = np.full((p.S, p.D), np.nan, 'float32')
for f in glob.glob(C + '/mtf/*.zip'):
    i = dn[os.path.basename(f)[:10]]
    if not zipfile.is_zipfile(f): print('not an archive', os.path.basename(f)); continue
    z = zipfile.ZipFile(f)
    if not z.namelist(): print('empty archive', os.path.basename(f)); continue
    rows = list(csv.reader(io.StringIO(z.read(next(m for m in z.namelist() if m.lower().endswith('.csv'))).decode('utf8', 'replace')))); k = next(j for j, r in enumerate(rows) if r and r[0].strip().lower() == 'symbol')
    for r in rows[k + 1:]:
        if len(r) >= 4 and r[0].strip() in SI and r[-1 if r[-1].strip() else -2].strip():
            try: M[SI[r[0].strip()], i] = fl(r[3]) * 1e5
            except ValueError: pass
Q = np.zeros((p.S, p.D), 'float32'); seen = np.zeros(p.D, bool)
for f in glob.glob(C + '/short/*.csv'):
    pub = dn[os.path.basename(f)[:10]]; seen[pub] = True
    for r in csv.DictReader(io.StringIO(open(f, encoding='utf8', errors='replace').read().lstrip('\ufeff'))):
        r = {(k or '').strip(): v for k, v in r.items()}; s = (r.get('Symbol Name') or r.get('Security Symbol') or '').strip()
        if s in SI:
            try: Q[SI[s], pub] += fl(r['Quantity'])
            except (ValueError, KeyError): pass
mt = [i for i in range(p.D) if np.isfinite(M[:, i]).sum() > 300]; print('margin files read', len(mt), p.days[mt[0]], p.days[mt[-1]], 'stocks a file', int(np.median([np.isfinite(M[:, i]).sum() for i in mt])), '| short files', int(seen.sum()), 'listed stocks a day', np.round(np.mean([(Q[:, i] > 0).sum() for i in np.where(seen)[0]]), 1))
av = pd.DataFrame(p.V.T).rolling(20, min_periods=15).mean().values.T if hasattr(p, 'V') else p.adt / p.C
def outcome(i):
    if i + 1 + H > p.D - 2: return None
    return fwd(p, H, i + 1)
def ics(nm, get, days):
    R = []; B = []
    for n, i in enumerate(days):
        o = outcome(i); v = get(n, i)
        if o is None or v is None: continue
        x, lk = o; w = p.liq[:, i] & np.isfinite(v) & np.isfinite(x) & ~lk
        if w.sum() < 25: continue
        R.append(ic(v[w], x[w])); m = np.nanmean(np.where(p.liq[:, i], x, np.nan)); k = np.where(w)[0]
        for sg in (1, -1): t = k[np.argsort(-sg * v[k])[:20]]; B.append((i, sg, np.mean(x[t]) - m, np.mean(x[t]) - m - np.mean(cost(p.adt[t, i])), np.mean(x[t] - cost(p.adt[t, i]) > 0)))
    R = np.array(R, float); mu, t = nw(R, 1); h = len(R) // 2; b = pd.DataFrame(B, columns=['i', 'sg', 'g', 'n', 's']); ok = abs(t) >= 2.58 and R[:h].mean() * R[h:].mean() > 0
    print(f"{'REAL' if ok else 'no  '} {nm:46s} weeks {len(R)} IC {mu:+.3f} t {t:+.2f} halves {R[:h].mean():+.3f} {R[h:].mean():+.3f}", end='')
    for sg, l in ((1, 'highest 20'), (-1, 'lowest 20')): q = b[b.sg == sg]; c = calibrated_nw(q.n.reset_index(drop=True), 1, reps=2000); print(f" | {l}: gross {q.g.mean():+.2%} net {q.n.mean():+.2%} t {c['t_nw']:+.2f} p {c['p_cal']:.3f} success {q.s.mean():.0%}", end='')
    print()
ics('margin funding, days of trading', lambda n, i: M[:, i] / p.adt[:, i], mt); ics('margin funding change, 1 week', lambda n, i: None if n < 1 else (M[:, i] - M[:, mt[n - 1]]) / p.adt[:, i], mt); ics('margin funding change, 4 weeks', lambda n, i: None if n < 4 else (M[:, i] - M[:, mt[n - 4]]) / p.adt[:, i], mt)
wk = np.where(seen)[0][5::5]; s5 = lambda i: Q[:, i - 4:i + 1].sum(axis=1); ics('short selling reported, 5 days (listed only)', lambda n, i: np.where(s5(i) > 0, s5(i) / av[:, i], np.nan), wk); ics('on the short-selling list at all', lambda n, i: (s5(i) > 0).astype(float), wk)
