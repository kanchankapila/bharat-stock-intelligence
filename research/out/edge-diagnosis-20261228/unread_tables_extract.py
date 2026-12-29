"""Rebuilds the extract research/out/unread-tables-20261225/run.py reads. raw = NSE's previous close as stored, fix = with the recorded split factor. Read-only."""
import sys, shutil; sys.path.insert(0,'src/server'); from db_compat import read_df
O=sys.argv[1]
Q=dict(
 pit="SELECT symbol, person_category, acq_mode, transaction_type, sec_type, sec_acq, sec_val, (dissemination_ts AT TIME ZONE 'Asia/Kolkata')::text AS diss_ist FROM nse_pit_disclosures WHERE dissemination_ts IS NOT NULL",
 shareholding="SELECT symbol, quarter_end::text, promoter_pct, (broadcast_ts AT TIME ZONE 'Asia/Kolkata')::text AS bc_ist FROM nse_shareholding_history",
 cashflow="SELECT symbol, year_ending, cfo FROM et_cashflow_history",
 quarters="SELECT symbol, period_end::text, statement_type, net_income, revenue FROM dalalos_financial_trends_history",
 sectors="SELECT symbol, sector FROM nse_stocks")
for n,q in Q.items():
    d=read_df(q); d.to_csv(f'{O}/raw/{n}.csv.gz',index=False,compression={'method':'gzip','compresslevel':1}); shutil.copy(f'{O}/raw/{n}.csv.gz',f'{O}/fix/{n}.csv.gz'); print(n,len(d))
p=read_df("SELECT u.date::text AS date,u.symbol,u.prev_close,u.open,u.close,u.turnover_lacs,f.factor FROM nse_universe_history u LEFT JOIN ohlcv_adjustment_factors f ON f.symbol=u.symbol AND f.ex_date=u.date WHERE u.series='EQ' AND u.date BETWEEN '2021-01-01' AND '2026-12-24'")
import numpy as np
p[['date','symbol','prev_close','open','close','turnover_lacs']].to_csv(f'{O}/raw/prices.csv.gz',index=False,compression={'method':'gzip','compresslevel':1})
f=p.factor.astype(float); o=p.open.astype(float); c=p.prev_close.astype(float); ok=f.notna()&(f>0)&(o>0)&(c>0)
near=ok&(np.abs(np.log((o/(c*f)).where(ok)))<np.abs(np.log((o/c).where(ok)))); p['prev_close']=np.where(near,c*f,c); print('prices',len(p),'corrected',int(near.sum()))
p[['date','symbol','prev_close','open','close','turnover_lacs']].to_csv(f'{O}/fix/prices.csv.gz',index=False,compression={'method':'gzip','compresslevel':1})
