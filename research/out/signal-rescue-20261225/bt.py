import sys, os; sys.path.insert(0, r"D:/Github/bharat-stock-intelligence/src/server")
import pandas as pd, factor_backtest as B
px=B.load_price_panel("2026-06-15",None,5e7,True)
h=pd.read_csv(os.path.dirname(os.path.abspath(__file__))+"/hist.csv",low_memory=False)
out=[]
for s in ["unified_score","confluence_score","technical_score"]:
    q=B._merge_external_scores(px,h[["symbol","generated_at",s]].rename(columns={"generated_at":"_score_ts",s:"external_score"}))
    a=(B.index_by_date(q),B.index_exit_prices(q),B.index_last_alive(q))
    for reb in (1,5):
      for bps in (15,25):
        try:
            r=B.run_backtest(q,"external_score",reb,50,bps,False,by_date=a[0],exit_by_date=a[1],last_alive=a[2]); out.append({"score":s,"rebalance":reb,"bps_side":bps,**{k:v for k,v in r.items() if k in("n_periods","periods","net_excess_vs_universe_pct","excess_t_stat","net_per_period_pct","gross_per_period_pct","avg_oneway_turnover","smallest_provable_edge_pct","universe_per_period_pct")}})
        except Exception as e: out.append({"score":s,"rebalance":reb,"bps_side":bps,"err":str(e)[:120]})
print(pd.DataFrame(out).to_string(index=False))
