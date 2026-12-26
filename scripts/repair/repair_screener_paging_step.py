"""AF-20261227-17: take the 2026-12-14 paging step out of the screener features of 2026-12-14..12-18.

On 12-14 the ET Marketstats sync began to read whole lists instead of the first 100 rows, so 72,955 memberships that
already existed were stored as new that day. The features count memberships that appeared in the last few days, so five
sessions counted them as fresh signals (mean bearish count 5.7 to 21.0). Those sessions are recomputed with the
production function, without the ET rows dated 12-14. The ~4,200 real ET entries of that day cannot be told apart and go
too, so 12-14 reads slightly low. A session is written only if the same rebuild WITH the step equals the stored counts.

    python scripts/repair/repair_screener_paging_step.py                 # dry-run
    python scripts/repair/repair_screener_paging_step.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _common import Op, parser, run  # noqa: E402
import screener_features_fetcher as F  # noqa: E402
import screener_membership_replay as R  # noqa: E402

STEP = dt.date(2026, 12, 14)
SESSIONS = [dt.date(2026, 12, d) for d in (14, 15, 16, 17, 18)]
COLS = ("screener_bull_count", "screener_bear_count", "screener_cat_breadth", "screener_tier1_count",
        "screener_momentum_score", "screener_name_signal", "screener_alpha_score")
MIN_EXACT = 0.99


def without_step(members):
    return members[~((members["source"] == "et_marketstats") & (members["a"].dt.date == STEP))]


def plan(conn):
    episodes, fixed, notes = R.load_episodes(conn, STEP), [], []
    for day in SESSIONS:
        stored = {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT symbol, screener_bull_count, screener_bear_count FROM technical_signals "
            "WHERE date::date = ? AND screener_bull_count IS NOT NULL", (day.isoformat(),)).fetchall()}
        if not stored:
            continue
        meta, members = F.load_screener_meta(conn, day.isoformat()), R.old_arm(episodes, day)
        before, after = R.by_symbol(members), R.by_symbol(without_step(members))
        same = 0
        for s, counts in stored.items():
            f = F.compute_features(s, before.get(s, []), meta)
            same += (f[COLS[0]], f[COLS[1]]) == counts
        if same < MIN_EXACT * len(stored):
            notes.append(f"{day}: rebuild matches {same}/{len(stored)} stored rows, left alone")
            continue
        for s in stored:
            f = F.compute_features(s, after.get(s, []), meta)
            fixed.append((s, day.isoformat(), *(f[c] for c in COLS)))
        notes.append(f"{day}: rebuild matches {same}/{len(stored)} stored rows")
    if not fixed:
        return [], notes
    conn.execute("DROP TABLE IF EXISTS screener_step_fix")
    conn.execute("CREATE TEMP TABLE screener_step_fix (symbol text, date date, "
                 + ", ".join(f"{c} double precision" for c in COLS) + ") ON COMMIT PRESERVE ROWS")
    conn.executemany(f"INSERT INTO screener_step_fix VALUES ({', '.join('?' * (2 + len(COLS)))})", fixed)
    where = ("f.symbol = t.symbol AND f.date = t.date::date AND t.date >= '2026-12-14' AND t.date < '2026-12-19' "
             "AND t.screener_bull_count IS NOT NULL")
    return [Op("technical_signals.screener_*", "update",
               f"SELECT count(*) FROM technical_signals t, screener_step_fix f WHERE {where}",
               f"UPDATE technical_signals t SET {', '.join(f'{c} = f.{c}' for c in COLS)} "
               f"FROM screener_step_fix f WHERE {where}")], notes


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
