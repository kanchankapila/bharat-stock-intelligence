"""Read-only pull of filings, 15-minute bars and daily prices into a cache dir. Usage: extract.py <cache_dir>"""
import sys, os, json, time
import pandas as pd, psycopg2
from dotenv import dotenv_values
C = sys.argv[1]; os.makedirs(C, exist_ok=True)
con = psycopg2.connect(dotenv_values('.env')['POSTGRES_URL']); con.set_session(readonly=True)
con.cursor().execute("SET statement_timeout='170s'; SET TIME ZONE 'UTC'")
def q(s): 
    t=time.time(); d=pd.read_sql(s,con); print(len(d), round(time.time()-t,1),'s', flush=True); return d
n=q("SELECT id, summary, symbols_json, sentiment, impact, published_at FROM news_sentiment_items WHERE source='NSE Announcements' AND published_at>='2026-08-12' AND published_at<'2026-12-25'")
n['published_at']=n.published_at.map(lambda x:x.isoformat()); n.to_json(C+'/news.json',orient='records')
d=q("SELECT symbol,date::text AS date,open,high,low,close,volume,is_suspect,adjustment_basis FROM stock_ohlcv WHERE date>='2026-05-15' AND date<'2026-12-25'"); d.to_pickle(C+'/daily.pkl')
d['date']=pd.to_datetime(d.date); d=d.sort_values(['symbol','date'])
d['adt']=(d.close*d.volume).groupby(d.symbol).transform(lambda x:x.rolling(20,min_periods=15).median())
syms=d.loc[(d.date>='2026-08-01')&(d.adt>=5e7),'symbol'].unique().tolist(); print('symbols ever liquid',len(syms))
b=pd.read_sql("SELECT symbol,datetime,open,high,low,close,volume FROM intraday_ohlcv WHERE interval='15m' AND datetime>='2026-07-01' AND datetime<'2026-12-25' AND symbol=ANY(%s)",con,params=(syms,))
print('bars',len(b)); b.to_pickle(C+'/bars.pkl')
a=q("SELECT symbol,ex_date::text AS ex_date,action_type FROM corporate_actions WHERE ex_date>='2026-07-01'"); a.to_pickle(C+'/ca.pkl')
r=q("SELECT symbol,computed_at::text AS computed_at,conviction_level,classification,generated_at::text AS generated_at FROM unified_recommendations WHERE computed_at::text>='2026-08-01' AND classification ILIKE '%buy%'"); r.to_pickle(C+'/recs.pkl')
v=q("SELECT symbol,trade_date::text AS d FROM intraday_day_check WHERE status='bad'"); v.to_pickle(C+'/bad.pkl')
m=q("SELECT source,published_at,symbols_json FROM news_sentiment_items WHERE published_at>='2026-08-12' AND published_at<'2026-12-25' AND symbols_json LIKE '[\"%' AND source NOT IN ('NSE Announcements','BSE Announcements','NSE Financial Results')"); m.to_pickle(C+'/media.pkl')
