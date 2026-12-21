"""Runs docs/audits/2026-12-21-deep-history-strategies-preregistration.md. Read-only.
Usage: run.py <cache folder>   (reads C:/Users/amitk/nse-bhav-archive and nse_universe_history)"""
import glob, io, os, sys, zipfile, json
import numpy as np, pandas as pd
from scipy import stats
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, 'src/server')
ARCH = 'C:/Users/amitk/nse-bhav-archive'; CACHE = os.path.join(sys.argv[1], 'deep.pkl')


def one(f):
    z = zipfile.ZipFile(f); t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); t.columns = t.columns.str.strip()
    t = t[t.SERIES.str.strip() == 'EQ']
    return pd.DataFrame({'date': os.path.basename(f)[:10], 'symbol': t.SYMBOL.str.strip(), 'pc': t.PREVCLOSE.astype('float32'), 'open': t.OPEN.astype('float32'),
                         'close': t.CLOSE.astype('float32'), 'val': t.TOTTRDVAL.astype('float32')})


def load():
    if os.path.exists(CACHE): return pd.read_pickle(CACHE)
    with ProcessPoolExecutor(4) as ex: parts = list(ex.map(one, sorted(glob.glob(ARCH + '/20[12]*.zip'))[:], chunksize=40))
    a = pd.concat(parts, ignore_index=True); a = a[a.date <= '2020-12-31']
    from db_compat import read_df
    b = read_df("SELECT date::text AS date, symbol, prev_close AS pc, open, close, turnover_lacs*1e5 AS val FROM nse_universe_history "
                "WHERE series='EQ' AND prev_close>0 AND open>0 AND close>0 AND date >= '2021-01-01'")
    b = b.astype({'pc': 'float32', 'open': 'float32', 'close': 'float32', 'val': 'float32'})
    px = pd.concat([a, b], ignore_index=True); px.to_pickle(CACHE); return px


if __name__ == '__main__':
    px = load(); px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0)].drop_duplicates(['date', 'symbol'])
    P = lambda c: px.pivot(index='date', columns='symbol', values=c).astype('float32')
    O, C, PC, V = P('open'), P('close'), P('pc'), P('val'); D = np.array(C.index); n = len(D)
    gap = pd.Series(pd.to_datetime(D)).diff().dt.days
    print('sessions', n, D[0], D[-1], 'names', C.shape[1], 'gaps>5d', [(D[i - 1], D[i]) for i in np.where(gap > 5)[0]][:12])
    R = np.log(C / PC)                                   # chained one-day log return from NSE's own prev_close
    seam = float(((R.abs() > np.log(1.4)) | (R < np.log(0.6))).sum().sum() / R.notna().sum().sum()); print('name-days beyond -40/+40%:', f'{seam:.5f}')
    L = R.fillna(0).cumsum().where(R.notna().cummax())    # log chained index, valid from first appearance, flat through gaps
    L = L.ffill()
    LO = np.log(O / PC) + L.shift(1).fillna(0).where(R.notna() | True)  # adjusted open (log)
    ADT = V.rolling(20, min_periods=15).mean(); hist = R.notna().cumsum()
    EL = (ADT >= 5e7) & (C >= 15) & (hist >= 252) & R.notna()
    mon = pd.Series(D).str[:7].values; reb = [i for i in range(n - 1) if mon[i] != mon[i + 1] and i >= 252]   # last session of each month
    Lv, LOv, Rv, Ov, PCv, Vv, ELv = (x.values for x in (L, LO, R, O, PC, V, EL))

    def exit_log(x):                                    # adjusted open at x, else last close index before x (delisted or suspended names)
        o = LOv[x].copy(); bad = np.isnan(Ov[x]) | np.isnan(o); o[bad] = Lv[x - 1][bad]; return o

    def signals(i):
        s = {}
        s['H1'] = Lv[i - 21] - Lv[i - 252]
        w = Rv[i - 251:i + 1]; mk = np.nanmean(np.where(ELv[i - 251:i + 1], w, np.nan), axis=1)
        ok = ~np.isnan(w) & ~np.isnan(mk)[:, None]; cnt = ok.sum(0)
        wz, mz = np.where(ok, w, 0), np.where(ok, mk[:, None], 0)
        mm, mw = mz.sum(0) / np.maximum(cnt, 1), wz.sum(0) / np.maximum(cnt, 1)
        cov = (np.where(ok, (w - mw) * (mk[:, None] - mm), 0)).sum(0); var = (np.where(ok, (mk[:, None] - mm) ** 2, 0)).sum(0)
        b = cov / np.where(var > 0, var, np.nan); a = mw - b * mm; e = np.where(ok, w - a - b * mk[:, None], np.nan)
        sd = np.nanstd(e, axis=0); s['H2'] = np.where(cnt >= 200, np.nansum(e[:231], axis=0) / sd, np.nan)    # sessions D-251..D-21
        ov = (Ov[i - 62:i + 1] / PCv[i - 62:i + 1] - 1); s['H3'] = np.where(np.isfinite(ov).sum(0) >= 50, np.nanmean(ov, axis=0), np.nan)
        am = np.abs(np.expm1(Rv[i - 62:i + 1])) / Vv[i - 62:i + 1]; am[~np.isfinite(am)] = np.nan
        s['H4'] = np.where(np.isfinite(am).sum(0) >= 50, np.nanmean(am, axis=0), np.nan)
        near = (Lv[i] - np.nanmax(Lv[i - 251:i + 1], axis=0)) >= np.log(.98); el = ELv[i]; br = np.full(len(SEC), np.nan)
        for g in set(SECIDX[el & (SECIDX >= 0)]):
            m_ = el & (SECIDX == g); br[SECIDX == g] = near[m_].mean()
        s['H6'] = br; sh = br.copy(); ok_ = el & np.isfinite(br); perm = rng.permutation(np.where(ok_)[0]); sh[np.where(ok_)[0]] = br[perm]; s['H6s'] = sh
        return s

    from db_compat import read_df
    sec = read_df("SELECT symbol, sector FROM nse_stocks WHERE sector IS NOT NULL").drop_duplicates('symbol').set_index('symbol').sector
    SEC = C.columns.map(sec).values; SECIDX = pd.factorize(SEC)[0]; rows, W = [], {}
    rng = np.random.default_rng(20261221); prev = {k: {} for k in ('H1', 'H2', 'H3', 'H4', 'R1', 'R2', 'R3', 'R4', 'B1', 'B2', 'B3', 'B4')}
    skipped = 0
    for k, i in enumerate(reb[:-1]):
        e, x = i + 1, reb[k + 1] + 1
        el = ELv[i]
        if el.sum() < 100: skipped += 1; continue
        r = np.expm1(exit_log(x) - LOv[e]); r = np.where(el & np.isfinite(r), r, np.nan)
        lo, hi = np.nanpercentile(r, [.5, 99.5]); r = np.clip(r, lo, hi); bench = np.nanmean(r)
        sg = signals(i); rec = {'m': mon[i], 'n': int(np.isfinite(r).sum()), 'bench': bench * 100}
        for h, sig in sg.items():
            v = np.where(np.isfinite(r), sig, np.nan); ok = np.isfinite(v)
            if ok.sum() < 100: continue
            q = max(int(ok.sum() * .2), 20); idx = np.where(ok)[0]; order = idx[np.argsort(v[idx])]
            for tag, sel in (('', order[-q:]), ('_bot', order[:q]), ('_rnd', rng.choice(idx, q, replace=False))):
                wgt = {j: 1 / q for j in sel}
                key = h + tag; pw = prev.setdefault(key, {})
                turn = sum(abs(wgt.get(j, 0) - pw.get(j, 0)) for j in set(wgt) | set(pw)); prev[key] = wgt
                g = float(np.mean(r[sel])) * 100 - bench * 100
                rec[key + '_g'] = g; rec[key + '_t'] = turn
        rows.append(rec)
    M = pd.DataFrame(rows); M['y'] = M.m.str[:4]; print('months', len(M), 'skipped (<100 eligible)', skipped, 'median eligible', int(M.n.median()))
    print('universe by year', M.groupby('y').n.median().astype(int).to_dict())

    def cost(h, c, tag=''): return M[h + tag + '_g'] - c * 100 * M[h + tag + '_t']
    def tt(x, sign=1):
        x = x.dropna(); m = x.mean(); t = m / (x.std() / len(x) ** .5); return m, t, len(x), stats.t.sf(t * sign, len(x) - 1)
    DEV_END = '2018-12'; PRIMARY = {'H1': ('2011-11', '2020-12', '2015-12'), 'H6': ('2021-01', '9999', '2023-12'), 'H2': ('2011-11', '9999', '2018-12'), 'H3': ('2011-11', '9999', '2018-12'), 'H4': ('2011-11', '9999', '2018-12')}
    RATE = {'H6': .0025, 'H1': .0025, 'H2': .0025, 'H3': .0025, 'H4': .005}; res = {}
    for h in ('H1', 'H2', 'H3', 'H4', 'H6'):
        a, b, split = PRIMARY[h]; w = (M.m >= a) & (M.m <= b); net = cost(h, RATE[h])[w]
        m, t, k, p = tt(net); h1, h2 = net[M.m[w] <= split], net[M.m[w] > split]
        yrs = net.groupby(M.y[w]).mean(); gross = M[h + '_g'][w]; ctl = M[('H6s' if h == 'H6' else h + '_rnd') + ('_g' if h == 'H6' else '_g')][w].mean() if h != 'H6' else M['H6s_g'][w].mean()
        res[h] = dict(net=m, t=t, n=k, p=p, half1=h1.mean(), half2=h2.mean(), years_pos=float((yrs > 0).mean()), gross=gross.mean(), ctl=ctl,
                      turnover=float(M[h + '_t'][w].mean()), opp_gross=M[h + '_bot_g'][w].mean(), net15=cost(h, .0015)[w].mean(), net50=cost(h, .005)[w].mean(),
                      sharpe_excess=float(net.mean() / net.std() * 12 ** .5), by_year=yrs.round(2).to_dict())
    # H5 turn of the month: equal-weight basket of names eligible the day before, close to close
    rd = np.expm1(np.where(np.roll(ELv, 1, axis=0), Rv, np.nan)); rd[0] = np.nan; basket = np.nanmean(rd, axis=1) * 100
    lastidx = [i for i in range(n - 1) if mon[i] != mon[i + 1]]; out5 = []
    for k, i in enumerate(lastidx[:-1]):
        if i < 252: continue
        nxt = lastidx[k + 1]; days = [i, i + 1, i + 2, i + 3]
        if i + 3 > nxt: continue
        mth = list(range(i + 1, nxt + 1)); other = [d for d in mth if d not in days]
        tom = sum(basket[d] for d in days); base = np.mean([basket[d] for d in other]); rs = rng.choice(other, 4, replace=False)
        out5.append({'m': mon[i + 4], 'g': tom - 4 * base, 'c': sum(basket[d] for d in rs) - 4 * base})
    T = pd.DataFrame(out5); T['y'] = T.m.str[:4]; w5 = T.m >= '2011-11'; net5 = T.g[w5] - 0.2; m, t, k, p = tt(net5); yrs = net5.groupby(T.y[w5]).mean()
    res['H5'] = dict(net=m, t=t, n=k, p=p, half1=net5[T.m[w5] <= DEV_END].mean(), half2=net5[T.m[w5] > DEV_END].mean(), years_pos=float((yrs > 0).mean()), gross=T.g[w5].mean(),
                     ctl=T.c[w5].mean(), by_year=yrs.round(2).to_dict())
    # Holm over the five one-sided p-values, and the full pass rule
    order = sorted(res, key=lambda h: res[h]['p']); alive = True
    for r_, h in enumerate(order):
        alive = alive and res[h]['p'] <= .05 / (len(res) - r_); res[h]['holm'] = bool(alive)
    for h, d in res.items():
        d['pass'] = bool(d['holm'] and d['net'] > 0 and d['half1'] > 0 and d['half2'] > 0 and d['years_pos'] >= .6 and abs(d['ctl']) <= .15)
    print('voids: seam share', f'{seam:.5f}', '(limit 0.003); months with >=100 eligible', f'{1 - skipped / (len(M) + skipped):.3f}', '(limit 0.90)')
    for h in ('H1', 'H2', 'H3', 'H4', 'H5', 'H6'):
        d = res[h]; print(h, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items() if k != 'by_year'}); print('   by year', d['by_year'])
    sanity = M[M.m >= '2021-01']; print('H1 sanity 2021-2026 net/month', round(cost('H1', .0025)[M.m >= '2021-01'].mean(), 3), 'n', len(sanity))
    json.dump(res, open(os.path.join(sys.argv[1], 'result.json'), 'w'), default=float, indent=1)
