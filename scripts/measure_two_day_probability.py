"""AF-20261103-17: the higher of two sessions' win probability (live) against the latest one. Read-only.
Rule: docs/audits/2026-12-27-two-day-probability-preregistration.md"""
import os
import sys

import numpy as np
import pandas as pd

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'server')]
from measure_ml_mute_gate import H, MIN_NAMES, MIN_VALUE, nw_t  # noqa: E402


def arms(p, days):
    """p: symbol, d, p. Adds a (the higher of this and the previous session) and older (the previous one was higher)."""
    prev = p.assign(d=p.d.map(dict(zip(days[:-1], days[1:])))).rename(columns={'p': 'prev'})
    x = p.merge(prev, on=['symbol', 'd'], how='left')
    x['a'] = x[['p', 'prev']].max(axis=1)
    x['older'] = x.prev > x.p
    return x


def per_date(x):
    rows = []
    for d, g in x.dropna(subset=['ret']).groupby('d'):
        if len(g) >= MIN_NAMES and g.prev.notna().sum() >= MIN_NAMES:
            rows.append({'d': d, 'a': g.a.corr(g.ret, method='spearman'), 'b': g.p.corr(g.ret, method='spearman'), 'older': g.older.mean()})
    return pd.DataFrame(rows)


def main():
    from db_compat import read_df
    from scoring_engine import ml_alignment_points
    p = read_df("""SELECT symbol, date::text d, COALESCE(calibrated_win_probability, win_probability)::float p,
        win_probability_scored_at::text scored FROM technical_signals
        WHERE win_probability IS NOT NULL AND win_probability_scored_at IS NOT NULL AND date >= '2026-08-01'""")
    bars = read_df("""SELECT symbol, date::date::text d, open::float o, close::float c, volume::float v FROM stock_ohlcv
        WHERE date >= '2026-06-01' AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0""").sort_values(['symbol', 'd'])
    g = bars.groupby('symbol')
    bars['adv'] = (bars.c * bars.v).groupby(bars.symbol).transform(lambda s: s.rolling(20, min_periods=15).median())
    bars['ret'] = g.c.shift(-H) / g.o.shift(-1) - 1
    days = np.array(sorted(bars.d.unique()))
    cut = pd.to_datetime(p.d.map(dict(zip(days[:-1], days[1:]))) + ' 09:15').dt.tz_localize('Asia/Kolkata')
    p = p[pd.to_datetime(p.scored, utc=True, format='ISO8601') < cut][['symbol', 'd', 'p']]
    x = arms(p, days).merge(bars[bars.adv >= MIN_VALUE][['symbol', 'd', 'ret']], on=['symbol', 'd']).query('ret.isna() or abs(ret) < 1')
    r = per_date(x)
    diff, half = r.b - r.a, len(r) // 2
    print(f"{len(r)} sessions, {len(r) / H:.1f} independent, {r.d.min()} to {r.d.max()}" + ('  LOW-DATA' if len(r) < 20 * H else ''))
    print(f"rank IC   higher of two {r.a.mean():+.4f} (t {nw_t(r.a):.2f})   latest {r.b.mean():+.4f} (t {nw_t(r.b):.2f})   "
          f"latest minus higher {diff.mean():+.4f} (t {nw_t(diff):.2f}; halves {diff[:half].mean():+.4f} / {diff[half:].mean():+.4f})")
    band = lambda s: np.select([s < .30, s < .40, s >= .55], [0, 1, 3], 2)
    pts = x.a.map(ml_alignment_points) - x.p.map(ml_alignment_points)
    print(f"older value used for {100 * x.older.mean():.0f}% of stock-days; live gives {pts.mean():.2f} more points of 20 on average, "
          f"3 or more on {100 * (pts >= 3).mean():.1f}%; bonus or discount band differs on {100 * (band(x.a) != band(x.p)).mean():.1f}%")


if __name__ == '__main__':
    main()
