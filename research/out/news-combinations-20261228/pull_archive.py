"""Margin funding (every fifth session) and short selling (daily) from NSE's archive into a local cache, not the database. Usage: pull_archive.py <cache>"""
import sys, os, json, datetime as dt; sys.path.insert(0, 'src/server')
from nse_filings_common import NseClient, NseFetchError
C = sys.argv[1]; M, Z = C + '/mtf', C + '/short'; [os.makedirs(x, exist_ok=True) for x in (M, Z)]
days = json.load(open(C + '/meta.json'))['days'] if os.path.exists(C + '/meta.json') and 'days' in json.load(open(C + '/meta.json')) else None
if not days:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/w'); from panel import load; days = list(load(C).days)
days = [d for d in days if d < '2026-12-26']; cl = NseClient(1400, min_interval=1.0, max_attempts=2); miss = 0
def grab(url, f, dec):
    global miss
    if os.path.exists(f): return
    try: b = cl._get(url, dec)
    except NseFetchError as e:
        if '404' in str(e): miss += 1; return
        raise
    open(f + '.tmp', 'wb').write(b); os.replace(f + '.tmp', f)
for i, d in enumerate(days):
    if i % 5 == 0 and d >= '2022-02-01': x = dt.date.fromisoformat(d); grab(f'https://nsearchives.nseindia.com/content/equities/mrg_trading_{x:%d%m%y}.zip', f'{M}/{d}.zip', lambda r: r.content)
print('margin files', len(os.listdir(M)), 'missing', miss, flush=True)
for d in days:
    if d >= '2024-09-01': x = dt.date.fromisoformat(d); grab(f'https://nsearchives.nseindia.com/archives/equities/shortSelling/shortselling_{x:%d%m%Y}.csv', f'{Z}/{d}.csv', lambda r: r.content)
print('short files', len(os.listdir(Z)), 'missing', miss, 'requests', cl.requests_made)
