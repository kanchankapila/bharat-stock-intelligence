"""Runs docs/audits/2026-12-25-unread-tables-preregistration.md on CSV copies of the live tables.
Usage: run.py <folder with prices.csv.gz, pit.csv.gz, shareholding.csv.gz, cashflow.csv.gz, quarters.csv.gz, sectors.csv.gz>"""
import json, os, sys
import numpy as np, pandas as pd
from scipy import stats
SRC = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); CR = 1e7
read = lambda n, **k: pd.read_csv(os.path.join(SRC, n + '.csv.gz'), **k)

px = read('prices', dtype={'prev_close': 'float32', 'open': 'float32', 'close': 'float32', 'turnover_lacs': 'float32'})
px['date'] = px.date.str[:10]; px = px[(px.open > 0) & (px.close > 0) & (px.prev_close > 0)].drop_duplicates(['date', 'symbol'])
P = lambda c: px.pivot(index='date', columns='symbol', values=c).astype('float32')
O, C, PC, V = P('open'), P('close'), P('prev_close'), P('turnover_lacs') * 1e5
D = np.array(C.index); N = len(D); SYM = C.columns; COL = {s: j for j, s in enumerate(SYM)}
R = np.log(C / PC); L = R.fillna(0).cumsum(); LO = (np.log(O / PC) + L.shift(1).fillna(0)).values
EL = ((V.rolling(20, min_periods=15).mean() >= 5e7) & (C >= 15) & (R.notna().cumsum() >= 60) & R.notna()).values
ADT = V.rolling(20, min_periods=15).mean().values; Lv = L.values; Cf = C.ffill().values
print('sessions', N, D[0], D[-1], 'names', len(SYM), 'moves beyond -40/+40%', round(float(((R > np.log(1.4)) | (R < np.log(.6))).sum().sum() / R.notna().sum().sum()), 5))
mon = np.array([d[:7] for d in D]); reb = [i for i in range(N - 1) if mon[i] != mon[i + 1] and i >= 63]

def sess(dates):                          # index of the first session whose end is on or after the publication date
    return np.searchsorted(D, dates.astype(str).values, side='left')

# T1-T3: promoter disclosures
pit = read('pit', low_memory=False); n0 = len(pit)
low = lambda c: pit[c].fillna('').str.lower().str.strip()
cat, mode, typ, sec = low('person_category'), low('acq_mode'), low('transaction_type'), low('sec_type')
print('modes', mode.value_counts().head(14).to_dict()); print('types', typ.value_counts().head(8).to_dict()); print('securities', sec.value_counts().head(5).to_dict())
pit['j'] = pit.symbol.map(COL); pit['day'] = pit.diss_ist.str[:10]; pit['i'] = sess(pit.day)
base = cat.str.contains('promoter') & sec.str.contains('equity') & pit.j.notna() & (pit.i < N)
pit['j'] = pit.j.fillna(0).astype(int); ii = pit.i.clip(upper=N - 1)
pit['val'] = pit.sec_acq * Cf[ii, pit.j]
buy = base & mode.str.contains('market purchase') & ~mode.str.contains('off') & ~typ.str.contains('sell|pledge')
sell = base & (mode.str.contains('market sale')) & ~mode.str.contains('off') & ~typ.str.contains('buy|pledge')
pled_new = base & mode.str.contains('pledge') & (mode.str.contains('creat') | (typ == 'pledge')) & ~mode.str.contains('revo|invoc|release') & ~typ.str.contains('revo|invoc|release')
pled_off = base & (mode.str.contains('pledge') | typ.str.contains('pledge')) & (mode.str.contains('revo|release') | typ.str.contains('revo|release'))
mk = (buy | sell) & (pit.sec_val > 0) & (pit.val > 0); q = pit.sec_val[mk] / pit.val[mk]
print('stated value within 2x of quantity x close:', round(float(q.between(.5, 2).mean()), 3), 'of', int(mk.sum()))
use_stated = bool(q.between(.5, 2).mean() >= .9); money = pit.sec_val.where(use_stated & (pit.sec_val > 0), pit.val)
big = pit.val > 5000 * CR; print('dropped as typing errors', int(((buy | sell | pled_new | pled_off) & big).sum()), 'value basis', 'stated' if use_stated else 'quantity x close')

def daily(mask_plus, mask_minus, value):
    a = np.zeros((N, len(SYM)))
    for m, s in ((mask_plus, 1), (mask_minus, -1)):
        k = m & ~big & (value > 0); np.add.at(a, (pit.i[k].values, pit.j[k].values), s * value[k].values)
    return pd.DataFrame(a).rolling(63, min_periods=1).sum().values
net_mkt, net_pl = daily(buy, sell, money), daily(pled_new, pled_off, pit.val)
last_pit = int(np.searchsorted(D, pit.day.max(), side='right')) - 1
print('rows', n0, 'buys', int(buy.sum()), 'sells', int(sell.sum()), 'pledged', int(pled_new.sum()), 'released', int(pled_off.sum()), 'last disclosure', pit.day.max())

# T4: change in promoter holding, as known at D
sh = read('shareholding'); sh['bc'] = sh.bc_ist.str[:10]; sh = sh.dropna(subset=['bc', 'promoter_pct', 'quarter_end']); sh = sh[sh.symbol.isin(COL)].sort_values('bc_ist')
def t4(i):
    k = sh[sh.bc <= D[i]].drop_duplicates(['symbol', 'quarter_end'], keep='last').sort_values(['symbol', 'quarter_end'])
    g = k.groupby('symbol'); prev, pq = g.promoter_pct.shift(1), pd.to_datetime(g.quarter_end.shift(1)); lastq = ~k.duplicated('symbol', keep='last')
    gap = (pd.to_datetime(k.quarter_end) - pq).dt.days; age = (pd.Timestamp(D[i]) - pd.to_datetime(k.bc)).dt.days
    k = k.assign(ch=k.promoter_pct - prev)[lastq & gap.between(80, 100) & (age <= 100)]
    out = np.full(len(SYM), np.nan); out[k.symbol.map(COL).values] = k.ch.values; return out

# T5: (operating cash flow - profit) / revenue for the last March year
cf = read('cashflow'); cf['fy'] = pd.to_datetime(cf.year_ending, errors='coerce'); cf = cf[cf.fy.dt.month == 3].assign(fy=lambda x: x.fy.dt.year)
qt = read('quarters'); qt['pe'] = pd.to_datetime(qt.period_end); qt['fy'] = qt.pe.dt.year + (qt.pe.dt.month > 3); qt['cons'] = qt.statement_type.str.lower().str.startswith('consol')
yr = qt.dropna(subset=['net_income', 'revenue']).drop_duplicates(['symbol', 'pe', 'cons']).groupby(['symbol', 'fy', 'cons']).agg(n=('pe', 'nunique'), rev=('revenue', 'sum'), pat=('net_income', 'sum')).reset_index()
yr = yr[(yr.n == 4) & (yr.rev > 0)].sort_values('cons').drop_duplicates(['symbol', 'fy'], keep='last')
sector = read('sectors').drop_duplicates('symbol').set_index('symbol').sector.fillna('')
q5 = cf.merge(yr, on=['symbol', 'fy']); q5 = q5[~q5.symbol.map(sector).fillna('').str.contains('financ|bank|insur', case=False) & q5.symbol.isin(COL)].dropna(subset=['cfo'])
print('revenue, median rupees', q5.rev.median(), 'CFO median crore', q5.cfo.median(), 'rows by year', q5.fy.value_counts().sort_index().to_dict())
q5['v'] = (q5.cfo * CR - q5.pat) / q5.rev
def t5(i):
    y, m = int(D[i][:4]), int(D[i][5:7]); fy = y if m >= 7 else y - 1; k = q5[q5.fy == fy]
    out = np.full(len(SYM), np.nan); out[k.symbol.map(COL).values] = k.v.values; return out

def exit_log(x):
    o = LO[x].copy(); bad = np.isnan(o); o[bad] = Lv[x - 1][bad]; return o
rng = np.random.default_rng(20261225); rows = {}; prev = {}; skipped = {}
def add(t, i, sel, pool, r, qnt):
    sel, pool = np.where(sel & np.isfinite(r))[0], np.where(pool & np.isfinite(r))[0]
    if len(sel) < 10: skipped[t] = skipped.get(t, 0) + 1; return
    w = {j: 1 / len(sel) for j in sel}; pw = prev.get(t, {}); turn = sum(abs(w.get(j, 0) - pw.get(j, 0)) for j in set(w) | set(pw)); prev[t] = w
    qm = {k: r[pool][qnt[pool] == k].mean() for k in np.unique(qnt[pool])}
    rows.setdefault(t, []).append(dict(m=D[i][:7], n=len(sel), g=(r[sel].mean() - r[pool].mean()) * 100, matched=(r[sel].mean() - np.mean([qm[k] for k in qnt[sel]])) * 100,
        turn=turn, adt=np.median(ADT[i][sel]) / CR, rnd=np.mean([r[rng.choice(pool, len(sel), replace=False)].mean() for _ in range(200)]) * 100 - r[pool].mean() * 100))
for k, i in enumerate(reb[:-1]):
    e, x = i + 1, reb[k + 1] + 1
    if x >= N: break
    el = EL[i]; r = np.expm1(exit_log(x) - LO[e]); r = np.where(el, r, np.nan); r = np.clip(r, *np.nanpercentile(r, [.5, 99.5]))
    qnt = np.full(len(SYM), -1); qnt[el] = pd.qcut(ADT[i][el], 5, labels=False)
    if i <= last_pit:
        add('T1', i, net_mkt[i] >= CR, el, r, qnt); add('T2', i, net_mkt[i] <= -CR, el, r, qnt); add('T3', i, net_pl[i] >= CR, el, r, qnt)
    ch = t4(i); have = np.isfinite(ch) & el
    if have.sum() >= 100: add('T4', i, ch >= .5, el, r, qnt); add('T4 fall (descriptive)', i, ch <= -.5, el, r, qnt)
    v = t5(i); pool = np.isfinite(v) & el
    if pool.sum() >= 100:
        lo, hi = np.nanquantile(v[pool], [.2, .8]); add('T5', i, pool & (v >= hi), pool, r, qnt); add('T5 bottom (descriptive)', i, pool & (v <= lo), pool, r, qnt)

SIGN = {'T1': 1, 'T2': -1, 'T3': -1, 'T4': 1, 'T5': 1}; COST = {'T1': .25, 'T4': .25, 'T5': .25}; res = {}
for t, rr in rows.items():
    d = pd.DataFrame(rr); s = SIGN.get(t[:2]) if len(t) == 2 else 1; c = COST.get(t, 0); y = d.g - c * d.turn; h = len(d) // 2; yr_ = (y * s).groupby(d.m.str[:4]).mean()
    tv = y.mean() / (y.std(ddof=1) / len(y) ** .5)
    res[t] = dict(months=len(d), skipped=skipped.get(t, 0), first=d.m.iloc[0], last=d.m.iloc[-1], book=float(d.n.median()), adt_cr=float(d.adt.median()), gross=d.g.mean(), net=y.mean(), t=tv, p=stats.t.sf(tv * s, len(y) - 1),
        half1=y[:h].mean(), half2=y[h:].mean(), years_right=float((yr_ > 0).mean()), matched=(d.matched - c * d.turn).mean(), matched_t=float((d.matched - c * d.turn).mean() / ((d.matched - c * d.turn).std() / len(d) ** .5)), turnover=d.turn.mean(), net15=(d.g - .15 * d.turn).mean() if c else None,
        control=d.rnd.mean(), by_year=y.groupby(d.m.str[:4]).mean().round(2).to_dict())
prim = [t for t in SIGN if t in res]; alive = True
for k, t in enumerate(sorted(prim, key=lambda t: res[t]['p'])):
    alive = alive and res[t]['p'] <= .05 / (5 - k); z = res[t]; s = SIGN[t]
    z['holm'] = bool(alive); ok = alive and z['half1'] * s > 0 and z['half2'] * s > 0 and z['years_right'] >= .6 and z['matched'] * s > 0 and abs(z['control']) <= .15
    z['verdict'] = 'LOW-DATA' if z['months'] < 36 else 'PASS' if ok else 'FAIL'
for t in sorted(res): print(t, {k: round(v, 4) if isinstance(v, float) else v for k, v in res[t].items()})
json.dump(res, open(os.path.join(HERE, 'result.json'), 'w'), indent=1, default=float)
