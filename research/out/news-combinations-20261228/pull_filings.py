"""Weekly pull of NSE's announcement archive into a local cache (not the database). Resumes. Usage: pull_filings.py <cache> [first] [last]"""
import sys, os, json, gzip, datetime as dt; sys.path.insert(0, 'src/server')
from nse_filings_common import NseClient
C = sys.argv[1] + '/filings'; os.makedirs(C, exist_ok=True); a = dt.date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else '2021-01-01'); z = dt.date.fromisoformat(sys.argv[3] if len(sys.argv) > 3 else '2026-12-24')
cl = NseClient(400, min_interval=1.5); K = ('seq_id', 'symbol', 'desc', 'attchmntText', 'exchdisstime', 'an_dt'); n = 0
while a <= z:
    b = min(a + dt.timedelta(6), z); f = f'{C}/{a}.json.gz'
    if not os.path.exists(f):
        r = cl.get_json(f'https://www.nseindia.com/api/corporate-announcements?index=equities&from_date={a:%d-%m-%Y}&to_date={b:%d-%m-%Y}'); r = r if isinstance(r, list) else r['data']
        with gzip.open(f + '.tmp', 'wt', encoding='utf8') as h: json.dump([{k: (x.get(k) or '')[:400] for k in K} for x in r], h)
        os.replace(f + '.tmp', f); n += 1
        if n % 25 == 0: print(a, len(r), flush=True)
    a = b + dt.timedelta(1)
print('done', n, 'requests', cl.requests_made)
