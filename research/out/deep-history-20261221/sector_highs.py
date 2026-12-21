"""H6 descriptive part: P(new 20-session high in the next 5 sessions) by sector breadth tercile, own state held fixed. Read-only. Usage: sector_highs.py <cache folder>"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, 'src/server'); from db_compat import read_df
px = pd.read_pickle(os.path.join(sys.argv[1], 'deep.pkl')); px = px[(px.open > 0) & (px.close > 0) & (px.pc > 0) & (px.date >= '2020-01-01')].drop_duplicates(['date', 'symbol'])
C = px.pivot(index='date', columns='symbol', values='close'); PC = px.pivot(index='date', columns='symbol', values='pc'); V = px.pivot(index='date', columns='symbol', values='val')
R = np.log(C / PC); L = R.fillna(0).cumsum().where(R.notna().cummax()).ffill(); D = np.array(C.index)
el = ((V.rolling(20, min_periods=15).mean() >= 5e7) & (C >= 15) & R.notna()).values; Lv = L.values
sec = read_df("SELECT symbol, sector FROM nse_stocks WHERE sector IS NOT NULL").drop_duplicates('symbol').set_index('symbol').sector
S = pd.factorize(C.columns.map(sec).values)[0]; rows = []
for i in range(260, len(D) - 5, 5):                       # non-overlapping 5-session windows, 2021 onward
    if D[i] < '2021-01': continue
    e = el[i] & (S >= 0); mx = np.nanmax(Lv[i - 19:i + 1], axis=0); at = Lv[i] >= mx - 1e-9; gap = Lv[i] - mx   # <= 0, 0 = at a 20-session high
    ev = np.nanmax(Lv[i + 1:i + 6], axis=0) > mx + 1e-9
    br = np.full(len(S), np.nan)
    for g in set(S[e]): m = e & (S == g); br[m] = at[m].mean()
    # own state: at a high today / within 3% / further
    own = np.where(at, 0, np.where(gap > -.03, 1, 2)); ok = e & np.isfinite(br)
    t1, t2 = np.nanpercentile(br[ok], [33.3, 66.7]); b = np.where(br <= t1, 0, np.where(br <= t2, 1, 2))
    for ob in (-1, 0, 1, 2):
        for bb in (0, 1, 2):
            m = ok & (b == bb) & ((own == ob) if ob >= 0 else True)
            if m.sum() >= 20: rows.append((D[i], ob, bb, ev[m].mean(), m.sum()))
T = pd.DataFrame(rows, columns=['d', 'own', 'br', 'p', 'n']); base = T[T.own == -1].groupby('d').p.mean().mean()
print('unconditional P(new 20d high within 5 sessions):', round(base, 3), ' windows', T.d.nunique())
lab = {-1: 'all stocks', 0: 'own: at a 20d high today', 1: 'own: within 3% of it', 2: 'own: further than 3%'}
for ob in (-1, 0, 1, 2):
    g = T[T.own == ob].pivot(index='d', columns='br', values='p').dropna(); d = g[2] - g[0]
    print(f'{lab[ob]:28s} weak-sector {g[0].mean():.3f}  mid {g[1].mean():.3f}  strong-sector {g[2].mean():.3f}  strong minus weak {d.mean():+.3f} t {d.mean() / (d.std() / len(d) ** .5):.2f} windows {len(d)}')
