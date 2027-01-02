"""AF-20270102-06: recalculate the list features of 2026-12-31 and 2027-01-01.

`screener_features_fetcher.py` counts the lists a stock joined in the last three days. On those two days the history held
27,533 false entries (repair_mc_empty_download_exits.py removed them), so the counts came out about half too high. This
runs the same calculation again on the corrected history, as it stood on each day; on 28 to 30 December it gives the
stored values back. A stock that joined no list in those three days gets no value, as on any other day.

    python scripts/repair/repair_list_features_after_empty_download.py                 # dry-run
    python scripts/repair/repair_list_features_after_empty_download.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

DAYS = ("2026-12-31", "2027-01-01")
COLS = ("screener_bull_count", "screener_bear_count", "screener_cat_breadth", "screener_tier1_count",
        "screener_momentum_score", "screener_streak_days", "screener_name_signal", "screener_alpha_score")


def features(conn, day: str) -> dict[str, dict]:
    """The fetcher's own calculation, but for a past day: it has no upper date limit and counts streaks to today."""
    from screener_features_fetcher import compute_features, load_screener_meta
    lists = defaultdict(list)  # read in a fixed order: a rounded sum of fractions can depend on it
    for symbol, source, sid in conn.execute(
            """SELECT symbol, LOWER(source), screener_id FROM screener_appearances
               WHERE appeared_date::date BETWEEN CAST(? AS date) - 3 AND CAST(? AS date)
                 AND (exited_date IS NULL OR exited_date::date >= CAST(? AS date))
               ORDER BY symbol, source, screener_id""", (day, day, day)).fetchall():
        lists[symbol].append((source, sid))
    streaks = {r[0]: float(r[1] or 0) for r in conn.execute(
        """SELECT symbol, MAX(CASE WHEN exit_date IS NULL OR exit_date::date > CAST(? AS date)
                                   THEN CAST(? AS date) - entry_date::date ELSE exit_date::date - entry_date::date END)
           FROM screener_history_log WHERE entry_date::date <= CAST(? AS date) GROUP BY symbol""", (day, day, day)).fetchall()}
    meta = load_screener_meta(conn, day)
    return {s: {**compute_features(s, ids, meta), "screener_streak_days": streaks.get(s, 0.0)} for s, ids in lists.items()}


def plan(conn):
    ops = []
    for day in DAYS:
        new = features(conn, day)
        rows = [{"symbol": r[0], **{c: new.get(r[0], {}).get(c) for c in COLS}} for r in conn.execute(
            "SELECT symbol FROM technical_signals WHERE date = ? AND screener_bull_count IS NOT NULL", (day,)).fetchall()]
        match = (f"FROM jsonb_to_recordset(CAST(? AS jsonb)) AS v(symbol text, {', '.join(c + ' real' for c in COLS)}) "
                 "WHERE t.symbol = v.symbol AND t.date = ? AND ("
                 + " OR ".join(f"CAST(t.{c} AS real) IS DISTINCT FROM v.{c}" for c in COLS) + ")")
        ops.append(Op(f"technical_signals {day}", "update",
                      "SELECT count(*) " + match.replace("FROM ", "FROM technical_signals t, ", 1),
                      f"UPDATE technical_signals t SET {', '.join(f'{c} = v.{c}' for c in COLS)} {match}",
                      (json.dumps(rows), day)))
    return ops, []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__.split("\n")[0]).parse_args(argv), conn, plan)


if __name__ == "__main__":
    sys.exit(main())
