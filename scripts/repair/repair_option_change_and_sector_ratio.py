"""AF-20261231-12: recalculate the option open-interest change and the sector put-call ratio.

technical_signals.oi_net_change_pct compared two different contracts on every expiry roll, spanned missed sessions, and was
copied forward by densify_feature_matrix.py. sector_fo_sentiment was summed before most stocks' option rows had arrived.

oi_net_change_pct becomes the rule of oi_delta_features.compute_oi_delta (same expiry, one session apart) and is blank
everywhere else. sector_fo_sentiment is summed again for each session. An option row counts only when it was stored between
15:30 IST on its session and 09:00 IST on the next one, and is not a repeat of the session before. A sector with no such row
on a session loses its stored ratio. Rows on closed days are left alone. The option step has always stamped true UTC time;
only pcr_fetcher.py stamped 5h30m late (before 2026-12-10), and that step overwrote its times.

Run it only after the densify_feature_matrix.py that no longer carries oi_net_change_pct is live: the old one refills
every blank each night.

    python scripts/repair/repair_option_change_and_sector_ratio.py                 # dry-run
    python scripts/repair/repair_option_change_and_sector_ratio.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

PREPARE = [
    "DROP TABLE IF EXISTS pg_temp.oi_sessions, pg_temp.oi_in_time, pg_temp.oi_change, pg_temp.oi_sector",
    """CREATE TEMP TABLE oi_sessions AS
       SELECT d, lag(d) OVER (ORDER BY d) AS prev, lead(d) OVER (ORDER BY d) AS next FROM (
           SELECT DISTINCT date::date AS d FROM stock_ohlcv
           WHERE date >= '2026-05-01' AND COALESCE(is_suspect, 0) = 0 AND EXTRACT(ISODOW FROM date) < 6) z""",
    """CREATE TEMP TABLE oi_in_time AS
       SELECT o.symbol, s.d, s.prev, o.expiry, o.total_call_oi AS calls, o.total_put_oi AS puts
       FROM stock_options_oi o JOIN oi_sessions s ON s.d = o.date
       WHERE o.fetched_at AT TIME ZONE 'Asia/Kolkata' >= s.d + interval '15 hours 30 minutes'
         AND (s.next IS NULL OR o.fetched_at AT TIME ZONE 'Asia/Kolkata' < s.next + interval '9 hours')""",
    # Both totals equal to the session before: the vendor served the old snapshot again (210 of 212 stocks on 2026-07-17).
    """DELETE FROM oi_in_time t USING oi_in_time p
       WHERE p.symbol = t.symbol AND p.expiry = t.expiry AND p.d = t.prev AND p.calls = t.calls AND p.puts = t.puts""",
    """CREATE TEMP TABLE oi_change AS
       SELECT DISTINCT ON (t.symbol, t.d) t.symbol, t.d,
              ROUND((t.calls + t.puts - p.calls - p.puts)::numeric / (p.calls + p.puts) * 100, 4)::real AS v
       FROM oi_in_time t JOIN oi_in_time p ON p.symbol = t.symbol AND p.expiry = t.expiry AND p.d = t.prev
       WHERE t.calls + t.puts > 0 AND p.calls + p.puts > 0
       ORDER BY t.symbol, t.d, t.expiry""",
    """CREATE TEMP TABLE oi_sector AS
       SELECT n.sector, o.d, ROUND(SUM(o.puts)::numeric / NULLIF(SUM(o.calls), 0), 4)::real AS pcr,
              COALESCE(SUM(o.calls), 0)::bigint AS calls, COALESCE(SUM(o.puts), 0)::bigint AS puts,
              COUNT(DISTINCT o.symbol)::int AS n
       FROM oi_in_time o JOIN nse_stocks n ON n.symbol = o.symbol
       WHERE COALESCE(n.sector, '') <> '' GROUP BY 1, 2""",
]

CHANGED = "c.symbol = ts.symbol AND c.d = ts.date AND ts.oi_net_change_pct::real IS DISTINCT FROM c.v"
UNSUPPORTED = ("ts.oi_net_change_pct IS NOT NULL AND NOT EXISTS "
               "(SELECT 1 FROM oi_change c WHERE c.symbol = ts.symbol AND c.d = ts.date)")
SECTOR_DIFF = ("(f.sector_pcr::real, f.total_call_oi, f.total_put_oi, f.symbol_count) "
               "IS DISTINCT FROM (s.pcr, s.calls, s.puts, s.n)")
OUT_OF_TIME = ("f.date IN (SELECT o.date FROM stock_options_oi o JOIN oi_sessions s ON s.d = o.date) "
               "AND NOT EXISTS (SELECT 1 FROM oi_sector s WHERE s.sector = f.sector AND s.d = f.date)")


def plan(conn):
    for sql in PREPARE:
        conn.execute(sql)
    return [
        Op("option change, recalculated", "update",
           f"SELECT count(*) FROM technical_signals ts, oi_change c WHERE {CHANGED}",
           f"UPDATE technical_signals ts SET oi_net_change_pct = c.v FROM oi_change c WHERE {CHANGED}"),
        Op("option change, no comparable session", "blank",
           f"SELECT count(*) FROM technical_signals ts WHERE {UNSUPPORTED}",
           f"UPDATE technical_signals ts SET oi_net_change_pct = NULL WHERE {UNSUPPORTED}"),
        Op("sector ratio", "write",
           f"SELECT count(*) FROM oi_sector s LEFT JOIN sector_fo_sentiment f ON f.sector = s.sector AND f.date = s.d WHERE {SECTOR_DIFF}",
           "INSERT INTO sector_fo_sentiment AS f (sector, date, sector_pcr, total_call_oi, total_put_oi, symbol_count) "
           "SELECT sector, d, pcr, calls, puts, n FROM oi_sector "
           "ON CONFLICT (sector, date) DO UPDATE SET sector_pcr = EXCLUDED.sector_pcr, total_call_oi = EXCLUDED.total_call_oi, "
           "total_put_oi = EXCLUDED.total_put_oi, symbol_count = EXCLUDED.symbol_count "
           "WHERE (f.sector_pcr::real, f.total_call_oi, f.total_put_oi, f.symbol_count) "
           "IS DISTINCT FROM (EXCLUDED.sector_pcr::real, EXCLUDED.total_call_oi, EXCLUDED.total_put_oi, EXCLUDED.symbol_count)"),
        Op("sector ratio, no usable option row", "delete",
           f"SELECT count(*) FROM sector_fo_sentiment f WHERE {OUT_OF_TIME}",
           f"DELETE FROM sector_fo_sentiment f WHERE {OUT_OF_TIME}"),
    ], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
