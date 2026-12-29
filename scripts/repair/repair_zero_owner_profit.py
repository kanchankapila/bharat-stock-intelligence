"""AF-20261229-11: blank nse_filing_financials.pat_owners where the filing left it at 0 beside a real profit or loss.

    python scripts/repair/repair_zero_owner_profit.py            # dry-run
    ... --apply --dump-path <file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

WHERE = "WHERE pat_owners = 0 AND pat <> 0"


def plan(conn):
    return [Op("nse_filing_financials.pat_owners", "blank", f"SELECT count(*) FROM nse_filing_financials {WHERE}",
               f"UPDATE nse_filing_financials SET pat_owners = NULL {WHERE}")], []


if __name__ == "__main__":
    raise SystemExit(run(parser(__doc__).parse_args(), None, plan))
