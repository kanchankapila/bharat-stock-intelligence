"""Runs a study script unchanged except that NSE's previous close carries the recorded split factor. patched.py <script> [args]"""
import sys,os; p=os.path.abspath(sys.argv[1]); s=open(p,encoding='utf8').read(); n=s.count('FROM nse_universe_history'); assert n
Q=("FROM (SELECT u.date,u.symbol,u.series,u.open,u.high,u.low,u.close,u.turnover_lacs,u.deliv_pct,CASE WHEN abs(ln(nullif(u.open,0)/nullif(u.prev_close*f.factor,0))) < abs(ln(nullif(u.open,0)/nullif(u.prev_close,0))) THEN u.prev_close*f.factor ELSE u.prev_close END AS prev_close "
   "FROM nse_universe_history u LEFT JOIN ohlcv_adjustment_factors f ON f.symbol=u.symbol AND f.ex_date=u.date) nse_universe_history")
s=s.replace('FROM nse_universe_history',Q); sys.argv=sys.argv[1:]; sys.path.insert(0,os.path.dirname(p)); print('patched queries',n); exec(compile(s,p,'exec'),{'__name__':'__main__','__file__':p})
