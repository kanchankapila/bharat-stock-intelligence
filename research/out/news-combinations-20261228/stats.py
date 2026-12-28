import sys, numpy as np, pandas as pd
sys.path.insert(0, 'src/server')
from signal_eval import calibrated_nw, newey_west_t, nw_lags
from indian_market_costs import round_trip_cost_bps
from scipy.stats import rankdata, norm
def cost(adt): return np.array([round_trip_cost_bps(trade_type='delivery', adt=float(a)) for a in np.atleast_1d(adt)])
def nw(x, h):
    x = pd.Series(x).dropna(); 
    return (np.nan, np.nan) if len(x) < 12 else (x.mean(), newey_west_t(x, nw_lags(len(x), h))[2])
def auc(v, pos, neg):
    """share of (pos, neg) pairs where pos ranks higher"""
    a, b = v[pos], v[neg]; a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 4 or len(b) < 4: return np.nan
    r = rankdata(np.concatenate([a, b])); return (r[:len(a)].sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b))
def ic(v, y):
    k = np.isfinite(v) & np.isfinite(y)
    if k.sum() < 40: return np.nan
    a, b = rankdata(v[k]), rankdata(y[k]); return np.corrcoef(a, b)[0, 1] if a.std() > 0 else np.nan
