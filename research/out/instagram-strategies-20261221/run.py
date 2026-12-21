"""Runs docs/audits/2026-12-21-instagram-strategies-preregistration.md (daily part). Read-only.

    backend-python/venv/Scripts/python.exe research/out/instagram-strategies-20261221/run.py <cache folder>
"""
import glob, io, os, sys, zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, 'src/server')
from signal_eval import holm, newey_west_t  # noqa: E402

ARCH = 'C:/Users/amitk/nse-bhav-archive'
COST, CAP = 0.0030, 60
COLS = ['date', 'symbol', 'pc', 'o', 'h', 'l', 'c', 'vol', 'val']


def one(f):
    z = zipfile.ZipFile(f)
    t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
    t.columns = t.columns.str.strip()
    t = t[t.SERIES.str.strip() == 'EQ']
    out = t[['SYMBOL', 'PREVCLOSE', 'OPEN', 'HIGH', 'LOW', 'CLOSE', 'TOTTRDQTY', 'TOTTRDVAL']].copy()
    out.columns = COLS[1:]
    out.insert(0, 'date', os.path.basename(f)[:10])
    out['symbol'] = out.symbol.str.strip()
    return out


def load(cache):
    path = os.path.join(cache, 'ohlc.pkl')
    if os.path.exists(path):
        return pd.read_pickle(path)
    with ProcessPoolExecutor(4) as ex:
        a = pd.concat(ex.map(one, sorted(glob.glob(ARCH + '/20[12]*.zip')), chunksize=40), ignore_index=True)
    a = a[a.date <= '2020-12-31']
    from db_compat import read_df
    b = read_df("SELECT date::text AS date, symbol, prev_close AS pc, open AS o, high AS h, low AS l, close AS c, volume AS vol, "
                "turnover_lacs*1e5 AS val FROM nse_universe_history WHERE series='EQ' AND date >= '2021-01-01'")
    px = pd.concat([a, b[COLS]], ignore_index=True)
    px = px[(px.pc > 0) & (px.o > 0) & (px.h > 0) & (px.l > 0) & (px.c > 0)].drop_duplicates(['date', 'symbol'])
    px = px.sort_values(['symbol', 'date']).reset_index(drop=True)
    px.to_pickle(path)
    return px


def ema(x, n):
    return x.ewm(span=n, adjust=False).mean()


def rma(x, n):
    return x.ewm(alpha=1 / n, adjust=False).mean()


def cross_up(a, b):
    a, b = np.asarray(a), np.asarray(b)
    r = np.zeros(len(a), bool)
    r[1:] = (a[1:] > b[1:]) & (a[:-1] <= b[:-1])
    return r


def supertrend_up(h, l, c, n=10, mult=3.0):
    pc = c.shift(1)
    atr = rma(pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1), n).values
    mid, cv = ((h + l) / 2).values, c.values
    ub, lb = mid + mult * atr, mid - mult * atr
    up = np.ones(len(cv), bool)
    for i in range(1, len(cv)):
        if not (ub[i] < ub[i - 1] or cv[i - 1] > ub[i - 1]):
            ub[i] = ub[i - 1]
        if not (lb[i] > lb[i - 1] or cv[i - 1] < lb[i - 1]):
            lb[i] = lb[i - 1]
        up[i] = cv[i] > lb[i] if up[i - 1] else cv[i] > ub[i]
    return up


def setups(o, h, l, c, v):
    """id -> (entry flags, exit flags or None, level array, stop array). Flags are read at the close of their bar."""
    e9, e15, e20, e50 = ema(c, 9), ema(c, 15), ema(c, 20), ema(c, 50)
    s20, s44, s50, s200 = (c.rolling(n).mean() for n in (20, 44, 50, 200))
    d = c.diff()
    rsi = 100 - 100 / (1 + rma(d.clip(lower=0), 14) / rma((-d).clip(lower=0), 14))
    macd = ema(c, 12) - ema(c, 26)
    sig = ema(macd, 9)
    lower = s20 - 2 * c.rolling(20).std(ddof=0)
    st = supertrend_up(h, l, c)
    po, pc, ph, pl = o.shift(1), c.shift(1), h.shift(1), l.shift(1)
    green = c > o
    engulf = (pc < po) & green & (o <= pc) & (c >= po)
    body = (c - o).abs()
    hammer = (h > l) & (np.minimum(o, c) - l >= 2 * body) & (h - np.maximum(o, c) <= body)
    vma = v.rolling(20).mean()
    inside = (h < ph) & (l > pl)
    above = lambda a, b: (np.asarray(a) > np.asarray(b))
    flip_up = np.r_[False, st[1:] & ~st[:-1]]
    flip_dn = np.r_[False, ~st[1:] & st[:-1]]
    hv, lv = h.values, l.values
    return {
        'D1': (cross_up(e9, e15), cross_up(e15, e9), None, None),
        'D2': (cross_up(s50, s200), cross_up(s200, s50), None, None),
        'D3': ((above(s44, s44.shift(10)) & (l <= 1.01 * s44) & (c > s44) & green).values, None, hv, lv),
        'D4': ((above(e20, e50) & (l <= e20) & (c > e20) & (engulf | hammer)).values, None, hv, lv),
        'D5': (flip_up, flip_dn, None, None),
        'D6': (cross_up(rsi, np.full(len(c), 30.0)), above(rsi, 70), None, None),
        'D7': (cross_up(macd, sig), cross_up(sig, macd), None, None),
        'D8': (((c > lower) & (c.shift(1) < lower.shift(1))).values, above(c, s20 - 1e-12), None, None),
        'D9': (((c > h.shift(1).rolling(252).max()) & (v >= 1.5 * vma)).values, above(e20, c), None, None),
        'D10': (inside.values, None, ph.values, pl.values),
        'D11': (engulf.values, None, hv, lv),
        'D12': (((c / pc >= 1.03) & (h > l) & ((h - c) <= 0.05 * (h - l)) & (v >= 2 * vma)).values, None, None, None),
    }


def signal_exit(i, o, c, flags, pos):
    """Buy at the open after bar i; sell at the open after the first exit flag, or at the close of the 60th session."""
    e, n = i + 1, len(c)
    last = min(e + CAP - 1, n - 1)
    k = np.searchsorted(pos, e)
    j = pos[k] if k < len(pos) else n
    if j < last:
        return e, j + 1, o[e], o[j + 1], 'open', 'open', False
    return e, last, o[e], c[last], 'open', 'close', False


def stop_target(e, fill, stop, o, h, l, c, close_only):
    """Returns (exit bar, exit price, exit kind, filled inside the bar)."""
    tgt = fill + 2 * (fill - stop)
    last = min(e + CAP - 1, len(c) - 1)
    for j in range(e, last + 1):
        if close_only:
            if c[j] <= stop or c[j] >= tgt:
                return j, c[j], 'close', False
            continue
        if j > e and (o[j] <= stop or o[j] >= tgt):
            return j, o[j], 'open', False
        if l[j] <= stop:
            return j, stop, 'close', True
        if j > e and h[j] >= tgt:
            return j, tgt, 'close', True
        if j == e and c[j] >= tgt:
            return j, c[j], 'close', False
    return last, c[last], 'close', False


def run(px, seed=20261221):
    g = px.groupby('symbol', sort=False)
    # split/bonus adjusted series chained on NSE prev_close
    r = px.c / px.pc
    adjc = r.groupby(px.symbol).cumprod() * 100
    f = adjc / px.c
    for k in 'ohl':
        px['a' + k] = px[k] * f
    px['ac'], px['av'] = adjc, px.vol / f
    adt = g.val.transform(lambda s: s.rolling(20, min_periods=15).mean())
    px['el'] = (adt >= 5e7) & (px.c >= 15) & (g.cumcount() >= 251)
    dates = np.sort(px.date.unique())
    px['d'] = np.searchsorted(dates, px.date.values)
    # equal-weight benchmark of the names eligible the day before, as index levels at each open and close
    lagel = px.groupby('symbol', sort=False).el.shift(1).fillna(False).astype(bool)
    cc = (px.ac / g.ac.shift(1) - 1).clip(-.4, .4)
    co = (px.ao / g.ac.shift(1) - 1).clip(-.4, .4)
    day = pd.DataFrame({'d': px.d, 'cc': cc, 'co': co})[lagel].groupby('d').mean().reindex(range(len(dates))).fillna(0)
    bc = np.cumprod(1 + day.cc.values)
    bo = np.r_[1, bc[:-1]] * (1 + day.co.values)
    B = {'open': bo, 'close': bc}
    print('sessions', len(dates), dates[0], dates[-1], 'symbols', px.symbol.nunique(), 'eligible rows', int(px.el.sum()))

    data, cand = {}, {}
    for s, t in px.groupby('symbol', sort=False):
        if not t.el.any():
            continue
        o, h, l, c, v = (t[k].reset_index(drop=True) for k in ('ao', 'ah', 'al', 'ac', 'av'))
        sp = setups(o, h, l, c, v)
        A = dict(o=o.values, h=h.values, l=l.values, c=c.values, d=t.d.values, el=t.el.values, sp=sp,
                 pos={k: np.flatnonzero(x[1]) for k, x in sp.items() if x[1] is not None})
        data[s] = A
        for i in np.flatnonzero(t.el.values[:-1]):
            cand.setdefault(A['d'][i], []).append((s, i))
    rng = np.random.default_rng(seed)

    def trade(sid, A, i, real):
        o, h, l, c = A['o'], A['h'], A['l'], A['c']
        _, xf, level, stop = A['sp'][sid]
        if sid == 'D12':
            return [(i, i + 1, c[i], o[i + 1], 'close', 'open', False)]
        if xf is not None:
            return [signal_exit(i, o, c, xf, A['pos'][sid])]
        e = i + 1
        if not np.isfinite(stop[i]):
            return None
        if real:
            if not h[e] > level[i]:
                return None
            fill = max(o[e], level[i])
        else:
            fill = o[e]
        if fill <= stop[i]:
            return None
        out = []
        for close_only in (False, True):
            x, p, kind, intrabar = stop_target(e, fill, stop[i], o, h, l, c, close_only)
            out.append((e, x, fill, p, 'open', kind, intrabar))
        return out

    def record(A, out):
        e, x, pin, pout, kin, kout, intrabar = out[0]
        bench = B[kout][A['d'][x]] / B[kin][A['d'][e]] - 1
        row = [pout / pin - 1 - COST, pout / pin - 1 - COST - bench, A['d'][x] - A['d'][e], intrabar]
        if len(out) > 1:
            _, x2, _, p2, _, k2, _ = out[1]
            row.append(p2 / pin - 1 - COST - (B[k2][A['d'][x2]] / B[kin][A['d'][e]] - 1))
        else:
            row.append(row[1])
        return row

    res = {}
    for sid in data[next(iter(data))]['sp']:
        real, ctl = [], []
        for s, A in data.items():
            flags = A['sp'][sid][0]
            free = -1
            for i in np.flatnonzero(flags[:-1]):
                if i <= free or not A['el'][i]:
                    continue
                out = trade(sid, A, i, True)
                if not out:
                    continue
                free = out[0][1] - 1
                m = dates[A['d'][i]][:7]
                real.append([m] + record(A, out))
                pool = cand[A['d'][i]]
                for _ in range(5):          # a random name can be untradeable (open below its stop); redraw
                    s2, i2 = pool[rng.integers(len(pool))]
                    out2 = trade(sid, data[s2], i2, False)
                    if out2:
                        ctl.append([m] + record(data[s2], out2))
                        break
        cols = ['m', 'net', 'ex', 'days', 'intrabar', 'ex_close']
        res[sid] = (pd.DataFrame(real, columns=cols), pd.DataFrame(ctl, columns=cols))
        print(sid, len(real), 'trades', flush=True)
    return res


NAMES = {'D1': '9/15 EMA cross', 'D2': 'Golden cross 50/200', 'D3': '44 SMA bounce', 'D4': '20 EMA pullback candle',
         'D5': 'Supertrend 10,3', 'D6': 'RSI back above 30', 'D7': 'MACD cross', 'D8': 'Bollinger bounce',
         'D9': '52-week breakout + volume', 'D10': 'Inside bar breakout', 'D11': 'Bullish engulfing', 'D12': 'BTST strong close'}


def summarise(res):
    rows = []
    for sid, (t, k) in res.items():
        t = t[t.m >= '2012-01']
        k = k[k.m >= '2012-01']
        monthly = t.groupby('m').ex.mean()
        mean, se, tstat = newey_west_t(monthly, 3)
        diff = (monthly - k.groupby('m').ex.mean()).dropna()
        sel, conf = t[t.m <= '2018-12'], t[t.m >= '2019-01']
        rows.append(dict(id=sid, setup=NAMES[sid], trades=len(t), win=100 * (t.net > 0).mean(), days=t.days.mean(),
                         net=100 * t.net.mean(), net_med=100 * t.net.median(), excess=100 * t.ex.mean(),
                         ex_sel=100 * sel.ex.mean(), ex_conf=100 * conf.ex.mean(), ex_2024_26=100 * t[t.m >= '2024-01'].ex.mean(),
                         t_month=tstat, p=stats.t.sf(tstat, len(monthly) - 1), random_excess=100 * k.ex.mean(),
                         vs_random_t=newey_west_t(diff, 3)[2], intrabar_pct=100 * t.intrabar.mean(), excess_close_exit=100 * t.ex_close.mean()))
    R = pd.DataFrame(rows)
    R['holm'] = holm(list(R.p))
    R['pass'] = R.holm & (R.ex_sel > 0) & (R.ex_conf > 0) & (R.vs_random_t > 2) & (R.excess_close_exit > 0)
    return R


if __name__ == '__main__':
    # self-check: stop wins when one daily bar holds both stop and target
    a = np.array
    assert stop_target(0, 100, 90, a([100.0]), a([130.0]), a([80.0]), a([125.0]), False)[1] == 90
    R = summarise(run(load(sys.argv[1])))
    R.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results.csv'), index=False, float_format='%.3f')
    print(R.to_string(index=False, float_format=lambda x: f'{x:.2f}'))
