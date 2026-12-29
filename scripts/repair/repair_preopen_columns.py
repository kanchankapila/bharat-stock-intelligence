"""AF-20261226-33: put each morning's own pre-open reading on past technical_signals rows.

The 09:10 update never reached the day's rows, and the nightly fill copied an old morning onto them. Every row up to
LAST_BAD_DATE gets that day's reading from preopen_stock_snapshot, or a blank when there is none or it was taken
outside 09:00-09:20 IST. The gap is blank on a split or bonus ex-date (AF-20261223-33).

    python scripts/repair/repair_preopen_columns.py                 # dry-run
    python scripts/repair/repair_preopen_columns.py --apply --dump-path <pg_dump -Fc -t technical_signals file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from preopen_fetcher import _rescaled_on  # noqa: E402

LAST_BAD_DATE = "2026-12-28"
LAST_UTC_STAMP = "2026-08-05"  # fetched_at was UTC until then, IST after


IN_WINDOW = (f"left(fetched_at, 10) = snapshot_date::date::text AND CASE WHEN snapshot_date <= '{LAST_UTC_STAMP}' "
             "THEN substr(fetched_at, 12, 5) BETWEEN '03:30' AND '03:50' "
             "ELSE substr(fetched_at, 12, 5) BETWEEN '09:00' AND '09:20' END")


def plan(conn):
    days = {ok: [str(r[0])[:10] for r in conn.execute(
        f"SELECT DISTINCT snapshot_date FROM preopen_stock_snapshot WHERE snapshot_date <= '{LAST_BAD_DATE}' "
        f"AND {'' if ok else 'NOT '}({IN_WINDOW}) ORDER BY 1").fetchall()] for ok in (True, False)}
    conn.execute("DROP TABLE IF EXISTS preopen_true")
    conn.execute("CREATE TEMP TABLE preopen_true ON COMMIT PRESERVE ROWS AS "
                 "SELECT symbol, snapshot_date::date AS date, iep_gap_pct AS gap, preopen_imbalance AS imbalance, "
                 f"total_traded_volume AS volume FROM preopen_stock_snapshot WHERE snapshot_date <= '{LAST_BAD_DATE}' AND {IN_WINDOW}")
    for day in days[True]:
        for symbol in _rescaled_on(conn, day):
            conn.execute("UPDATE preopen_true SET gap = NULL WHERE symbol = ? AND date = ?", (symbol, day))
    conn.execute("ANALYZE preopen_true")
    rows = (f"SELECT k.symbol, k.date, p.gap, p.imbalance, p.volume FROM technical_signals k "
            f"LEFT JOIN preopen_true p ON p.symbol = k.symbol AND p.date = k.date::date "
            f"WHERE k.date <= '{LAST_BAD_DATE}' AND (k.iep_gap_pct, k.preopen_imbalance, k.preopen_volume) "
            f"IS DISTINCT FROM (p.gap, p.imbalance, p.volume)")
    return ([Op("technical_signals pre-open columns", "update", f"SELECT count(*) FROM ({rows}) f",
                f"UPDATE technical_signals t SET iep_gap_pct = f.gap, preopen_imbalance = f.imbalance, "
                f"preopen_volume = f.volume FROM ({rows}) f WHERE f.symbol = t.symbol AND f.date = t.date")],
            [f"{len(days[True])} days have a reading taken in the window",
             f"{len(days[False])} days have readings taken outside it, which are left out: {', '.join(days[False])}"])


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
