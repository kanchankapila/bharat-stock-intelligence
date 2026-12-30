"""Raw NSE daily prices 2010-10 to date with high and low. prices.py <out.pkl> (run from the repo root)"""
import glob, io, os, sys, zipfile
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, 'src/server')
ARCH = 'C:/Users/amitk/nse-bhav-archive'
def one(f):
    z = zipfile.ZipFile(f); t = pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))); t.columns = t.columns.str.strip()
    t = t[t.SERIES.str.strip() == 'EQ']; g = lambda c: t[c].astype('float32')
    return pd.DataFrame({'date': os.path.basename(f)[:10], 'symbol': t.SYMBOL.str.strip(), 'isin': t.ISIN.str.strip() if 'ISIN' in t else None, 'pc': g('PREVCLOSE'),
                         'open': g('OPEN'), 'high': g('HIGH'), 'low': g('LOW'), 'close': g('CLOSE'), 'val': g('TOTTRDVAL')})
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex: a = pd.concat(ex.map(one, sorted(glob.glob(ARCH + '/20[12]*.zip')), chunksize=40), ignore_index=True)
    a = a[a.date <= '2020-12-31']
    from db_compat import read_df
    parts = [read_df("SELECT date::text AS date, symbol, prev_close AS pc, open, high, low, close, turnover_lacs*1e5 AS val FROM nse_universe_history "
                     f"WHERE series='EQ' AND prev_close>0 AND open>0 AND close>0 AND date >= '{y}-01-01' AND date < '{y+1}-01-01'") for y in range(2021, 2027)]
    px = pd.concat([a] + parts, ignore_index=True); px = px.astype({c: 'float32' for c in ('pc', 'open', 'high', 'low', 'close', 'val')})
    px.to_pickle(sys.argv[1]); print(len(px), px.date.min(), px.date.max(), px.date.nunique(), px.symbol.nunique())
