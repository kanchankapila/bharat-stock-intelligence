# Attribution only: same harness, in-memory overrides of clamp and liquidity floor. No repo edits.
import sys, io, contextlib
sys.path.insert(0, sys.argv[1])
import factor_backtest as fb
F=['momentum_12_1','momentum_12_1_sn','value_book_to_price','fs_rev_growth','fs_vwap_dist_pct','delivery_trend','delivery_pct','insider_net']
idx=fb.load_index_close()
floor=float(sys.argv[2])
p=fb.load_price_panel(fb.DEFAULT_START,None,floor,True)
bd,ex,la=fb.index_by_date(p),fb.index_exit_prices(p),fb.index_last_alive(p)
for clamp in (300.0,50.0):
    fb.RETURN_CLAMP_PCT=clamp
    for f in F:
        r=fb.run_backtest(p,f,21,50,25.0,False,by_date=bd,missing_exit_pct=fb.MISSING_EXIT_PCT,exit_by_date=ex,last_alive=la,exit_rank=None)
        r.update(fb.index_benchmark(r['_periods_df'],idx,fb.BUYABLE_INDEX,21))
        print(f"RES floor={floor/1e7:g}cr clamp={clamp:g} {f}: per={r['periods']} ex={r['net_excess_vs_universe_pct']:+.3f} t={r['excess_t_stat']:+.2f} vsN500={r['net_excess_vs_index_pct']:+.3f} t={r['excess_vs_index_t_stat']:+.2f} yrs={r['years_positive']} clamps={r['clamped_returns']} sane={r['benchmark_sane']} DD={r['max_drawdown_pct']}",flush=True)
