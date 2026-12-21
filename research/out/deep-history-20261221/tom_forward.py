"""Forward shadow of docs/audits/2026-12-21-turn-of-month-forward-preregistration.md. Read-only. Usage: tom_forward.py"""
import numpy as np, pandas as pd, yfinance as yf
from scipy import stats
def windows(tk):
    c = yf.download(tk, start='2010-06-01', auto_adjust=False, progress=False)['Close'].squeeze().dropna(); r = c.pct_change() * 100
    D = np.array([d.strftime('%Y-%m-%d') for d in r.index]); mon = np.array([d[:7] for d in D]); last = [i for i in range(len(D) - 1) if mon[i] != mon[i + 1]]; out = []
    for k, i in enumerate(last[:-1]):
        nxt = last[k + 1] if k + 1 < len(last) else None
        if nxt is None or i < 60 or i + 3 > nxt: continue
        days = [i, i + 1, i + 2, i + 3]; other = [d for d in range(i + 1, nxt + 1) if d not in days]
        out.append((D[i], r.iloc[days].sum() - 4 * r.iloc[other].mean() - .2))
    return pd.Series(dict(out))
def read(s, name):
    s = s.dropna(); t = s.mean() / (s.std() / len(s) ** .5) if len(s) > 2 else np.nan
    print(f'{name}: windows {len(s)} mean net {s.mean():+.3f}% t {t:.2f}' + (f' one-sided p {stats.t.sf(t, len(s) - 1):.3f}' if len(s) > 2 else ''))
n50, nf = windows('^NSMIDCP'), windows('^NSEI')
read(n50[(n50.index >= '2011-01') & (n50.index <= '2020-12-31')], 'Next 50 backtest check 2011-2020 (expect +0.50, t ~1.98)')
fw = n50[n50.index >= '2026-12-01']; read(fw, 'Next 50 FORWARD (primary)'); read(nf[nf.index >= '2026-12-01'], 'NIFTY 50 forward (context only)')
print('forward windows:', {k: round(v, 2) for k, v in fw.items()}); print('verdict due at 24 windows; have', len(fw))
