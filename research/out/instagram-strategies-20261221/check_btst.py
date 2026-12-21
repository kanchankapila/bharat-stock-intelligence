"""Post-result checks on D12 (not part of the pre-registered rule): can the entry be filled? Read-only.

    backend-python/venv/Scripts/python.exe research/out/instagram-strategies-20261221/check_btst.py <cache folder>
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, 'src/server')
sys.path.insert(0, 'research/out/instagram-strategies-20261221')
from db_compat import read_df  # noqa: E402
from run import COST, load  # noqa: E402


def stat(t, label):
    m = t.groupby(t.date.str[:7]).ex.mean()
    print(f'{label:52s} n {len(t):6d}  win {100 * (t.net > 0).mean():5.1f}%  net {100 * t.net.mean():6.2f}%  '
          f'excess {100 * t.ex.mean():6.2f}%  t(month) {m.mean() / m.std() * len(m) ** .5:6.2f}')


if __name__ == '__main__':
    px = load(sys.argv[1])
    g = px.groupby('symbol', sort=False)
    adt = g.val.transform(lambda s: s.rolling(20, min_periods=15).mean())
    vma = g.vol.transform(lambda s: s.rolling(20).mean())
    px['el'] = (adt >= 5e7) & (px.c >= 15) & (g.cumcount() >= 251)
    nx_o, nx_pc, nx_d = g.o.shift(-1), g.pc.shift(-1), g.date.shift(-1)
    px['ov'] = nx_o / nx_pc - 1                              # overnight return, corporate-action safe
    bench = px[px.el].groupby('date').ov.apply(lambda s: s.clip(-.4, .4).mean())
    up = px.c / px.pc - 1
    sig = px.el & (up >= .03) & (px.h > px.l) & ((px.h - px.c) <= .05 * (px.h - px.l)) & (px.vol >= 2 * vma) & nx_d.notna()
    t = px[sig & (px.date >= '2012-01-01')].copy()
    t['up'] = up[t.index]
    t['net'] = t.ov - COST
    t['ex'] = t.net - bench.reindex(t.date).values
    locked = (t.c == t.h) & np.any([(t.up - b).abs() < .0015 for b in (.05, .10, .20)], axis=0)
    stat(t, 'all D12 signals')
    stat(t[locked], 'close = high at a 5/10/20% band (likely locked)')
    stat(t[~locked], 'the rest')
    stat(t[t.c < t.h], 'close below the day high (a seller was there)')
    stat(t[(t.c < t.h) & (t.date >= '2024-01-01')], 'close below high, 2024-2026')

    # realistic clock: decide with what is known at 15:00, buy the 15:00 bar open, sell next open (one year of 15m bars)
    bars = read_df("""SELECT symbol, (datetime AT TIME ZONE 'Asia/Kolkata')::date::text AS date, datetime, open, high, low, close, volume
                      FROM intraday_ohlcv WHERE interval='15m' AND (datetime AT TIME ZONE 'Asia/Kolkata')::time < '15:15'""")
    bars = bars.sort_values(['symbol', 'datetime'])
    day = bars.groupby(['symbol', 'date'])
    lowest = day[['open', 'low', 'close']].transform('min').min(axis=1)
    bars = bars[(lowest > 0) & (day.high.transform('max') / lowest <= 1.45)]   # zero or broken bars
    before = bars[pd.to_datetime(bars.datetime, utc=True).dt.tz_convert('Asia/Kolkata').dt.strftime('%H:%M') < '15:00']
    known = before.groupby(['symbol', 'date']).agg(px1500=('close', 'last'), hi=('high', 'max'), lo=('low', 'min'), v=('volume', 'sum'))
    at = bars[pd.to_datetime(bars.datetime, utc=True).dt.tz_convert('Asia/Kolkata').dt.strftime('%H:%M') == '15:00']
    known['buy'] = at.drop_duplicates(['symbol', 'date']).set_index(['symbol', 'date']).open
    d = px.set_index(['symbol', 'date'])[['c', 'pc', 'ov']].copy()
    d['el_prev'] = g.el.shift(1).values
    d['vma_prev'] = vma.groupby(px.symbol).shift(1).values
    k = known.join(d, how='inner').dropna(subset=['buy', 'ov', 'vma_prev']).reset_index()
    k = k[(k.el_prev == True) & ((k.buy / k.c - 1).abs() < .15)]   # noqa: E712  (15% = a basis mismatch between the two feeds)
    s = k[(k.px1500 / k.pc - 1 >= .03) & (k.hi > k.lo) & (k.hi - k.px1500 <= .05 * (k.hi - k.lo)) & (k.v >= 2 * k.vma_prev)].copy()
    s['net'] = (1 + s.ov) * s.c / s.buy - 1 - COST
    s['ex'] = s.net - bench.reindex(s.date).values
    stat(s, 'signal and fill at 15:00, sell next open (1 year)')
    s['net'] = s.ov - COST
    s['ex'] = s.net - bench.reindex(s.date).values
    stat(s, 'same trades, filled at the official close instead')
    year = t[t.date >= k.date.min()]
    stat(year, 'daily D12 rule over the same year')
    stat(year[year.c < year.h], '  of which close below high')
