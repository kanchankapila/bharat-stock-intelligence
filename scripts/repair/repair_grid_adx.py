"""AF-20261227-10: rewrite technical_signals.adx where the nightly grid stored one unsmoothed 14-bar DX.

GRID and BACKFILL rows up to LAST_BAD_DATE are recomputed with the grid's own `_adx` (Wilder) on the bars it would have
read that night: 320 calendar days to the row's date, suspect bars left out. A row whose own session has no usable bar,
or too few before it, keeps its value and is counted. Rows the scanner wrote were always Wilder and are not touched.

    python scripts/repair/repair_grid_adx.py                 # dry-run
    python scripts/repair/repair_grid_adx.py --apply --dump-path <pg_dump -Fc -t technical_signals file>
"""
from __future__ import annotations

import os
import sys
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from backfill_technical_features import _adx  # noqa: E402

LAST_BAD_DATE = "2026-12-24"
WINDOW_DAYS = 320
TARGET = f"t.signal_type IN ('GRID', 'BACKFILL') AND t.date <= '{LAST_BAD_DATE}'"


def plan(conn):
    rows = [(r[0], str(r[1])[:10]) for r in conn.execute(
        f"SELECT t.symbol, t.date FROM technical_signals t WHERE {TARGET}").fetchall()]
    if not rows:
        return [], ["no grid rows"]
    day = lambda d, n: (date.fromisoformat(d) - timedelta(days=n)).isoformat()  # noqa: E731
    bars, dates = defaultdict(list), defaultdict(list)
    for s, d, h, l, c in conn.execute(
            "SELECT symbol, date, high, low, close FROM stock_ohlcv WHERE date >= ? AND date <= ? "
            "AND COALESCE(is_suspect, 0) = 0 ORDER BY symbol, date",
            (day(min(d for _, d in rows), WINDOW_DAYS), LAST_BAD_DATE)).fetchall():
        dates[s].append(str(d)[:10])
        bars[s].append({"high": h, "low": l, "close": c})
    fixed = []
    for s, d in rows:
        i = bisect_left(dates[s], d)
        if i < len(dates[s]) and dates[s][i] == d:
            value = _adx(bars[s][bisect_left(dates[s], day(d, WINDOW_DAYS)):i + 1])
            if value is not None:
                fixed.append((s, d, value))
    conn.execute("DROP TABLE IF EXISTS grid_adx_fix")
    conn.execute("CREATE TEMP TABLE grid_adx_fix (symbol text, date date, adx double precision) ON COMMIT PRESERVE ROWS")
    conn.executemany("INSERT INTO grid_adx_fix VALUES (?, ?, ?)", fixed)
    conn.execute("ANALYZE grid_adx_fix")
    where = f"f.symbol = t.symbol AND f.date = t.date::date AND {TARGET} AND t.adx IS DISTINCT FROM f.adx"
    share = conn.execute(
        f"SELECT avg((t.adx > 25)::int), avg((f.adx > 25)::int) FROM technical_signals t, grid_adx_fix f "
        f"WHERE f.symbol = t.symbol AND f.date = t.date::date AND {TARGET}").fetchall()[0]
    return ([Op("technical_signals.adx", "update", f"SELECT count(*) FROM technical_signals t, grid_adx_fix f WHERE {where}",
                f"UPDATE technical_signals t SET adx = f.adx FROM grid_adx_fix f WHERE {where}")],
            [f"{len(rows)} grid rows, {len(rows) - len(fixed)} keep their value (no bar that day, or too few before it)",
             f"share above 25: {float(share[0] or 0):.3f} stored, {float(share[1] or 0):.3f} corrected"])


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
