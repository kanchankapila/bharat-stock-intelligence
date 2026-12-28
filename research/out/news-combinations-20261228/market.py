"""Part C: index and sector level. Usage: market.py <cache>"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; r = pd.read_csv; OUT = {}
px = r(C + '/px.csv', usecols=['symbol', 'date', 'open', 'close']); n = px[px.symbol == 'NIFTY50'].drop_duplicates('date').set_index('date').sort_index(); n = n[n.index < '2026-12-28']; del px
T = n.index; o, c = n.open, n.close; same = (o == c.shift()).mean(); print('NIFTY sessions', len(n), 'open equals previous close on', f'{same:.0%}')
Y = pd.DataFrame({'gap': o / c.shift() - 1, 'open to close': c / o - 1, 'next 5 sessions': c.shift(-4) / o - 1}, index=T)
def known(s):
    """last value dated strictly before the session"""
    s = s.dropna().sort_index()
    if not len(s): return pd.Series(np.nan, T)
    i = np.searchsorted(s.index.values, T.values, 'left') - 1; return pd.Series(np.where(i >= 0, s.values[np.maximum(i, 0)], np.nan), T)
m = r(C + '/mac.csv').pivot_table(index='date', columns='symbol', values='close'); X = {}
for k, nm in (('SP500', 'US S&P 500'), ('CRUDE', 'crude oil'), ('DXY', 'dollar index'), ('GOLD', 'gold')):
    s = m[k].dropna(); X[nm + ' 1d'] = known(s.pct_change()); X[nm + ' 5d'] = known(s.pct_change(5))
s = m['US10Y'].dropna(); X['US 10y yield change 1d'] = known(s.diff()); X['US 10y yield change 5d'] = known(s.diff(5))
v = m['INDIAVIX'].dropna(); X['India VIX level vs 1 year'] = known(v.rolling(250, min_periods=120).rank(pct=True)); X['India VIX change 1d'] = known(v.pct_change()); X['India VIX change 5d'] = known(v.pct_change(5))
for k in (1, 5, 20, 60, 120): X[f'NIFTY own return {k}d'] = known(c.pct_change(k))
b = m['NSEBANK'].dropna(); X['Bank Nifty minus NIFTY 5d'] = known(b.pct_change(5) - m['NIFTY50'].dropna().pct_change(5))
f = r(C + '/flow.csv').set_index('date').sort_index()
for k, nm in (('fii_net', 'FII cash buying'), ('dii_net', 'DII cash buying'), ('mf_equity', 'mutual-fund buying')):
    q = f[k].dropna(); q = q[q.index >= '2021-01-01']; z = q.rolling(60, min_periods=30).std(); X[nm + ' 1d'] = known(q / z); X[nm + ' 5d'] = known(q.rolling(5).sum() / z)
a = r(C + '/part.csv'); a = a[a.kind == 'oi']
for w in ('FII', 'CLIENT', 'PRO', 'DII'):
    g = a[a.client_type == w].drop_duplicates('trade_date').set_index('trade_date').sort_index(); ls = g.fut_idx_long / (g.fut_idx_long + g.fut_idx_short); X[f'{w} index-futures long share'] = known(ls); X[f'{w} index-futures long share change 5d'] = known(ls.diff(5))
    pc = (g.opt_idx_put_short + g.opt_idx_call_long - g.opt_idx_call_short - g.opt_idx_put_long) / (g.opt_idx_put_short + g.opt_idx_call_long + g.opt_idx_call_short + g.opt_idx_put_long); X[f'{w} index-options lean'] = known(pc)
d = r(C + '/brd.csv').set_index('date').sort_index()
for k in d: X['breadth ' + k] = known(d[k]); X['breadth ' + k + ' change 5d'] = known(d[k].diff(5))
val = r(C + '/val.csv'); nm50 = [x for x in val.index_name.unique() if ''.join(ch for ch in x.upper() if ch.isalnum()) in ('NIFTY50', 'NIFTY')]; g = val[val.index_name.isin(nm50)].drop_duplicates('date').set_index('date').sort_index()
for k in ('pe', 'pb', 'div_yield') if len(g) else (): X['NIFTY ' + k + ' vs 3 years'] = known(g[k].rolling(750, min_periods=250).rank(pct=True))
wd = pd.to_datetime(pd.Series(T)); X['Monday'] = pd.Series((wd.dt.dayofweek == 0).values.astype(float), T); X['expiry-week Thursday'] = pd.Series((wd.dt.dayofweek == 3).values.astype(float), T)
ym = wd.dt.to_period('M'); rk = pd.Series(range(len(T))).groupby(ym.values).rank().values; rl = pd.Series(range(len(T))).groupby(ym.values).rank(ascending=False).values; X['turn of month (last 1, first 3)'] = pd.Series(((rk <= 3) | (rl <= 1)).astype(float), T)
R = []
for k, x in X.items():
    for y in Y:
        z = pd.DataFrame({'x': x, 'y': Y[y]}).dropna(); 
        if len(z) < 250 or z.x.std() == 0: continue
        h = 5 if y.startswith('next') else 1; u = (z.x.rank() / len(z) - .5) * np.sqrt(12); e = u * (z.y - z.y.mean()); mu, t = nw(e.values, h); q = len(z) // 2
        s = np.sign(z.x - z.x.expanding(120).median().shift()); sg = np.sign(np.corrcoef(u[:q], z.y[:q])[0, 1]); te = z.iloc[q:]; call = s.iloc[q:] * sg; hit = (call * te.y > 0)[call != 0].mean()
        R.append(dict(input=k, outcome=y, days=len(z), corr=z.x.corr(z.y, method='spearman'), t=t, h1=z.x[:q].corr(z.y[:q], method='spearman'), h2=z.x[q:].corr(z.y[q:], method='spearman'), hit2=hit, up2=(te.y > 0).mean()))
D = pd.DataFrame(R); bar = norm.isf(.025 / len(D)); D['real'] = (D.t.abs() > bar) & (D.h1 * D.h2 > 0); print(f'INDEX LEVEL: {len(X)} inputs x 3 outcomes, bar |t| {bar:.2f}. hit2 = direction called right in the second half with the sign learned in the first; up2 = share of up days')
for y in Y: print('\n--', y); print(D[D.outcome == y].sort_values('t', key=abs, ascending=False).drop(columns='outcome').head(9).round(3).to_string(index=False))
D.to_json(C + '/../out_index.json', orient='records')
# sectors
I = r(C + '/idx.csv').pivot_table(index='date', columns='name', values='price').sort_index(); SEC = ['NIFTYAUTO', 'NIFTYPSUBANK', 'NIFTYPHARMA', 'NIFTYMEDIA', 'BANKNIFTY', 'NIFTYIT', 'NIFTYINFRAST', 'NIFTYFMCG', 'NIFTYFINANCE', 'NIFTYENERGY', 'NIFTYMETAL', 'NIFTYREALTY', 'NIFTYCONSUMP', 'NIFTYCDTY', 'POWER', 'OILGAS', 'BSE CG', 'BSE CD', 'TELCOM', 'BSE HC']
Z = I[SEC]; Z = Z[Z.notna().sum(axis=1) >= 15]; ret = Z.pct_change(); ret = ret.where(ret.abs() < .25); nf = I['NIFTY'].reindex(Z.index).pct_change(); G = {}
for k in (1, 5, 20, 60, 120, 250): G[f'return {k}d'] = Z.pct_change(k)
G['momentum 12-1'] = Z.shift(20) / Z.shift(250) - 1; G['volatility 60d'] = ret.rolling(60).std(); G['distance from 250d high'] = Z / Z.rolling(250).max() - 1
bt = ret.rolling(120).cov(nf).div(nf.rolling(120).var(), axis=0); G['beta to NIFTY'] = bt; G['same month last years'] = None
mo = pd.Series([x[5:7] for x in Z.index], Z.index); mr = Z.groupby([x[:7] for x in Z.index]).last().pct_change(); sm = {}
G.pop('same month last years'); print('\nSECTOR LEVEL', Z.shape, Z.index[0], Z.index[-1]); RR = []
for k, x in G.items():
    for h in (5, 20):
        fw_ = Z.shift(-1 - h) / Z.shift(-1) - 1; q = pd.Series([ic_(a_, b_) for a_, b_ in zip(x.values, fw_.values)] if False else [np.nan] * len(Z), Z.index)
        for j in range(0, len(Z), 1 if h == 5 else 2):
            a_, b_ = x.values[j], fw_.values[j]; w = np.isfinite(a_) & np.isfinite(b_)
            if w.sum() >= 12: q.iloc[j] = np.corrcoef(rankdata(a_[w]), rankdata(b_[w]))[0, 1]
        q = q.dropna(); mu, t = nw(q.values, h if h == 5 else 10); hh = len(q) // 2; rkx = x.rank(axis=1, ascending=False); top = (fw_.where(rkx <= 3).mean(axis=1) - fw_.mean(axis=1)).dropna()
        RR.append(dict(input=k, horizon=h, days=len(q), ic=mu, t=t, h1=q[:hh].mean(), h2=q[hh:].mean(), top3_excess=top.mean(), top3_beat=(top > 0).mean()))
SD = pd.DataFrame(RR); bar = norm.isf(.025 / len(SD)); SD['real'] = (SD.t.abs() > bar) & (SD.h1 * SD.h2 > 0); print(f'bar |t| {bar:.2f}'); print(SD.sort_values('t', key=abs, ascending=False).round(4).to_string(index=False)); SD.to_json(C + '/../out_sector.json', orient='records')
# sector news: peers' results reactions, breadth, delivery -> the sector's next 5 sessions
p = load(C); sc = r(C + '/sec.csv').drop_duplicates('symbol').set_index('symbol').sector.reindex(p.syms); gs = [s for s, k in sc.value_counts().items() if k >= 15]; print('\nstock groups by sector', len(gs)); RR = []
ar = p.F['ret_1d'] - p.mkt[0][None, :]; ev = pd.read_pickle(C + '/results.pkl'); RX = np.full((p.S, p.D), np.nan, 'float32'); RX[ev.s, ev.r] = ar[ev.s, ev.r]
IN = {'results reactions of peers, 10d': None, 'breadth: share above 20d-ago price': (np.asarray(p.F['ret_20d']) > 0).astype('float32'), 'delivery change': np.asarray(p.F['delivery_vs_20d']), 'volume change': np.asarray(p.F['volume_over_20d']), 'average return 5d': np.asarray(p.F['ret_5d']), 'average return 60d': np.asarray(p.F['ret_60d']), 'futures OI change 5d': np.asarray(p.F['fut_oi_chg_5d'])}
MK = [sc.values == s for s in gs]; res = {k: [] for k in IN}
for i in range(130, p.D - 8):
    f5 = fwd(p, 5, i)[0]; f5 = np.where(p.liq[:, i], f5, np.nan); y = np.array([np.nanmean(f5[k]) for k in MK])
    for k, A in IN.items(): x = np.array([np.nanmean(RX[q][:, i - 9:i + 1]) if A is None else np.nanmean(np.where(p.liq[q, i], A[q, i], np.nan)) for q in MK]); w = np.isfinite(x) & np.isfinite(y); res[k].append(np.corrcoef(rankdata(x[w]), rankdata(y[w]))[0, 1] if w.sum() >= 8 else np.nan)
for k, q in res.items(): q = np.array(q); mu, t = nw(q, 5); h = len(q) // 2; RR.append(dict(input=k, days=int(np.isfinite(q).sum()), ic=mu, t=t, h1=np.nanmean(q[:h]), h2=np.nanmean(q[h:])))
print(pd.DataFrame(RR).round(3).to_string(index=False)); json.dump(RR, open(C + '/../out_secnews.json', 'w'), default=float)
