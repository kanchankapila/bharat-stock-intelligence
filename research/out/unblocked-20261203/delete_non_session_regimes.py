"""AF-20261203-13: delete market_regimes rows dated on days with no NIFTY50 session.
Dry run by default; --apply deletes. Rollback copy written first: non_session_regimes_rollback.csv."""
import csv
import os
import sys

sys.path.insert(0, os.path.join("src", "server"))
from db_compat import connect  # noqa: E402

PRED = ("NOT EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = 'NIFTY50' AND o.date = m.date)")
con = connect()
rows = con.execute(f"SELECT m.date::text AS date, m.regime, m.regime_prob, m.hmm_state, m.backfilled, m.computed_at::text AS computed_at, "
                   f"m.viterbi_path_json, m.features_json FROM market_regimes m WHERE {PRED} ORDER BY m.date").fetchall()
rows = [dict(r) for r in rows]
print(f"{len(rows)} rows: " + ", ".join(f"{r['date']} {r['regime']}{' (bf)' if r['backfilled'] else ''}" for r in rows))
assert len(rows) == 12, "expected the 12 rows measured on 2026-12-03"
out = os.path.join(os.path.dirname(__file__), "non_session_regimes_rollback.csv")
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"rollback copy: {out}")
if "--apply" in sys.argv:
    dates = [r["date"] for r in rows]
    assert all(len(d) == 10 and d[4] == "-" and d[7] == "-" for d in dates)
    lit = ", ".join(f"DATE '{d}'" for d in dates)
    n = con.execute(f"DELETE FROM market_regimes m WHERE {PRED} AND m.date IN ({lit})").rowcount
    con.commit()
    print(f"deleted {n}")
