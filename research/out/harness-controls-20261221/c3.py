"""C3 planted score through factor_backtest.run_backtest. Usage: c3.py <cache dir>"""
import sys, contextlib, io, numpy as np, pandas as pd; sys.path.insert(0, 'src/server')
import factor_backtest as fb
S = sys.argv[1]; p = pd.read_pickle(S + '/ohlcv.pkl'); p = p[p.sus == 0].copy()
for c in ('open', 'close', 'volume'): p[c] = pd.to_numeric(p[c]).astype(float)
p = p[~p.symbol.str.contains('BEES|ETF|^NIFTY|INDIAVIX|SENSEX')].sort_values(['symbol', 'date']); g = p.groupby('symbol')
p['next_open'] = g.open.shift(-1); p['t'] = p.close * p.volume; p['adt'] = g.t.rolling(20, min_periods=10).mean().reset_index(level=0, drop=True)
p['fwd'] = g.open.shift(-22) / p.next_open - 1; p['eligible'] = (p.adt >= 5e7) & p.next_open.notna(); p = p[p.date >= '2021-02-01']
ex, la = fb.index_exit_prices(p), fb.index_last_alive(p); dates = sorted(p.loc[p.eligible, 'date'].unique())[::21]
q = p[p.eligible & p.date.isin(dates)].reset_index(drop=True); full = p[['symbol', 'date', 'eligible', 'next_open']]
rk = q.groupby('date').fwd.rank(pct=True); from_n = lambda u: (u - .5) * 12 ** .5; f = from_n(rk).fillna(0).values
print('rebalances', len(dates), 'median names', int(q.groupby('date').size().median()))
for ic in (0, .02, .03, .04, .05, .10):
    out = []
    for seed in range(20):
        q['s'] = ic * f + (1 - ic * ic) ** .5 * np.random.default_rng(seed).normal(size=len(q)); fb.FACTORS['planted'] = lambda d: d['s']
        with contextlib.redirect_stdout(io.StringIO()): r = fb.run_backtest(full, 'planted', 21, 50, 25, by_date={d: x for d, x in q.groupby('date')}, exit_by_date=ex, last_alive=la)
        out.append(r)
    d = pd.DataFrame([{k: r[k] for k in ('gross_per_period_pct', 'universe_per_period_pct', 'cost_per_period_pct', 'net_excess_vs_universe_pct', 'excess_t_stat')} for r in out])
    print(f"IC {ic:.2f} gross excess {(d.gross_per_period_pct - d.universe_per_period_pct).mean():6.3f}%  net excess {d.net_excess_vs_universe_pct.mean():6.3f}%  mean t {d.excess_t_stat.mean():5.2f}  share of 20 seeds with t>=2: {(d.excess_t_stat >= 2).mean():.2f}")
