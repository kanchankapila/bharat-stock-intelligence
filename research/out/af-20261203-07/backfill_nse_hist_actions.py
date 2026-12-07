"""AF-20261203-07: load NSE's historical structural corporate actions (2021-01..2026-09) into
corporate_actions, so ohlcv_adjust.promote_declared_seams can see demergers that predate the live
NSE_BULK feed (it starts 2026-09). Same action_type mapping as mc_corporate_calendar_fetcher's live
NSE writer (BONUS / SPLIT / else OTHER); source NSE_HIST; never overwrites a row.

    backend-python/venv/Scripts/python.exe research/out/af-20261203-07/backfill_nse_hist_actions.py          # dry-run
    ... --apply
"""
import os
import sys

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
from db_compat import connect  # noqa: E402

KEEP = r"demerger|rights|reduction|scheme|consolidation|amalgamation|split|sub-division|bonus"
a = pd.read_csv(os.path.join(os.path.dirname(__file__), "nse_nondividend_actions_2021_2026q3.csv"))
a = a[a.subject.str.lower().str.contains(KEEP, na=False)].copy()
a["ex"] = pd.to_datetime(a.ex_date, format="%d-%b-%Y", errors="coerce").dt.date
a = a.dropna(subset=["ex", "symbol"])
low = a.subject.str.lower()
a["action_type"] = "OTHER"
a.loc[low.str.contains("split|sub-division"), "action_type"] = "SPLIT"
a.loc[low.str.contains("bonus"), "action_type"] = "BONUS"
a = a.drop_duplicates(["symbol", "ex", "action_type"])

conn = connect()
have = {(s, str(d)[:10], t) for s, d, t in conn.execute(
    "SELECT symbol, ex_date, action_type FROM corporate_actions WHERE ex_date BETWEEN '2021-01-01' AND '2026-10-01'").fetchall()}
new = a[[(s, str(d), t) not in have for s, d, t in zip(a.symbol, a.ex, a.action_type)]]
print(f"candidates {len(a)}, already present {len(a) - len(new)}, to insert {len(new)}: {new.action_type.value_counts().to_dict()}")
if "--apply" in sys.argv:
    for r in new.itertuples():
        conn.execute("INSERT INTO corporate_actions (symbol, ex_date, action_type, amount, ratio, source, ingested_at) "
                     "VALUES (?, ?, ?, NULL, NULL, 'NSE_HIST', NOW()) ON CONFLICT (symbol, ex_date, action_type) DO NOTHING",
                     (r.symbol, r.ex.isoformat(), r.action_type))
    conn.commit()
    print("inserted; read back:", conn.execute("SELECT count(*) FROM corporate_actions WHERE source = 'NSE_HIST'").fetchone()[0])
else:
    print("DRY-RUN: nothing written")
