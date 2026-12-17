"""AF-20261213-08: rerun the recorded factor_backtest.py verdicts on (legacy | fixed clamp 50 | fixed clamp 300) panels.

legacy  = the pickled panel built BEFORE the admission filter (every bhavcopy-only EQ/BE symbol admitted), clamp 50.
fixed50 = load_price_panel() after the fix, clamp 50 (isolates the admission fix).
fixed300= same panel, clamp 300 (adds the clamp ruling, a judgement made after seeing results).
Usage: python rerun.py <src/server> <legacy_panel.pkl> <fixed_panel.pkl> <out.csv>
"""
import sys, os
sys.path.insert(0, sys.argv[1])
import pandas as pd
import factor_backtest as fb

FACTORS = ['momentum_12_1', 'value_book_to_price', 'insider_net', 'momentum_21d', 'momentum_63d', 'reversal_21d',
           'high_vol', 'low_vol', 'delivery_pct', 'delivery_spike', 'delivery_trend', 'mojo_indigraph', 'gap_down',
           'gap_up', 'low_beta', 'low_idio_vol', 'low_max_ret', 'near_52w_high', 'screener_breadth',
           'mean_reversion_14', 'fs_atr_pct_inv', 'fs_bb_width_inv', 'earnings_beat_yoy', 'earnings_beat_qoq']
FACTORS = [f for f in FACTORS if f in fb.FACTORS]
KEYS = ['periods', 'net_excess_vs_universe_pct', 'excess_t_stat', 'net_excess_vs_index_pct', 'excess_vs_index_t_stat',
        'cagr_net_pct', 'universe_annualised_pct', 'missing_exits', 'clamped_returns', 'avg_oneway_turnover']

legacy_pkl, fixed_pkl, out = sys.argv[2], sys.argv[3], sys.argv[4]
if os.path.exists(fixed_pkl):
    fixed = pd.read_pickle(fixed_pkl)
else:
    fixed = fb.load_price_panel()
    fixed.to_pickle(fixed_pkl)
legacy = pd.read_pickle(legacy_pkl)
idx = fb.load_index_close()
rows = []
for arm, panel, clamp in (('legacy_c50', legacy, 50.0), ('fixed_c50', fixed, 50.0), ('fixed_c300', fixed, 300.0)):
    fb.RETURN_CLAMP_PCT = clamp
    by_date, exit_by, alive = fb.index_by_date(panel), fb.index_exit_prices(panel), fb.index_last_alive(panel)
    print(f'== {arm}: {panel["symbol"].nunique()} symbols, {len(panel):,} bars', flush=True)
    for f in FACTORS:
        try:
            r = fb.run_backtest(panel, f, 21, 50, 25.0, False, by_date=by_date, exit_by_date=exit_by, last_alive=alive)
            if len(idx):
                r.update(fb.index_benchmark(r['_periods_df'], idx, fb.BUYABLE_INDEX, 21))
        except Exception as e:
            print(arm, f, 'FAILED', repr(e)[:120], flush=True)
            continue
        row = {'arm': arm, 'factor': f, **{k: r.get(k) for k in KEYS}}
        rows.append(row)
        print(arm, f, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items() if k not in ('arm', 'factor')}, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
print('wrote', out)
