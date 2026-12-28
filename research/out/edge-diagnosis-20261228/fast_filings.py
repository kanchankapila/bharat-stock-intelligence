"""Runs docs/audits/2026-12-28-fast-filings-preregistration.md. Read-only. Usage: fast_filings.py <study cache> <bar cache folder>"""
import sys, os, re, json, glob, gzip, time; sys.path[:0] = ['research/out/news-combinations-20261228', 'src/server']
import numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
from signal_eval import calibrated_nw
from indian_market_costs import round_trip_cost_bps
from db_compat import read_df
C, B = sys.argv[1:3]; os.makedirs(B, exist_ok=True)
m = json.load(open(C + '/meta.json')); days = np.array(m['days']); SI = {s: i for i, s in enumerate(m['syms'])}; adt = np.load(C + '/M/adt.npy', mmap_mode='r')
L = []
for f in sorted(glob.glob(C + '/filings/*.gz')):
    if os.path.basename(f)[:7] >= '2025-06': L += json.load(gzip.open(f, 'rt', encoding='utf8'))
d = pd.DataFrame(L).drop_duplicates('seq_id'); d['ts'] = pd.to_datetime(d.exchdisstime.where(d.exchdisstime.str.len() > 5, d.an_dt), format='%d-%b-%Y %H:%M:%S', errors='coerce'); d = d.dropna(subset=['ts'])
ds, tx = d.desc.fillna('').str.lower().str.strip(), d.attchmntText.fillna('').str.lower()
VAGUE = r'^(general updates?|updates?|press release|media release|disclosure of material|credit rating)'   # both patterns copied from filings.py
won = ds.str.contains(r'bagging|awarding of order') | (ds.str.contains(VAGUE) & tx.str.contains(r'\b(?:bagged|received|secured|awarded|won)\b.{0,80}\b(?:order|contract|letter of award|loa)\b'))
d['day'] = d.ts.dt.strftime('%Y-%m-%d'); hm = d.ts.dt.hour * 60 + d.ts.dt.minute + d.ts.dt.second / 60
e = d[won & d.symbol.isin(SI) & d.day.isin(days) & d.day.between('2025-07-01', '2026-12-24')].sort_values('ts').drop_duplicates(['symbol', 'day']); n0 = len(e)
hm = e.ts.dt.hour * 60 + e.ts.dt.minute + e.ts.dt.second / 60; e = e[(hm >= 560) & (hm <= 885)].copy()
e['i'] = np.searchsorted(days, e.day); e['adt'] = [adt[SI[s], i - 1] for s, i in zip(e.symbol, e.i)]; e = e[e.adt >= 5e7]
isin = read_df("SELECT symbol, isin FROM nse_stocks").set_index('symbol')['isin']; e['isin'] = e.symbol.map(isin); print('order wins, first per stock-day', n0, '| 09:20-14:45, 5 cr+', len(e), '| without an ISIN', e['isin'].isna().sum()); e = e.dropna(subset=['isin'])
if len(e) > 1000: e = e.sample(1000, random_state=20261228)
e['prev'] = days[e.i - 1]; ses = requests.Session()
def bars(key, a, b):
    f = f"{B}/{re.sub('[^A-Za-z0-9]', '_', key)}_{a}_{b}.json"
    if not os.path.exists(f):
        for k in range(4):
            r = ses.get(f"https://api.upstox.com/v3/historical-candle/{key.replace('|', '%7C').replace(' ', '%20')}/minutes/1/{b}/{a}", headers={'Accept': 'application/json'}, timeout=30); time.sleep(.25)
            if r.status_code == 200: json.dump(r.json()['data']['candles'], open(f, 'w')); break
            if r.status_code == 400: json.dump([], open(f, 'w')); break
            time.sleep(5 * (k + 1))
        else: return None
    o = {}
    for c in json.load(open(f)): o.setdefault(c[0][:10], []).append((int(c[0][11:13]) * 60 + int(c[0][14:16]), *map(float, c[1:5])))
    return {k: np.array(sorted(v)) for k, v in o.items()}
with ThreadPoolExecutor(3) as ex: S = list(ex.map(lambda r: bars('NSE_EQ|' + r.isin, r.prev, r.day), e.itertuples())); mk = sorted({(x[:7]) for x in list(e.day) + list(e.prev)}); I = {}
for q in mk: I.update(bars('NSE_INDEX|Nifty 50', q + '-01', str(pd.Period(q).end_time.date())) or {})
def trade(b, n, start):
    """entry at the first bar starting at or after `start`; both exits, minus NIFTY over the same minutes"""
    if b is None or n is None or not len(b) or not len(n): return None
    k = np.searchsorted(b[:, 0], start)
    if k >= len(b) or b[k, 0] >= 914: return None
    t, o = b[k, 0], b[k, 1]; g = lambda a, u: a[max(np.searchsorted(a[:, 0], u, 'right') - 1, 0)]; nk = n[min(np.searchsorted(n[:, 0], t), len(n) - 1), 1]
    r = [g(b, u)[4] / o - 1 - (g(n, u)[4] / nk - 1) for u in (min(t + 15, 914), 914)]; return (t, o, *r, b[k, 2] == b[k, 3])
R = []
for r, b in zip(e.itertuples(), S):
    if not b or r.day not in b: continue
    s = r.ts.hour * 60 + r.ts.minute + r.ts.second / 60; x = b[r.day]; a = trade(x, I.get(r.day), np.ceil(s + 1)); z = trade(x, I.get(r.day), np.ceil(s + 13)); c = trade(b.get(r.prev), I.get(r.prev), np.ceil(s + 1))
    if a is None: continue
    before = x[x[:, 0] + 1 <= s]; cost = float(round_trip_cost_bps(trade_type='intraday', adt=float(r.adt)))
    R.append(dict(day=r.day, symbol=r.symbol, late=a[0] - s, f1=a[2] - cost, f2=a[3] - cost, cost=cost, flat=a[4], gone=a[1] / before[-1, 4] - 1 if len(before) else np.nan, l1=z[2] - cost if z else np.nan, l2=z[3] - cost if z else np.nan, c1=c[2] - cost if c else np.nan, c2=c[3] - cost if c else np.nan))
R = pd.DataFrame(R); g = R.groupby('day').mean(numeric_only=True); h = '2026-04-01'; P = {}
print(f"events {len(R)}, days {len(g)}, {g.index.min()} to {g.index.max()}, cost {R.cost.mean():.3%}, entry after release {R.late.median():.1f} min median, single-price entry bar {R.flat.mean():.1%}")
print(f"move from the last price before release to entry: mean {g.gone.mean():+.3%}, median event {R.gone.median():+.3%}")
for k, nm in (('f1', 'F1 15 minutes'), ('f2', 'F2 to 15:15')):
    c = calibrated_nw(g[k], 1); p = c['p_cal'] / 2 if c['mean'] > 0 else 1 - c['p_cal'] / 2; mid = g.index[len(g) // 2]; P[k] = p; a, b = g[k][g.index < mid].mean(), g[k][g.index >= mid].mean()
    print(f"{nm}: net {c['mean']:+.3%} (gross {c['mean'] + g.cost.mean():+.3%}), t {c['t_nw']:+.2f}, one-sided p {p:.4f}, halves {a:+.3%} / {b:+.3%}, winning events {(R[k] > 0).mean():.0%} | 13 minutes late {g['l' + k[1]].mean():+.3%} | day before, same minute {g['c' + k[1]].mean():+.3%}")
o = sorted(P.values()); print('Holm: smallest p needs < 0.025:', o[0] < .025, '| then the other < 0.05:', o[0] < .025 and o[1] < .05)
R.to_csv(B + '/events.csv', index=False)
