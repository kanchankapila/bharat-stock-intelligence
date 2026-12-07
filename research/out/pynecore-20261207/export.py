"""Export daily bars for the study universe to a pickle (run with backend-python/venv, read-only).

    python export.py <out.pkl> [N]

Universe: top N symbols by median traded value in 2021, i.e. chosen before both test windows.
"""
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
from db_compat import read_df  # noqa: E402

out, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200

top = read_df(f"""
    SELECT symbol FROM stock_ohlcv
    WHERE date BETWEEN '2021-01-01' AND '2021-12-31' AND COALESCE(is_suspect, 0) = 0
      AND symbol IN (SELECT symbol FROM nse_stocks)
    GROUP BY symbol HAVING count(*) >= 200
    ORDER BY percentile_cont(0.5) WITHIN GROUP (ORDER BY close * volume) DESC
    LIMIT {n}
""")["symbol"].tolist()

quoted = ",".join("'" + s.replace("'", "''") + "'" for s in top)
df = read_df(f"""
    SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv
    WHERE symbol IN ({quoted}) AND COALESCE(is_suspect, 0) = 0
      AND open > 0 AND high > 0 AND low > 0 AND close > 0
    ORDER BY symbol, date
""")

bars = {}
for r in df.itertuples(index=False):
    d = datetime.fromisoformat(str(r.date)[:10])
    ts = int(d.replace(hour=3, minute=45, tzinfo=timezone.utc).timestamp() * 1000)  # 09:15 IST
    bars.setdefault(r.symbol, []).append(
        (ts, float(r.open), float(r.high), float(r.low), float(r.close), float(r.volume or 0)))

bars.pop("TMPV", None)  # unadjusted stretch 2025-06-02..2025-10-13


def spike(a, b, c):
    """b jumps over 25% from a, and c is back near a: a bad print, not a trade."""
    return abs(b / a - 1) > 0.25 and abs(c / a - 1) < 0.08


dropped = []
for s, v in bars.items():
    bad = {i for i in range(1, len(v) - 1) if spike(v[i - 1][4], v[i][4], v[i + 1][4])}
    dropped += [(s, datetime.fromtimestamp(v[i][0] / 1000).date().isoformat()) for i in sorted(bad)]
    bars[s] = [row for i, row in enumerate(v) if i not in bad]

with open(out, "wb") as f:
    pickle.dump(bars, f)

jumps = {s: sum(1 for a, b in zip(v, v[1:]) if abs(b[4] / a[4] - 1) > 0.35) for s, v in bars.items()}
print(f"symbols {len(bars)} bars {sum(map(len, bars.values()))} first {str(df['date'].min())[:10]} last {str(df['date'].max())[:10]}")
print("dropped spike bars:", dropped)
print("remaining >35% one-day close moves:", {s: k for s, k in jumps.items() if k})
