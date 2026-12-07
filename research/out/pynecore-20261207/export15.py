"""Export 15-minute bars for the study universe (backend-python/venv, read-only, one bounded query per symbol).

    python export15.py <bars.pkl> <out15.pkl> [SYMBOL ...]
"""
import os
import pickle
import sys
import time
from pathlib import Path

os.environ["PGOPTIONS"] = "-c statement_timeout=30000 -c default_transaction_read_only=on"
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
from db_compat import read_df  # noqa: E402

bars_path, out = sys.argv[1], sys.argv[2]
with open(bars_path, "rb") as f:
    symbols = sys.argv[3:] or list(pickle.load(f))

assert read_df("SELECT current_setting('statement_timeout') AS t")["t"][0] == "30s", "server timeout not applied"

data = {}
for s in symbols:
    quoted = "'" + s.replace("'", "''") + "'"
    df = read_df(f"""
        SELECT (extract(epoch FROM datetime) * 1000)::bigint AS ts, open, high, low, close, volume
        FROM intraday_ohlcv
        WHERE symbol = {quoted} AND interval = '15m'
          AND datetime >= '2025-01-01' AND datetime < '2026-12-08'
          AND open > 0 AND high > 0 AND low > 0 AND close > 0
        ORDER BY datetime
    """)
    data[s] = [(int(r.ts), float(r.open), float(r.high), float(r.low), float(r.close), float(r.volume or 0))
               for r in df.itertuples(index=False)]
    time.sleep(0.2)

with open(out, "wb") as f:
    pickle.dump(data, f)
print(f"symbols {len(data)} with_bars {sum(1 for v in data.values() if v)} rows {sum(map(len, data.values()))}")
