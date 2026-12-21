"""Proves closed_at_high_shadow.build_frame reproduces the study's counts (AF-20261217-12). Read-only.

Expected (rule_robustness.py): Rs 25 cr+ 1,206 trades on 586 event-days; Rs 5 cr+ 2,780 on 904.
Run from the repo root: backend-python/venv/Scripts/python.exe research/out/af-20261217-12/replicate.py
"""
import sys

sys.path.insert(0, "src/server")
import pandas as pd  # noqa: E402
import closed_at_high_shadow as cah  # noqa: E402
from db_compat import connect, iter_rows  # noqa: E402

# The study's data ended 2026-12-16; later sessions would price more exits.
WHERE = ("series = 'EQ' AND date BETWEEN '2021-01-01' AND '2026-12-16' "
         "AND prev_close > 0 AND open > 0 AND close > 0")
COLS = ["symbol", "date", "prev_close", "open", "high", "low", "close", "turnover_lacs"]
BATCH = 300  # symbols per read: the whole history at once did not fit in this host's free memory

con = connect()
sessions = pd.DatetimeIndex(sorted(pd.Timestamp(r[0]) for r in con.execute(
    f"SELECT date::text FROM nse_universe_history WHERE {WHERE} GROUP BY date HAVING count(DISTINCT symbol) >= ?",
    (cah.PROTOCOL["session_min_rows"],)).fetchall()))
symbols = [r[0] for r in con.execute(
    f"SELECT symbol FROM nse_universe_history WHERE {WHERE} GROUP BY symbol ORDER BY symbol").fetchall()]
parts = []
for i in range(0, len(symbols), BATCH):
    chunk = symbols[i:i + BATCH]
    bh = pd.DataFrame(list(iter_rows(
        con, f"SELECT symbol, date::text, prev_close, open, high, low, close, turnover_lacs FROM nse_universe_history "
             f"WHERE {WHERE} AND symbol >= ? AND symbol <= ?", (chunk[0], chunk[-1]))), columns=COLS)
    bh["date"] = pd.to_datetime(bh["date"])
    f = cah.build_frame(bh.drop_duplicates(["symbol", "date"]), sessions=sessions)
    parts.append(f[f.event & f.d1_ok & (f.gap1 < cah.PROTOCOL["entry"]["max_gap"]) & f.oo.notna()])
con.close()
t = pd.concat(parts)
print(f"sessions={len(sessions)} symbols={len(symbols)} batches={len(parts)}")
got = {"25": (int(t.tier25.sum()), int(t[t.tier25].date.nunique())), "5": (len(t), int(t.date.nunique()))}
want = {"25": (1206, 586), "5": (2780, 904)}
print("got", got, "want", want)
sys.exit(0 if got == want else 1)
