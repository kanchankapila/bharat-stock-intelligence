"""Part D of PREREG.md: one model on every long-history stock input. Usage: part_d.py <cache>"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
from sklearn.ensemble import HistGradientBoostingRegressor
C = sys.argv[1]; p = load(C); H = 3; dn = np.array(p.days); END = np.searchsorted(dn, '2026-09-30', 'right')
PRICE = p.feats[:p.feats.index('delivery_pct')]; ALL = p.feats; steps = list(range(255, END - H - 1, H))
Xs, ys, ex, ii, ss, ad, raw, lk = [], [], [], [], [], [], [], []
for i in steps:
    z = fwd(p, H, i); m = np.where(p.liq[:, i] & np.isfinite(z[0]))[0]; f = np.column_stack([np.asarray(p.F[k][m, i]) for k in ALL]); f = pd.DataFrame(f).rank(pct=True).values.astype('float32')
    r = z[0][m]; Xs.append(f); raw.append(r); ex.append(r - r.mean()); ys.append(rankdata(r) / len(r) - .5); ii.append(np.full(len(m), i)); ss.append(m); ad.append(p.adt[m, i]); lk.append(z[1][m])
X, y, ex, ii, ss, ad, raw, lk = np.vstack(Xs), *map(np.concatenate, (ys, ex, ii, ss, ad, raw, lk)); yr = np.array([dn[i][:4] for i in ii]); print('rows', X.shape, 'windows', len(steps))
OUT = {}; pred = {}
for arm, cols in (('price only', PRICE), ('everything', ALL)):
    c = [ALL.index(k) for k in cols]; q = np.full(len(y), np.nan)
    for Y in ('2023', '2024', '2025', '2026'):
        first = np.searchsorted(dn, Y + '-01-01'); tr = ii + H + 5 < first; te = yr == Y
        q[te] = HistGradientBoostingRegressor(max_iter=200, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400, l2_regularization=10, random_state=0).fit(X[tr][:, c], y[tr]).predict(X[te][:, c])
    pred[arm] = q
def book(q, n=20):
    R = []
    for i in steps:
        k = np.where((ii == i) & np.isfinite(q) & ~lk)[0]
        if len(k) < 100: continue
        t = k[np.argsort(-q[k])[:n]]; c_ = cost(ad[t]); R.append((i, ex[t].mean(), (ex[t] - c_).mean(), (raw[t] - c_).mean(), (raw[t] - c_ > 0).mean(), (raw[k] - .0035 > 0).mean(), ic(q[k], raw[k])))
    return pd.DataFrame(R, columns='i gross net abs success base ic'.split())
from scipy.stats import t as T_
def show(nm, b):
    o = {}; t = b.net.mean() / b.net.std() * np.sqrt(len(b)); o = dict(windows=len(b), ic=b.ic.mean(), t_ic=b.ic.mean() / b.ic.std() * np.sqrt(len(b)), gross=b.gross.mean(), t_gross=b.gross.mean() / b.gross.std() * np.sqrt(len(b)), net=b.net.mean(), t=t, p=2 * T_.sf(abs(t), len(b) - 1), abs=b['abs'].mean(), success=b.success.mean(), base=b.base.mean())
    print(f"{nm:14s} windows {o['windows']} IC {o['ic']:+.3f} (t {o['t_ic']:.1f}) gross {o['gross']:+.2%} (t {o['t_gross']:+.2f}) net {o['net']:+.2%} (t {o['t']:+.2f}, p {o['p']:.3f}) | own return after costs {o['abs']:+.2%} success {o['success']:.1%} against {o['base']:.1%} for all"); return o
bk = {a: book(q) for a, q in pred.items()}
for a, b in bk.items():
    OUT[a] = show(a, b); print('    by year net', {Y: f"{g.net.mean():+.2%}" for Y, g in b.groupby([dn[i][:4] for i in b.i])})
OUT['random'] = show('random', book(np.where(np.isfinite(pred['everything']), np.random.default_rng(0).random(len(y)), np.nan)))
g = bk['everything'].gross.values - bk['price only'].gross.values; t = g.mean() / g.std(ddof=1) * np.sqrt(len(g)); OUT['adds'] = dict(diff=g.mean(), t=t, p=2 * T_.sf(abs(t), len(g) - 1)); print(f"everything minus price only: {g.mean():+.3%} per window, t {t:+.2f}")
json.dump(OUT, open(C + '/../out_d.json', 'w'), indent=1, default=float)
