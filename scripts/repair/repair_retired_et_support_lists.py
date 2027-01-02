"""AF-20261231-15: close three ET lists that were replaced on 2026-11-06 because their filter was reversed.

"Negative Breakout First / Second / Third Support" asked for a price above support (AF-20261106-02). The sync skips the
old definitions, so nothing closed their last members: 300 memberships stayed open, 157 stock rows stayed stored, and the
keyword classifier labels the lists bullish. The memberships end on 2026-11-05, the last day the lists were downloaded.
The neutral label is recorded in screener_bias_overrides, whose triggers put it back after any later write.

    python scripts/repair/repair_retired_et_support_lists.py                 # dry-run
    python scripts/repair/repair_retired_et_support_lists.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

RETIRED = ("negative-breakout-first-support-e1d50602", "negative-breakout-second-support-c36e0e85",
           "negative-breakout-third-support-c98059b4")
LAST_DOWNLOAD = "2026-11-05 00:00:00+00"
REASON = "Replaced 2026-11-06: the filter was reversed, so the list holds prices above support (AF-20261106-02)"
IDS = "('" + "', '".join(RETIRED) + "')"
OPEN = f"source = 'et_marketstats' AND screener_id IN {IDS} AND exited_date IS NULL"
UNLOCKED = f"""FROM screener_catalog c LEFT JOIN screener_master m ON m.scan_id = c.screener_id AND lower(m.source) = 'et_marketstats'
    WHERE lower(c.source) = 'et_marketstats' AND c.screener_id IN {IDS} AND NOT EXISTS (
        SELECT 1 FROM screener_bias_overrides o WHERE o.source = 'et_marketstats' AND o.screener_id = c.screener_id)"""
CATALOG = f"lower(source) = 'et_marketstats' AND screener_id IN {IDS} AND signal_bias IS DISTINCT FROM 'neutral'"
MASTER = f"lower(source) = 'et_marketstats' AND scan_id IN {IDS} AND inferred_sentiment IS DISTINCT FROM 'neutral'"


def plan(conn):
    return [
        Op("open memberships", "close", f"SELECT count(*) FROM screener_appearances WHERE {OPEN}",
           f"UPDATE screener_appearances SET exited_date = '{LAST_DOWNLOAD}' WHERE {OPEN}"),
        Op("stored stock rows", "delete", f"SELECT count(*) FROM et_marketstats_screener_stocks WHERE screener_key IN {IDS}",
           f"DELETE FROM et_marketstats_screener_stocks WHERE screener_key IN {IDS}"),
        Op("label locks", "add", f"SELECT count(*) {UNLOCKED}",
           "INSERT INTO screener_bias_overrides (source, screener_id, previous_bias, corrected_bias, previous_master_bias, reason) "
           f"SELECT 'et_marketstats', c.screener_id, c.signal_bias, 'neutral', m.inferred_sentiment, '{REASON}' {UNLOCKED}"),
        Op("catalog labels", "set neutral", f"SELECT count(*) FROM screener_catalog WHERE {CATALOG}",
           f"UPDATE screener_catalog SET signal_bias = 'neutral' WHERE {CATALOG}"),
        Op("master labels", "set neutral", f"SELECT count(*) FROM screener_master WHERE {MASTER}",
           f"UPDATE screener_master SET inferred_sentiment = 'neutral' WHERE {MASTER}"),
    ], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
