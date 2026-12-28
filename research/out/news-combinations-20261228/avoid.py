"""After-the-fact check (NOT pre-registered): stocks that fall on results against stocks that fall without results. Usage: avoid.py <cache>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; p = load(C); dn = np.array(p.days); ar = p.F['ret_1d'] - p.mkt[0][None, :]; ev = pd.read_pickle(C + '/results.pkl'); es = set(zip(ev.s, ev.r)); near = es | {(a, b + 1) for a, b in es} | {(a, b - 1) for a, b in es}
def run(nm, sel, h):
    R = []
    for i in range(130, p.D - 2 - h):
        a = sel(i)
        if not len(a): continue
        x, lk = fwd(p, h, i); m = np.nanmean(np.where(p.liq[:, i], x, np.nan)); y = x[a][~lk[a]] - m; R += [(i, v) for v in y[np.isfinite(y)]]
    d = pd.DataFrame(R, columns=['i', 'g']); d['wk'] = pd.to_datetime(dn[d.i + 1]).to_period('W').astype(str); d['yr'] = [x[:4] for x in dn[d.i]]
    w = d.groupby('wk').g.mean(); c = calibrated_nw(w, max(1, round(h / 5)), reps=2000); print(f"{nm:44s} h={h:2d} n={len(d):5d} wk={len(w)} gross/mkt per week {w.mean():+.2%} t {c['t_nw']:+.2f} p {c['p_cal']:.4f} | per event {d.g.mean():+.2%} median {d.g.median():+.2%} lagged market {(d.g<0).mean():.0%} | by year {dict((y, f'{v:+.1%}') for y, v in d.groupby('yr').g.mean().items())}")
idx = {}
for s, r in es: idx.setdefault(r, []).append(s)
R_ = lambda i: np.array([s for s in idx.get(i, []) if p.liq[s, i]], int)
for h in (1, 3, 5, 10, 20): run('fell 3%+ on results', lambda i: (lambda a: a[ar[a, i] <= -.03] if len(a) else a)(R_(i)), h)
for h in (3, 10): run('fell 3%+ on results, volume 2x', lambda i: (lambda a: a[(ar[a, i] <= -.03) & (p.F['volume_over_20d'][a, i] >= 2)] if len(a) else a)(R_(i)), h)
for h in (3, 10): run('fell 3%+, NO results within a day', lambda i: np.array([s for s in np.where((ar[:, i] <= -.03) & p.liq[:, i])[0] if (s, i) not in near], int), h)
for h in (3, 10): run('rose 3%+ on results', lambda i: (lambda a: a[ar[a, i] >= .03] if len(a) else a)(R_(i)), h)
for h in (3, 10): run('results, any reaction', R_, h)
