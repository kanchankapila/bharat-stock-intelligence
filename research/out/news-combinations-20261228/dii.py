"""After-the-fact look at the one index-level input that passed (NOT pre-registered). Usage: dii.py <cache>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import *; from stats import *
C = sys.argv[1]; px = pd.read_csv(C + '/px.csv', usecols=['symbol', 'date', 'open', 'close']); n = px[px.symbol == 'NIFTY50'].drop_duplicates('date').set_index('date').sort_index(); n = n[n.index < '2026-12-28']; T = n.index
a = pd.read_csv(C + '/part.csv'); g = a[(a.kind == 'oi') & (a.client_type == 'DII')].drop_duplicates('trade_date').set_index('trade_date').sort_index(); s = (g.fut_idx_long / (g.fut_idx_long + g.fut_idx_short)); d = s.diff(5).dropna(); print('DII long share', s.describe().round(3).to_dict())
i = np.searchsorted(d.index.values, T.values, 'left') - 1; x = pd.Series(np.where(i >= 0, d.values[np.maximum(i, 0)], np.nan), T); y = n.close.shift(-4) / n.open - 1; z = pd.DataFrame({'x': x, 'y': y}).dropna()
med = z.x.expanding(120).median().shift(); z['up'] = z.x > med; z = z[med.notna()]
for k in range(5):
    q = z.iloc[k::5]; u, v = q.y[q.up], q.y[~q.up]; print(f'start {k}: windows {len(q)} | long share rising: {len(u)} avg {u.mean():+.2%} up {np.mean(u > 0):.0%} | falling: {len(v)} avg {v.mean():+.2%} up {np.mean(v > 0):.0%}')
z['yr'] = z.index.str[:4]; print(z.groupby(['yr', 'up']).y.mean().unstack().map('{:+.2%}'.format).to_string())
