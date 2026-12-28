"""Pre-open auction (saved about 09:10 IST) against the same session. Usage: preopen.py <cache>. Part C input, read late because its local save time was first taken for UTC."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, 'src/server')
from panel import *; from stats import *; from db_compat import connect
C = sys.argv[1]; p = load(C); d = pd.DataFrame([tuple(r) for r in connect().execute("select symbol,snapshot_date::text,iep,prev_close,total_buy_qty,total_sell_qty,total_traded_volume,fetched_at from preopen_stock_snapshot").fetchall()], columns=['symbol', 'date', 'iep', 'pc', 'buy', 'sell', 'vol', 'at'])
d['date'] = d.date.str[:10]; d['hm'] = d['at'].astype(str).str[11:16]; ok = (d['at'].astype(str).str[:10] == d.date) & (d.hm < '09:15'); print('rows', len(d), 'saved before 09:15 that day', f'{ok.mean():.0%}', 'days', d[ok].date.nunique(), d[ok].date.min(), d[ok].date.max()); d = d[ok]
for c in ('iep', 'pc', 'buy', 'sell', 'vol'): d[c] = pd.to_numeric(d[c], errors='coerce')
SI = {s: i for i, s in enumerate(p.syms)}; DI = {x: i for i, x in enumerate(p.days)}; sh = (p.S, p.D); g = {c: place(d, c, SI, DI, sh) for c in ('iep', 'pc', 'buy', 'sell', 'vol')}; pl = lag(p.adt); lq = lag(p.liq.astype('float32')) > 0
X = {'pre-open gap': g['iep'] / g['pc'] - 1, 'size of gap either way': np.abs(g['iep'] / g['pc'] - 1), 'buy orders over sell orders': (g['buy'] - g['sell']) / (g['buy'] + g['sell']), 'pre-open value against normal day': g['vol'] * g['iep'] / pl}
X['gap up on heavy pre-open value'] = np.where(X['pre-open gap'] > .005, X['pre-open value against normal day'], np.nan)
days = [i for i in range(300, p.D - 1) if np.isfinite(g['iep'][:, i]).sum() > 300]; r1 = p.C / lag(p.C) - 1; oc = p.C / p.O - 1; print('sessions', len(days)); bar = norm.isf(.025 / (len(X) * 4))
print(f'bar |t| {bar:.2f}'); print(f"{'input':36s} {'risers':>7s} {'fallers':>8s} {'open-close IC':>14s} {'t':>6s} {'first half':>10s} {'second':>7s} {'3-session IC':>12s} {'t':>6s}")
for k, x in X.items():
    R = []
    for i in days:
        w = lq[:, i] & np.isfinite(x[:, i]) & np.isfinite(r1[:, i]) & (np.abs(r1[:, i]) < .35); v = x[w, i]; y = r1[w, i]; f = fwd(p, 3, i - 1); R.append((auc(v, y >= .04, np.abs(y) < .04), auc(v, y <= -.04, np.abs(y) < .04), ic(v, oc[w, i]), ic(v, f[0][w]) if f else np.nan))
    R = np.array(R, float); a, b = nw(R[:, 2], 1), nw(R[:, 3], 3); h = len(R) // 2; print(f'{k:36s} {np.nanmean(R[:,0]):7.3f} {np.nanmean(R[:,1]):8.3f} {a[0]:+14.3f} {a[1]:+6.2f} {np.nanmean(R[:h,2]):+10.3f} {np.nanmean(R[h:,2]):+7.3f} {b[0]:+12.3f} {b[1]:+6.2f}')
ex = lambda i: oc[:, i] - np.nanmean(np.where(lq[:, i], oc[:, i], np.nan))
for nm, sel in (('gap up 2%+', lambda i: X['pre-open gap'][:, i] >= .02), ('gap up 2%+, value 5%+ of a normal day', lambda i: (X['pre-open gap'][:, i] >= .02) & (X['pre-open value against normal day'][:, i] >= .05)), ('gap down 2%+', lambda i: X['pre-open gap'][:, i] <= -.02), ('buy orders 2x sell orders', lambda i: g['buy'][:, i] >= 2 * g['sell'][:, i])):
    q = []; e = []
    for i in days:
        w = lq[:, i] & sel(i) & np.isfinite(oc[:, i]); 
        if w.sum(): q.append(ex(i)[w].mean()); e += list(oc[w, i])
    a = nw(np.array(q), 1); print(f'{nm:40s} n {len(e):5d} days {len(q):3d} open to close v market {a[0]:+.2%} t {a[1]:+.2f} | rose after the open {np.mean(np.array(e) > 0):.0%}')
