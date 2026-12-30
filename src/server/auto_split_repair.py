"""Scheduled entry for the TEJ-confirmed split/bonus repair (AF-20261211-03, owner decision 2026-12-12).

A symbol is back-adjusted only when every action its bars show is a clean split/bonus that TEJ lists
at the same factor; the rest is left for `scripts/repair/repair_unadjusted_splits.py` by hand. It takes
the newest verified nightly dump itself and refuses (exit 2) when there is none within 24 hours."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "repair"))
from repair_unadjusted_splits import main  # noqa: E402

_PENDING_SQL = """
    SELECT DISTINCT c.symbol FROM corporate_actions c, (SELECT MAX(date) AS d FROM nse_universe_history) last
     WHERE c.action_type IN ('SPLIT', 'BONUS') AND CAST(c.ex_date AS DATE) BETWEEN last.d - 10 AND last.d
       AND NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors f
                        WHERE f.symbol = c.symbol AND CAST(f.ex_date AS DATE) BETWEEN CAST(c.ex_date AS DATE) - 5
                                                                                  AND CAST(c.ex_date AS DATE) + 5)
     ORDER BY 1
"""


def refresh_factors(conn) -> list:
    """Store the factor of a split or bonus that has just gone ex. The weekly ohlcv_adjust run left one up to six
    days without a factor, and the repair below cannot see an action that has none (AF-20261220-10).
    MoneyControl's list is compared every evening: an action during a trading pause shows only when trading resumes,
    which can be weeks after its date (MITTAL, AF-20261229-06). It takes under a second."""
    import ohlcv_adjust
    pending = [r[0] for r in conn.execute(_PENDING_SQL).fetchall()]
    ohlcv_adjust.cross_validate_with_mc_actions(conn, persist=True)
    if pending:
        ohlcv_adjust.scan(conn, persist=True)
        print(f"[auto-split] factor scan run for {', '.join(pending)}")
    return pending


if __name__ == "__main__":
    try:
        from db_compat import connect
        refresh_factors(connect())
    except Exception as exc:  # the repair still works from the factors already stored
        print(f"[auto-split] factor refresh failed: {exc}", file=sys.stderr)
    raise SystemExit(main(["--auto", "--apply"] + sys.argv[1:]))
