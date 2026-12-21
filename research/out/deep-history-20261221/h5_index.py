"""H5b, rule stated before this run: the H5 statistic on NIFTY 50 (a tradable proxy) over 2011-2020, which no index test has seen. Pass: net of 0.20% > 0 and one-sided t >= 1.65."""
import numpy as np, pandas as pd, yfinance as yf
import sys; TK = sys.argv[1] if len(sys.argv) > 1 else '^NSEI'
x = yf.download(TK, start='2010-06-01', end='2026-12-20', auto_adjust=False, progress=False)
c = x['Close'].squeeze().dropna(); r = c.pct_change() * 100; D = np.array([d.strftime('%Y-%m-%d') for d in r.index]); mon = np.array([d[:7] for d in D])
print(TK, 'sessions', len(D), D[0], D[-1])
last = [i for i in range(len(D) - 1) if mon[i] != mon[i + 1]]
def run(lo, hi):
    out = []
    for k, i in enumerate(last[:-1]):
        nxt = last[k + 1]
        if i < 60 or D[i] < lo or D[i] > hi or i + 3 > nxt: continue
        days = [i, i + 1, i + 2, i + 3]; other = [d for d in range(i + 1, nxt + 1) if d not in days]
        out.append(r.iloc[days].sum() - 4 * r.iloc[other].mean())
    s = pd.Series(out); net = s - .2; t = net.mean() / (net.std() / len(s) ** .5)
    return dict(n=len(s), gross=round(s.mean(), 3), net=round(net.mean(), 3), t=round(t, 2), years_pos=round(float((net.groupby(np.repeat(np.arange(len(s)) // 12, 1)).mean() > 0).mean()), 2))
for lo, hi in (('2011-01', '2020-12-31'), ('2021-01', '2026-12-31'), ('2011-01', '2026-12-31')): print(lo[:4], hi[:4], run(lo, hi))
