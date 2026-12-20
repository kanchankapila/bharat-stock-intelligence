"""Fetch NSE's daily equity files for 2010-10-01..2021-01-31, one a second, resumable. Stops after 8 refusals in a row."""
import datetime as dt, pathlib, sys, time
import requests
sys.path.insert(0, 'src/server')
from nse_symbol_isin_fetcher import HEADERS, LEGACY, PACE_SECONDS
OUT = pathlib.Path(sys.argv[1]); s = requests.Session(); d, end = dt.date(2010, 10, 1), dt.date(2021, 1, 31); got = missing = refused = 0
while d <= end:
    f, gone = OUT / f'{d}.zip', OUT / f'{d}.none'
    if d.weekday() < 5 and not f.exists() and not gone.exists():
        time.sleep(PACE_SECONDS)
        try: r = s.get(LEGACY.format(y=d.year, mon=d.strftime('%b').upper(), d=d.strftime('%d%b%Y').upper()), headers=HEADERS, timeout=30)
        except requests.RequestException as e: r = None; print(d, type(e).__name__, flush=True)
        if r is not None and r.status_code == 200 and r.content[:2] == b'PK': f.write_bytes(r.content); got += 1; refused = 0
        elif r is not None and r.status_code == 404: gone.touch(); missing += 1; refused = 0
        else:
            refused += 1; print(d, 'refused', getattr(r, 'status_code', None), flush=True); time.sleep(10)
            if refused >= 8: sys.exit('stopped: the site is refusing requests')
        if (got + missing) % 250 == 0 and got: print(d, 'files', got, 'no session', missing, flush=True)
    d += dt.timedelta(days=1)
print('done', got, missing)
