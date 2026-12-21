"""I1-I3 of the pre-registration: one year of 15m bars, description only. Read-only.

    backend-python/venv/Scripts/python.exe research/out/instagram-strategies-20261221/intraday.py <cache folder>
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, 'src/server')
sys.path.insert(0, 'research/out/instagram-strategies-20261221')
from db_compat import read_df  # noqa: E402
from run import cross_up, ema, load  # noqa: E402

COST = 0.0018


def stop_target(j, fill, stop, o, h, l, c):
    """Entry inside or at the open of bar j; stop wins a tie; out at the last bar's close."""
    tgt = fill + 2 * (fill - stop)
    for k in range(j, len(c)):
        if k > j and (o[k] <= stop or o[k] >= tgt):
            return o[k]
        if l[k] <= stop:
            return stop
        if (k > j and h[k] >= tgt):
            return tgt
        if k == j and c[k] >= tgt:
            return c[k]
    return c[-1]


if __name__ == '__main__':
    px = load(sys.argv[1])
    g = px.groupby('symbol', sort=False)
    adt = g.val.transform(lambda s: s.rolling(20, min_periods=15).mean())
    px['el'] = (adt >= 5e7) & (px.c >= 15) & (g.cumcount() >= 251)
    px['el_prev'] = g.el.shift(1)
    ok = set(zip(px.symbol[px.el_prev == True], px.date[px.el_prev == True]))   # noqa: E712
    b = read_df("""SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata') AS t, open, high, low, close, vwap FROM intraday_ohlcv
                   WHERE interval='15m' AND (datetime AT TIME ZONE 'Asia/Kolkata')::time BETWEEN '09:15' AND '15:00:59'""")
    t = pd.to_datetime(b.t)
    b['date'], b['hm'] = t.dt.strftime('%Y-%m-%d'), t.dt.strftime('%H:%M')
    b = b.sort_values(['symbol', 't']).drop_duplicates(['symbol', 'date', 'hm'])
    res = {'I1 opening range breakout': [], 'I2 VWAP cross': [], 'I3 9/15 EMA on 15m': []}
    dropped = 0
    for s, x in b.groupby('symbol', sort=False):
        e9, e15 = ema(x.close, 9).values, ema(x.close, 15).values
        up, dn = cross_up(e9, e15), cross_up(e15, e9)
        A = {k: x[k].values for k in ('date', 'hm', 'open', 'high', 'low', 'close', 'vwap')}
        starts = np.flatnonzero(np.r_[True, A['date'][1:] != A['date'][:-1]])
        for a, z in zip(starts, np.r_[starts[1:], len(x)]):
            day = A['date'][a]
            if (s, day) not in ok or z - a < 20 or A['hm'][a] != '09:15':
                continue
            o, h, l, c, v, hm = (A[k][a:z] for k in ('open', 'high', 'low', 'close', 'vwap', 'hm'))
            n = len(c)
            lowest = min(o.min(), h.min(), l.min(), c.min())
            if not lowest > 0 or h.max() / lowest > 1.45:   # zero or broken bars; NSE bands cap a real day well below this
                dropped += 1
                continue
            brk = np.flatnonzero(h[1:] > h[0]) + 1
            if len(brk):
                j = brk[0]
                fill = max(o[j], h[0])
                if fill > l[0]:
                    res['I1 opening range breakout'].append((day, stop_target(j, fill, l[0], o, h, l, c) / fill - 1))
            for j in range(1, n - 1):
                if hm[j] >= '09:30' and c[j] > v[j] and c[j - 1] <= v[j - 1]:
                    fill = o[j + 1]
                    if fill > l[j]:
                        res['I2 VWAP cross'].append((day, stop_target(j + 1, fill, l[j], o, h, l, c) / fill - 1))
                    break
            for j in range(0, n - 1):
                if up[a + j]:
                    out = next((o[k + 1] for k in range(j + 1, n - 1) if dn[a + k]), c[-1])
                    res['I3 9/15 EMA on 15m'].append((day, out / o[j + 1] - 1))
                    break
    print('symbol-days dropped as broken:', dropped)
    for name, rows in res.items():
        r = pd.DataFrame(rows, columns=['date', 'gross'])
        print(f'  gross per trade: min {100 * r.gross.min():.1f}%  median {100 * r.gross.median():.3f}%  max {100 * r.gross.max():.1f}%')
        r['net'] = r.gross - COST
        day = r.groupby('date').net.mean()
        print(f'{name:28s} trades {len(r):7d}  days {len(day):3d}  win {100 * (r.net > 0).mean():5.1f}%  gross {100 * r.gross.mean():6.3f}%  '
              f'net {100 * r.net.mean():6.3f}%  t(day) {day.mean() / day.std() * len(day) ** .5:7.2f}  days up {100 * (day > 0).mean():4.1f}%')
