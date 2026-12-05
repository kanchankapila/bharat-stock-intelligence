"""AF-20261119-15: rewrite stored technical_signals.rsi as Wilder over each symbol's clean daily closes.
Dry run by default; --apply writes a rollback CSV first."""
import csv, os, sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path('d:/Github/bharat-stock-intelligence')
OUT = ROOT / 'research/out/af-20261119-15'
os.environ.update({k: v for k, v in dotenv_values(ROOT / '.env').items() if v is not None})
os.environ['BSI_WRITER_NAME'] = 'rsi_wilder_rewrite'
sys.path.insert(0, str(ROOT / 'src/server'))
from backfill_technical_features import _rsi
from db_compat import connect, executemany_batched, iter_rows

PERIOD = 14


def wilder_series(closes):
    """_rsi(closes[:i + 1]) for every i, in one pass."""
    out = [None] * len(closes)
    gain = loss = 0.0
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        up, down = max(d, 0), max(-d, 0)
        if i <= PERIOD:
            gain += up / PERIOD
            loss += down / PERIOD
        else:
            gain = (gain * (PERIOD - 1) + up) / PERIOD
            loss = (loss * (PERIOD - 1) + down) / PERIOD
        if i >= PERIOD:
            out[i] = 100.0 if loss == 0 else round(100 - 100 / (1 + gain / loss), 2)
    return out


apply = '--apply' in sys.argv
conn = connect()
stored = {}
for r in conn.execute('SELECT symbol, date::text AS d, rsi FROM technical_signals WHERE rsi IS NOT NULL').fetchall():
    stored.setdefault(r['symbol'], {})[r['d']] = r['rsi']

new, checked = {}, 0


def flush(symbol, dates, closes):
    global checked
    series = wilder_series(closes)
    if checked < 25 and len(closes) > 40:
        assert series[-1] == _rsi(closes), (symbol, series[-1], _rsi(closes))
        checked += 1
    want = stored[symbol]
    for d, v in zip(dates, series):
        if d in want and v is not None:
            new[(symbol, d)] = v


current, dates, closes = None, [], []
for symbol, d, close in iter_rows(
        conn, 'SELECT symbol, date::text, close FROM stock_ohlcv WHERE COALESCE(is_suspect,0)=0 ORDER BY symbol, date'):
    if symbol != current:
        if current in stored:
            flush(current, dates, closes)
        current, dates, closes = symbol, [], []
    if close is not None:
        dates.append(d)
        closes.append(float(close))
if current in stored:
    flush(current, dates, closes)

total = sum(len(v) for v in stored.values())
diffs = sorted(abs(v - stored[s][d]) for (s, d), v in new.items())
changed = [(s, d) for (s, d), v in new.items() if abs(v - stored[s][d]) > 0.005]
print(f'stored {total:,} | recomputable {len(new):,} | left as is (no clean bar or under 15 bars) {total - len(new):,}')
print(f'differ from stored by >0.005: {len(changed):,} | abs diff p50 {diffs[len(diffs) // 2]:.2f} '
      f'p90 {diffs[int(len(diffs) * .9)]:.2f} | parity with _rsi checked on {checked} symbols')

if apply:
    path = OUT / 'technical_signals_rsi_pre_rewrite.csv'
    if path.exists():
        sys.exit(f'{path} exists: refusing to overwrite a rollback file')
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'rsi'])
        w.writerows((s, d, stored[s][d]) for s, d in changed)
    print(f'rollback {path.stat().st_size:,} bytes')
    for i in range(0, len(changed), 5000):
        executemany_batched(conn, 'UPDATE technical_signals SET rsi = ? WHERE symbol = ? AND date = ?',
                            [(new[k], k[0], k[1]) for k in changed[i:i + 5000]])
        conn.commit()
    after = {(r['symbol'], r['d']): r['rsi'] for r in
             conn.execute('SELECT symbol, date::text AS d, rsi FROM technical_signals WHERE rsi IS NOT NULL').fetchall()}
    off = sum(1 for k, v in new.items() if abs(after.get(k, -999) - v) > 0.005)
    print(f'read back: {len(new) - off:,} of {len(new):,} recomputable rows hold the Wilder value')
conn.close()
