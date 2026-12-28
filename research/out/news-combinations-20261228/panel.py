"""Stock-by-session panel and inputs known at each close. `python panel.py <cache>` builds it; import load() to use it."""
import sys, os, json, numpy as np, pandas as pd, warnings
warnings.filterwarnings('ignore'); sys.path.insert(0, 'src/server')
LIQ = 5e7
def roll(a, n, f='mean', mp=None):
    r = pd.DataFrame(a.T).rolling(n, min_periods=mp or int(n * .75)); return getattr(r, f)().values.T.astype('float32')
def lag(a, n=1):
    o = np.full_like(a, np.nan); o[:, n:] = a[:, :-n]; return o
def place(df, col, SI, DI, shape):
    o = np.full(shape, np.nan, 'float32'); k = df.symbol.isin(SI) & df.date.isin(DI); d = df[k]
    o[d.symbol.map(SI).values, d.date.map(DI).values] = d[col].values; return o
def build(C):
    px = pd.read_csv(C + '/px.csv', dtype={'symbol': 'category', 'date': 'category', **{c: 'float32' for c in ('open', 'high', 'low', 'close', 'volume')}})
    td = pd.read_csv(C + '/today.csv'); td['date'] = '2026-12-28'
    n = px.date.value_counts(); days = sorted(n[n > 600].index.astype(str)); days = [d for d in days if d < '2026-12-28'] + ['2026-12-28']; DI = {d: i for i, d in enumerate(days)}
    px['val'] = px.close * px.volume
    big = px.groupby('symbol', observed=True).val.quantile(.8); syms = sorted(big[big >= 3e7].index.astype(str)); syms = [s for s in syms if 'NIFTY' not in s and not s.endswith('BEES')]
    SI = {s: i for i, s in enumerate(syms)}; sh = (len(syms), len(days)); M = {}
    px['symbol'] = px.symbol.astype(str); px['date'] = px.date.astype(str)
    for k, c in zip('OHLCV', ('open', 'high', 'low', 'close', 'volume')):
        M[k] = place(px, c, SI, DI, sh); t = place(td, c, SI, DI, sh); M[k][:, -1] = t[:, -1]
    del px
    O, H, L, Cl, V = (M[k] for k in 'OHLCV'); bad = ~((O > 0) & (H > 0) & (L > 0)); O[bad] = np.nan; H[bad] = np.nan; L[bad] = np.nan
    P = lag(Cl); r1 = Cl / P - 1
    jump = np.abs(r1) > .35; r1[jump] = np.nan
    M['adt'] = roll(Cl * V, 20, 'median', 15)
    F = {}
    F['ret_1d'] = r1
    for k in (5, 20, 60, 120, 250): x = Cl / lag(Cl, k) - 1; x[np.abs(x) > 5] = np.nan; F[f'ret_{k}d'] = x
    F['mom_12_1'] = lag(Cl, 20) / lag(Cl, 250) - 1
    for k in (20, 250): F[f'dist_high_{k}d'] = Cl / roll(H, k, 'max') - 1; F[f'dist_low_{k}d'] = Cl / roll(L, k, 'min') - 1
    rng = H / L - 1; F['volatility_20d'] = roll(r1, 20, 'std'); F['range_5_over_20'] = roll(rng, 5) / roll(rng, 20); F['range_today_over_20'] = rng / roll(rng, 20)
    F['volume_over_20d'] = V / lag(roll(V, 20)); F['volume_5_over_60'] = roll(V, 5) / roll(V, 60); F['close_in_range'] = (Cl - L) / (H - L)
    F['gap'] = O / P - 1; F['day_move'] = Cl / O - 1; F['max_day_20d'] = roll(r1, 20, 'max'); F['up_days_10'] = roll((r1 > 0).astype('float32'), 10)
    F['log_traded_value'] = np.log(M['adt'])
    u = pd.read_csv(C + '/uni.csv', dtype={'num_trades': 'float32', 'deliv_pct': 'float32', 'turnover_lacs': 'float32'}).drop_duplicates(['symbol', 'date'])
    dl = place(u, 'deliv_pct', SI, DI, sh); tr = place(u, 'num_trades', SI, DI, sh); tv = place(u, 'turnover_lacs', SI, DI, sh); del u
    F['delivery_pct'] = dl; F['delivery_vs_20d'] = dl - lag(roll(dl, 20)); F['delivery_5_vs_60'] = roll(dl, 5) - roll(dl, 60)
    tk = tv / tr; F['ticket_over_20d'] = tk / lag(roll(tk, 20)); F['trades_over_20d'] = tr / lag(roll(tr, 20))
    f = pd.read_csv(C + '/fut.csv'); oi, nr, nx, fv = (place(f, c, SI, DI, sh) for c in ('oi', 'near', 'nxt', 'vol'))
    F['fut_oi_chg_1d'] = oi / lag(oi) - 1; F['fut_oi_chg_5d'] = oi / lag(oi, 5) - 1; F['fut_carry'] = nx / nr - 1; F['fut_volume_over_20d'] = fv / lag(roll(fv, 20))
    x = np.sign(r1) * F['fut_oi_chg_1d']; F['fut_buildup'] = x
    o = pd.read_csv(C + '/opt.csv').drop_duplicates(['symbol', 'date']); g = {c: place(o, c, SI, DI, sh) for c in ('atm_iv', 'straddle_pct', 'skew_95_105', 'pcr_oi', 'pcr_vol')}
    F['opt_iv'] = g['atm_iv']; F['opt_iv_chg_5d'] = g['atm_iv'] - lag(g['atm_iv'], 5); F['opt_iv_over_realised'] = g['atm_iv'] / F['volatility_20d']; F['opt_straddle'] = g['straddle_pct']
    F['opt_skew'] = g['skew_95_105']; F['opt_pcr_oi'] = g['pcr_oi']; F['opt_pcr_oi_chg_5d'] = g['pcr_oi'] - lag(g['pcr_oi'], 5); F['opt_pcr_vol'] = g['pcr_vol']
    dn = np.array(days)
    def buys(df, val, k=20):
        z = np.zeros(sh, 'float32')
        for s, d, v in zip(df.symbol, df.date, val):
            i = np.searchsorted(dn, d)
            if s in SI and i < sh[1] and np.isfinite(v): z[SI[s], i] += v
        return pd.DataFrame(z.T).rolling(k, min_periods=1).sum().values.T.astype('float32')
    i_ = pd.read_csv(C + '/ins.csv', low_memory=False); i_['date'] = (pd.to_datetime(i_.date_iso) + pd.Timedelta(days=7)).dt.strftime('%Y-%m-%d'); ty = i_.typeOfTransaction.astype(str).str.lower()
    sg = np.where(ty.str.contains('market') & ty.str.contains('acqui|buy|purch'), 1, np.where(ty.str.contains('market') & ty.str.contains('disp|sale|sell'), -1, 0)); print('insider kinds', i_.typeOfTransaction.value_counts().head(8).to_dict())
    z = buys(i_, i_.valueInr.astype(float) * sg) / M['adt']; z[z == 0] = np.nan; F['insider_net_buy_20d'] = z
    # results: session whose close first contains the reaction
    rs = pd.read_csv(C + '/res.csv'); t = pd.to_datetime(rs.ts); late = (t.dt.hour * 60 + t.dt.minute) >= 930; print('results after 15:30 IST', round(late.mean(), 3), len(rs))
    dl_ = pd.read_csv(C + '/dal.csv'); pr = dl_.groupby(['symbol', 'statement_type']).size().unstack(fill_value=0); best = pr.idxmax(axis=1); dl_ = dl_[dl_.statement_type == dl_.symbol.map(best)]
    key = {(a, b): (c, d) for a, b, c, d in zip(dl_.symbol, dl_.period_end, dl_.net_income, dl_.revenue)}
    ev = []
    for s, p, ts, lt in zip(rs.symbol, rs.period_end, t, late):
        if s not in SI: continue
        i = np.searchsorted(dn, ts.strftime('%Y-%m-%d')); 
        if i < sh[1] and dn[i] == ts.strftime('%Y-%m-%d') and lt: i += 1
        if i >= sh[1]: continue
        y = f'{int(p[:4]) - 1}{p[4:]}'; a, b = key.get((s, p)), key.get((s, y)); pg = rg = np.nan
        if a and b:
            if b[0] > 0: pg = a[0] / b[0] - 1
            if b[1] > 0: rg = a[1] / b[1] - 1
        ev.append((SI[s], i, p, pg, rg))
    ev = pd.DataFrame(ev, columns=['s', 'r', 'q', 'pg', 'rg']).sort_values('r').drop_duplicates(['s', 'q']); ev.to_pickle(C + '/results.pkl')
    m = np.nanmean(np.where(M['adt'] >= LIQ, r1, np.nan), axis=0); ar = r1 - m; M['mkt'] = np.tile(m, (1, 1)).astype('float32')
    a, b, c = (np.full(sh, np.nan, 'float32') for _ in range(3))
    for s, i, _, pg, rg in ev.itertuples(index=False):
        e = min(i + 60, sh[1]); a[s, i:min(i + 20, sh[1])] = ar[s, i]; b[s, i:e] = np.clip(pg, -3, 3); c[s, i:e] = np.arange(e - i)
    F['results_reaction_20d'] = a; F['results_profit_growth'] = b; F['days_since_results'] = c
    for d, X in (('M', M), ('F', F)):
        os.makedirs(f'{C}/{d}', exist_ok=True)
        for k, v in X.items(): v = v.astype('float32'); v[~np.isfinite(v)] = np.nan; np.save(f'{C}/{d}/{k}.npy', v)
    json.dump(dict(syms=syms, days=days, feats=list(F)), open(C + '/meta.json', 'w')); print(sh, len(F), 'inputs', 'liquid today', int((M['adt'][:, -2] >= LIQ).sum()))
class P: pass
def load(C, feats=True):
    p = P(); m = json.load(open(C + '/meta.json')); p.syms, p.days, p.feats = m['syms'], m['days'], m['feats']; p.SI = {s: i for i, s in enumerate(p.syms)}; p.DI = {d: i for i, d in enumerate(p.days)}
    for k in ('O', 'H', 'L', 'C', 'V', 'adt', 'mkt'): setattr(p, k, np.load(f'{C}/M/{k}.npy'))
    if feats: p.F = {k: np.load(f'{C}/F/{k}.npy', mmap_mode='r') for k in p.feats}
    p.liq = p.adt >= LIQ; p.S, p.D = p.C.shape; return p
def fwd(p, h, i):
    """open of session i+1 to close of session i+h, all stocks; None past the last full session"""
    if i + h > p.D - 2: return None
    x = p.C[:, i + h] / p.O[:, i + 1] - 1; x = np.where(np.abs(x) > .6, np.nan, x); locked = (p.H[:, i + 1] == p.L[:, i + 1]) | ((p.O[:, i + 1] / p.C[:, i] - 1 >= .045) & (p.O[:, i + 1] >= p.H[:, i + 1] * .9999))
    return x, locked
if __name__ == '__main__': build(sys.argv[1])
