"""AF-20261208-13: replace the made-up put-call ratios stored on technical_signals.

pcr_oi and pcr_vol had a column DEFAULT of 1.0, so every row whose writer had no ratio stored "put OI equals call OI".
A 1.0 in pcr_oi becomes the stock's own ratio for that session from stock_options_oi (nearest expiry, the rule
backfill_technical_features.fill_same_day_pcr uses), or NULL when there is none. A 1.0 in pcr_vol becomes NULL: no
table holds a real one. A chain captured from the next session's 09:00 pre-open onwards is not used (AF-20261223-42).

Left alone: every other stored ratio, including the ones the scan carried over from the previous session, and the
copies in feature_store.

    python scripts/repair/repair_default_pcr.py                 # dry-run
    python scripts/repair/repair_default_pcr.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

REAL = """(SELECT DISTINCT ON (o.symbol, o.date) o.symbol, o.date, o.pcr
    FROM stock_options_oi o
    JOIN (SELECT d, lead(d) OVER (ORDER BY d) AS nd FROM
          (SELECT DISTINCT date::date AS d FROM stock_ohlcv WHERE date >= '2026-05-01') z) s ON s.d = o.date
    WHERE o.pcr > 0 AND (s.nd IS NULL OR o.fetched_at AT TIME ZONE 'Asia/Kolkata' < s.nd + interval '9 hours')
    ORDER BY o.symbol, o.date, o.expiry) r"""
MATCH = "r.symbol = ts.symbol AND r.date = ts.date"
VOL = "pcr_vol = CASE WHEN ts.pcr_vol = 1 THEN NULL ELSE ts.pcr_vol END"
NO_REAL = f"ts.pcr_oi = 1 AND NOT EXISTS (SELECT 1 FROM {REAL} WHERE {MATCH})"


def plan(conn):
    return [
        # pcr_oi = 1 with a real ratio of exactly 1 stays 1; only its pcr_vol default goes.
        Op("made-up ratio, real one stored", "update",
           f"SELECT count(*) FROM technical_signals ts, {REAL} WHERE {MATCH} AND ts.pcr_oi = 1 AND (r.pcr <> 1 OR ts.pcr_vol = 1)",
           f"UPDATE technical_signals ts SET pcr_oi = r.pcr, {VOL} FROM {REAL} WHERE {MATCH} AND ts.pcr_oi = 1 "
           "AND (r.pcr <> 1 OR ts.pcr_vol = 1)"),
        Op("made-up ratio, no real one", "blank",
           f"SELECT count(*) FROM technical_signals ts WHERE {NO_REAL}",
           f"UPDATE technical_signals ts SET pcr_oi = NULL, {VOL} WHERE {NO_REAL}"),
        Op("made-up volume ratio only", "blank",
           "SELECT count(*) FROM technical_signals ts WHERE ts.pcr_vol = 1 AND ts.pcr_oi IS DISTINCT FROM 1",
           "UPDATE technical_signals ts SET pcr_vol = NULL WHERE ts.pcr_vol = 1"),
    ], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
