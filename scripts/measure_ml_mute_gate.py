"""AF-20261227-25: the served list against the same blend with the ML order left in. Read-only.
Rule: docs/audits/2026-12-27-ml-mute-gate-preregistration.md. Usage: --start YYYY-MM-DD --end YYYY-MM-DD"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'server'))
H, TOP, MIN_VALUE, MIN_NAMES = 5, 50, 5e7, 100


def blend(day, weights, with_ml):
    """Percentile of each engine on the day, weighted over the engines a stock has (as unified_ranker._blend does)."""
    cols = {'confluence': 'conf', 'technical': 'tech', **({'ml': 'p'} if with_ml else {})}
    num = den = 0.0
    for engine, col in cols.items():
        r = day[col].rank(pct=True)
        num = num + r.fillna(0) * weights[engine]
        den = den + r.notna() * weights[engine]
    return num / den.where(den > 0)


def nw_t(s, lag=H):
    s = np.asarray(s, float)
    s = s[np.isfinite(s)]
    n, e = len(s), s - s.mean()
    v = e @ e / n + 2 * sum((1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, min(lag, n - 1) + 1))
    return s.mean() / np.sqrt(v / n) if v > 0 else float('nan')


def compare(df, weights, cost=0.0):
    """df: d, symbol, regime, conf, tech, p, ret. One row per date with both arms' rank IC, top-50 return and turnover;
    cost is one round trip as a fraction, paid only for names that leave the list."""
    out, past = [], {'A': [], 'B': []}
    for d, day in df.groupby('d'):
        day = day.dropna(subset=['ret'])
        if len(day) < MIN_NAMES or day.p.notna().sum() < MIN_NAMES:
            continue
        w, row = weights.get(day.regime.iloc[0], weights['SIDEWAYS']), {'d': d}
        for arm in 'AB':
            s = blend(day, w, arm == 'B')
            top = set(day.symbol[s.nlargest(TOP).index])
            row[f'ic{arm}'] = s.corr(day.ret, method='spearman')
            row[f'top{arm}'] = day.ret[day.symbol.isin(top)].mean() - day.ret.mean()
            row[f'to{arm}'] = 1 - len(top & past[arm][-H]) / TOP if len(past[arm]) >= H else np.nan     # names sold after H sessions
            row[f'net{arm}'] = row[f'top{arm}'] - row[f'to{arm}'] * cost
            past[arm].append(top)
        out.append(row)
    return pd.DataFrame(out)


def load(start, end):
    from db_compat import read_df
    lists = read_df("""SELECT DISTINCT ON (symbol, valid) symbol, regime, conf, tech, valid FROM (
        SELECT symbol, regime, confluence_score::float conf, technical_score::float tech, generated_at,
               (generated_at AT TIME ZONE 'Asia/Kolkata')::date::text valid FROM unified_recommendations_history
        WHERE generated_at >= CAST(? AS date) AND generated_at < CAST(? AS date) + 4) x ORDER BY symbol, valid, generated_at""", (start, end))
    ml = read_df("""SELECT symbol, date::text d, MAX(win_probability)::float p, MAX(win_probability_scored_at::text) scored FROM technical_signals
        WHERE win_probability IS NOT NULL AND win_probability_scored_at IS NOT NULL AND date BETWEEN ? AND ? GROUP BY 1, 2""", (start, end))
    bars = read_df("""SELECT symbol, date::date::text d, open::float o, close::float c, volume::float v FROM stock_ohlcv
        WHERE date >= CAST(? AS date) - 60 AND COALESCE(is_suspect, 0) = 0 AND open > 0 AND close > 0""", (start,)).sort_values(['symbol', 'd'])
    g = bars.groupby('symbol')
    bars['adv'] = (bars.c * bars.v).groupby(bars.symbol).transform(lambda s: s.rolling(20, min_periods=15).median())
    bars['ret'] = g.c.shift(-H) / g.o.shift(-1) - 1
    days = np.array(sorted(bars.d.unique()))
    nxt = dict(zip(days[:-1], days[1:]))
    cut = pd.to_datetime(ml.d.map(nxt) + ' 09:15').dt.tz_localize('Asia/Kolkata')
    ml = ml[pd.to_datetime(ml.scored, utc=True, format='ISO8601') < cut]
    if lists.empty or ml.empty:
        return pd.DataFrame(columns=['d', 'symbol', 'regime', 'conf', 'tech', 'p', 'ret'])
    # a list belongs to the last session on or before the day it was made
    lists['d'] = [days[i - 1] if (i := np.searchsorted(days, v, side='right')) else None for v in lists.valid]
    lists = lists.sort_values('valid').drop_duplicates(['symbol', 'd'])
    return lists.merge(ml[['symbol', 'd', 'p']], on=['symbol', 'd'], how='left').merge(
        bars[bars.adv >= MIN_VALUE][['symbol', 'd', 'ret']], on=['symbol', 'd']).query('abs(ret) < 1')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', default='2026-12-28')
    ap.add_argument('--end', default='2027-12-31')
    a = ap.parse_args()
    from indian_market_costs import round_trip_cost_bps
    from unified_ranker import REGIME_WEIGHTS
    cost = round_trip_cost_bps(asset_class='equity', trade_type='delivery', adt=MIN_VALUE)          # a fraction, despite its name
    r = compare(load(a.start, a.end), REGIME_WEIGHTS, cost)
    if r.empty:
        print('no graded session yet')
        return
    print(f"{len(r)} sessions, {len(r) / H:.1f} independent, {r.d.min()} to {r.d.max()}" + ('  LOW-DATA' if len(r) < 20 * H else ''))
    print(f"rank IC   A {r.icA.mean():+.4f} (t {nw_t(r.icA):.2f})   B {r.icB.mean():+.4f} (t {nw_t(r.icB):.2f})   "
          f"B-A {(r.icB - r.icA).mean():+.4f} (t {nw_t(r.icB - r.icA):.2f})")
    print(f"top {TOP} over the average, before costs   A {100 * r.topA.mean():+.2f}%   B {100 * r.topB.mean():+.2f}%   "
          f"B-A {100 * (r.topB - r.topA).mean():+.2f}% (t {nw_t(r.topB - r.topA):.2f})")
    print(f"after {100 * cost:.2f}% a round trip   A {100 * r.netA.mean():+.2f}%   B {100 * r.netB.mean():+.2f}%   "
          f"B-A {100 * (r.netB - r.netA).mean():+.2f}% (t {nw_t(r.netB - r.netA):.2f})")
    print(f"names replaced after {H} sessions   A {100 * r.toA.mean():.0f}%   B {100 * r.toB.mean():.0f}%")


if __name__ == '__main__':
    main()
