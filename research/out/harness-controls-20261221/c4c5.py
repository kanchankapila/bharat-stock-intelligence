"""C4 planted gain through the 23-setup grader; C5 same setups seen the way web articles show them. Usage: c4c5.py <cache dir>"""
import os, sys, math, json, warnings, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings('ignore'); sys.path[:0] = ['src/server', 'research/out/swing-setups-20261207']
import run_study as rs, price_setups as ps, indian_market_costs as imc
NIFTY = None
def init(n): global NIFTY; NIFTY = n
def one(a): return rs.per_symbol(a[0], a[1], NIFTY)
if __name__ == '__main__':
    S = sys.argv[1]; f = S + '/ev.pkl'
    if not os.path.exists(f):
        o = pd.read_pickle(S + '/ohlcv.pkl'); o['date'] = pd.to_datetime(o.date)
        for c in ('open', 'high', 'low', 'close', 'volume'): o[c] = pd.to_numeric(o[c]).astype(float)
        o = o[(o.open > 0) & (o.close > 0)]; nifty = o[o.symbol == 'NIFTY50'].set_index('date').close
        gs = [(s, g[['date', 'open', 'high', 'low', 'close', 'volume']]) for s, g in o.groupby('symbol') if len(g) >= 400]
        with ProcessPoolExecutor(6, initializer=init, initargs=(nifty,)) as ex: r = list(ex.map(one, gs, chunksize=20))
        pd.to_pickle((pd.concat([a for a, _ in r]), pd.DataFrame([e for _, x in r for e in x], columns=['setup', 'h', 'symbol', 'date', 'fwd', 'adt'])), f)
    panel, ev = pd.read_pickle(f); el = panel[panel.elig10]; uni = el.groupby('date').fwd10.mean()
    cost = lambda a: np.array([imc.round_trip_cost_bps(notional=1e6, trade_type='delivery', participation_rate=imc.participation_from_adt(x), adt=x) for x in a])
    rng = np.random.default_rng(0); full = 'fixed' not in S
    print('C4 share of random-entry setups that PASS (rule: net>0, p<0.05/23, both halves >0), by planted gross gain per 10-day trade')
    dts, fw, adt = el.date.values, el.fwd10.values, el.adt.values; u = uni.reindex(el.date).values; cs = cost(np.random.default_rng(1).choice(adt, 3000)).mean()
    print('   mean cost used', round(cs * 100, 3), '%')
    ALLD = np.unique(dts)
    for n in (1500, 5000, 20000) if full else ():
        base = []
        for _ in range(60):
            i = rng.choice(len(fw), n, replace=False); base.append(pd.Series(fw[i] - u[i] - cs, index=pd.DatetimeIndex(dts[i])).groupby(level=0).mean())
        row = {}; se = []
        for gain in (0, .003, .005, .0075, .01, .015):
            k = 0
            for s in base:
                r = rs.grade(s + gain); k += r['mean_net_excess_pct'] > 0 and r['p'] < .05 / 23 and r['first_half_pct'] > 0 and r['second_half_pct'] > 0
                if gain == 0: se.append(abs(r['mean_net_excess_pct'] / r['t']))
            row[f'{gain*100:.2f}%'] = round(k / len(base), 2)
        print(f'   {n} trades, median std error {np.median(se):.3f}% ->', row)
    old = json.load(open('research/out/swing-setups-20261207/result.json'))['results']
    o = pd.read_pickle(S + '/ohlcv.pkl'); o['date'] = pd.to_datetime(o.date); o['close'] = pd.to_numeric(o.close).astype(float); o = o.sort_values(['symbol', 'date'])
    o['cc'] = o.groupby('symbol').close.shift(-10) / o.close - 1
    e = ev[ev.h == 10].merge(o[['symbol', 'date', 'cc']], on=['symbol', 'date']); e['uni'] = uni.reindex(e.date).values
    e['cost'] = cost(e.adt); e['net'] = e.fwd - e.uni - e.cost
    print('C5 columns: web view (entry at signal close, no cost, no benchmark) mean and win rate | next-open gross | excess over universe | net | t | smallest gross excess it could have proved (3.9 se + cost) | verdict on file')
    b0 = el[['symbol', 'date']].merge(o[['symbol', 'date', 'cc']], on=['symbol', 'date'])
    print(f"   {'any eligible stock, any day':30s} web {b0.cc.mean()*100:6.2f}% win {(b0.cc>0).mean()*100:4.0f}% | {el.fwd10.mean()*100:5.2f}")
    for nm in ps.SETUPS:
        x = e[e.setup == nm]
        if len(x) < 50: continue
        r = rs.grade(x.groupby('date').net.mean()); se_ = abs(r['mean_net_excess_pct'] / r['t'])
        print(f"   {nm:30s} web {x.cc.mean()*100:6.2f}% win {(x.cc>0).mean()*100:4.0f}% | {x.fwd.mean()*100:5.2f} | {(x.fwd-x.uni).mean()*100:5.2f} | {r['mean_net_excess_pct']:6.2f} | {r['t']:5.2f} | {3.9*se_+x.cost.mean()*100:5.2f} | {'clearly loses after cost' if r['t'] < -2 else 'cannot tell from zero' if r['t'] < 3.07 else 'beats'} | {old[nm+'|h10'].get('verdict')} n={len(x)}")
