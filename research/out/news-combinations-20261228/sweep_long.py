"""Part C: every long-history stock input against the next session's risers and fallers, 2021-2026. Usage: sweep_long.py <cache>"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; p = load(C); dn = np.array(p.days); T = range(130, p.D - 5); nx = lambda i: p.C[:, i + 1] / p.C[:, i] - 1; R = {k: [] for k in p.feats}; cnt = []
for i in T:
    m = p.liq[:, i]; r = nx(i); r = np.where(np.abs(r) > .35, np.nan, r); rel = r; up = m & (rel >= .04); dnn = m & (rel <= -.04); rest = m & np.isfinite(r) & ~up & ~dnn; y = np.where(m, fwd(p, 3, i)[0], np.nan); cnt.append((up.sum(), dnn.sum(), rest.sum()))
    for k in p.feats:
        v = np.asarray(p.F[k][:, i]); R[k].append((auc(v, up, rest), auc(v, dnn, rest), auc(v, up, dnn), ic(v, y)))
c = np.array(cnt); print(f'sessions {len(cnt)}; a day has on average {c[:,0].mean():.0f} risers of 4%+, {c[:,1].mean():.0f} fallers, of {c.sum(1).mean():.0f} liquid stocks'); OUT = []
for k, v in R.items():
    a = np.array(v, float); ok = np.isfinite(a[:, 2]); h = len(a) // 2
    if ok.sum() < 100: a[:, :3] = np.nan
    d = a[:, 2] - .5; m, t = nw(d, 1); hit = np.nanmean(a[:, 3] > 0); mi, ti = nw(a[:, 3], 3); OUT.append(dict(input=k, days=int(ok.sum()), riser=np.nanmean(a[:, 0]), faller=np.nanmean(a[:, 1]), direction=np.nanmean(a[:, 2]), t_dir=t, h1=np.nanmean(d[:h]), h2=np.nanmean(d[h:]), ic3=mi, t_ic=ti, ic_h1=np.nanmean(a[:h, 3]), ic_h2=np.nanmean(a[h:, 3])))
D = pd.DataFrame(OUT); bar = norm.isf(.025 / len(D)); print(f'bar |t| {bar:.2f} for {len(D)} inputs'); D['which_way'] = (D.t_dir.abs() > bar) & (D.h1 * D.h2 > 0); D['ic_real'] = (D.t_ic.abs() > bar) & (D.ic_h1 * D.ic_h2 > 0); D = D.sort_values('t_ic', key=abs, ascending=False); print(D.round(3).to_string(index=False)); D.to_json(C + '/../out_long.json', orient='records')
