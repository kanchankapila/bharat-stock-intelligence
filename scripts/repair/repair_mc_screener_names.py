"""AF-20270102-30: give MoneyControl lists their own names back.

MoneyControl and ETnow number their lists from the same small integers. Before the label tables were keyed by provider,
13 MoneyControl lists took the ETnow name of the same number ("Cash Kings" was stored as "Oversold - RSI below 30"), and
the sync never refreshed a stored name. moneycontrol_screeners holds the name MoneyControl sends. Labels are corrected
separately by scripts/apply_screener_bias_overrides.py --corrections; the stored category is left as it is.

    python scripts/repair/repair_mc_screener_names.py                 # dry-run
    python scripts/repair/repair_mc_screener_names.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402


def _op(table, id_col, name_col):
    where = (f"lower(t.source) = 'moneycontrol' AND t.{id_col} = s.scan_id::text "
             f"AND s.screener_name NOT LIKE 'MC Screener %' "
             f"AND lower(btrim(t.{name_col})) IS DISTINCT FROM lower(btrim(s.screener_name))")
    return Op(f"{table} names", "correct", f"SELECT count(*) FROM {table} t, moneycontrol_screeners s WHERE {where}",
              f"UPDATE {table} AS t SET {name_col} = s.screener_name FROM moneycontrol_screeners s WHERE {where}")


def plan(conn):
    return [_op("screener_master", "scan_id", "name"), _op("screener_catalog", "screener_id", "screener_name")], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
