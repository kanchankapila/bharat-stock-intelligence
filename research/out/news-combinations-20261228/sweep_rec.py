"""Part C: every numeric column of every recorded daily stock table since 2026-08. Rows count only if written before 09:15 of the session used. Usage: sweep_rec.py <cache>"""
import sys, os, json, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; p = load(C, feats=False); dn = np.array(p.days); D0 = np.searchsorted(dn, '2026-08-12'); LAST = p.D - 2; OPEN = pd.to_datetime(pd.Series(dn)) + pd.Timedelta(hours=9, minutes=15); OPENv = OPEN.values
FACT = {'stock_delivery_volume', 'stock_delivery_data', 'nse_bulk_block_deals', 'block_deals'}; OUT, UN = [], []; day = {}
for t in range(D0, LAST + 1):
    i = t - 1; r = p.C[:, t] / p.C[:, i] - 1; r = np.where(np.abs(r) > .35, np.nan, r); m = p.liq[:, i]; z = fwd(p, 3, i); day[t] = (m & (r >= .04), m & (r <= -.04), m & np.isfinite(r) & (np.abs(r) < .04), np.where(m, z[0], np.nan) if z is not None else None)
SER = pd.Series(p.SI)
for f in sorted(glob.glob(C + '/rec/*.csv')):
    name = os.path.basename(f)[:-4]
    if os.path.getsize(f) < 2000 or name == 'intraday_recommendations': continue
    d = pd.read_csv(f, low_memory=False); d = d[d.symbol.isin(p.SI)]
    if not len(d): UN.append((name, 'no stock rows')); continue
    w = pd.to_datetime(d.w_.str[:19], errors='coerce').values; dt = pd.to_datetime(d.d_, errors='coerce').values
    tod = pd.Series(w).dt.time.value_counts(normalize=True)
    if len(tod) and tod.iloc[0] > .9 and name not in FACT: w = dt + np.timedelta64(1439, 'm')      # only a date is stored: treat as known after that day
    if name in FACT: w = np.where(True, dt + np.timedelta64(23, 'h'), w)
    t = np.searchsorted(OPENv, w, 'right'); own = np.searchsorted(OPENv, dt + np.timedelta64(20, 'h'), 'right')     # first session opening after the write; first session after the row's own date
    ok = (t <= own + 1) & (t >= D0) & (t <= LAST) & ~np.isnat(w); share = np.mean(ok[(own >= D0) & (own <= LAST)]) if ((own >= D0) & (own <= LAST)).any() else 0
    d = d[ok].assign(t=t[ok], s=d.symbol[ok].map(SER)); d['w'] = w[ok]; nd = d.t.nunique()
    if nd < 25: UN.append((name, f'{share:.0%} of rows written in time, {nd} sessions')); continue
    d = d.sort_values('w').drop_duplicates(['s', 't'], keep='last'); cols = [c for c in d.columns if c not in ('symbol', 'd_', 'w_', 't', 's', 'w') and not any(x in c for x in ('exit', 'pnl', 'outcome', 'resolved'))]; G = {tt: (g.s.values, g[cols].values.astype(float)) for tt, g in d.groupby('t')}
    for j, c in enumerate(cols):
        R = []
        for tt, (s, A) in G.items():
            v = np.full(p.S, np.nan); v[s] = A[:, j]; u, dd, rest, y = day[tt]
            if np.isfinite(v).sum() < 60 or np.nanstd(v) == 0: continue
            R.append((tt, auc(v, u, rest), auc(v, dd, rest), auc(v, u, dd), np.nan if y is None else ic(v, y)))
        if len(R) < 25: continue
        a = np.array(R, float); a = a[a[:, 0].argsort()]; e = a[:, 3] - .5
        if np.isfinite(e).sum() < 25: continue
        h = len(a) // 2; m, tt_ = nw(e, 1); mi, ti = nw(a[:, 4], 3); OUT.append(dict(table=name, input=c, days=int(np.isfinite(e).sum()), riser=np.nanmean(a[:, 1]), faller=np.nanmean(a[:, 2]), direction=.5 + m, t_dir=tt_, h1=np.nanmean(e[:h]), h2=np.nanmean(e[h:]), ic3=mi, t_ic=ti))
D = pd.DataFrame(OUT); bar = norm.isf(.025 / len(D)); D['which_way'] = (D.t_dir.abs() > bar) & (D.h1 * D.h2 > 0); print(len(D), 'inputs from', D.table.nunique(), 'tables; bar |t|', round(bar, 2), '; pass', int(D.which_way.sum()))
print('cannot be checked:', UN); print('\nDIRECTION'); print(D.sort_values('t_dir', key=abs, ascending=False).head(45).round(3).to_string(index=False)); D['size'] = (D.riser + D.faller) / 2; print('\nMOVE COMING (either way)'); print(D.sort_values('size', key=lambda x: (x - .5).abs(), ascending=False).head(25).round(3).to_string(index=False)); D.to_json(C + '/../out_rec.json', orient='records')
