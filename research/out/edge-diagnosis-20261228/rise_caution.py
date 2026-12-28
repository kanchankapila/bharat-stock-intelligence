"""The number the Buy caution quotes: up 3 points or more v the average liquid stock, split by results in the last 20 sessions. Same data and window as
news-combinations-20261228 Part E, so a restatement of a passed rule, not a new test. Usage: rise_caution.py <study cache>"""
import sys; sys.path[:0] = ['research/out/news-combinations-20261228', 'src/server']
from panel import *; from stats import *
p = load(sys.argv[1]); dn = np.array(p.days); ar = p.F['ret_1d'] - p.mkt[0][None, :]; raw = np.asarray(p.F['ret_1d']); ds = np.asarray(p.F['days_since_results']); R = []
for i in range(130, p.D - 5):
    x, lk = fwd(p, 3, i); y = x - np.nanmean(np.where(p.liq[:, i], x, np.nan)); k = np.where((ar[:, i] >= .03) & p.liq[:, i] & np.isfinite(y) & ~lk)[0]; R.append(pd.DataFrame({'d': dn[i], 'y': y[k], 'w': x[k] > 0, 'rec': ds[k, i] <= 20, 'raw3': raw[k, i] >= .03}))
R = pd.concat(R)
for nm, m in (('all', R.y == R.y), ('results within 20 sessions', R.rec), ('no results within 20 sessions', ~R.rec), ('no results, and up 3% outright too', ~R.rec & R.raw3)):
    for per, k in (('2021-2023', R.d < '2024'), ('2024 on', R.d >= '2024')):
        z = R[m & k]; g = z.groupby('d').y.mean(); c = calibrated_nw(g, 3, reps=2000); print(f"{nm:38s} {per:9s} mean of days {g.mean():+.2%} t {c['t_nw']:+.2f} p {c['p_cal']:.4f} | per case {z.y.mean():+.2%}, median {z.y.median():+.2%}, lagged {(z.y < 0).mean():.0%}, n {len(z)}, days {len(g)}", {a: f'{b:+.2%}' for a, b in g.groupby(g.index.str[:4]).mean().items()} if per == '2024 on' else '')
