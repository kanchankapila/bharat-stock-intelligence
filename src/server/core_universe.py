"""The served stock universe: about 950 NSE equities liquid enough to trade (AF-20261220-01, owner decision 2026-12-20).

A member trades a median of at least Rs 5 cr a day over the last 90 calendar days and is not under ASM/GSM
surveillance. An existing member stays until its median falls below Rs 4 cr, so names near the line do not flip
daily. Below Rs 15 a stock gets no technical or ML score, so it is not served (AF-20261220-09).
A stock the owner holds is always a member.

This narrows what unified_ranker SERVES and, through core_only(), which stocks the per-stock vendor fetchers visit.
Prices, locally computed features, the percentile maths, unified_recommendations_history and the engine grading in
factor_edge keep the full list: the frozen forward tests and the engine weights depend on it.
No quality screen is applied, because none has shown an edge (.claude/rules/measurement.md).

    python src/server/core_universe.py     # refresh the flag and print the size
"""
import os
from datetime import date, timedelta

from db_compat import connect

ENTER_CR = 5.0
EXIT_CR = 4.0
MIN_PRICE = 15.0            # backfill_technical_features writes no feature row below it, so no ML score either
ENTER_PRICE = 16.0
LOOKBACK_DAYS = 90
MIN_SIZE = 500              # about half the normal size; fewer means a broken input, not a thin market
SERVED_SINCE = "2026-12-21"  # first unified_recommendations.computed_at that can hold core names only

_MEMBERS_SQL = """
    WITH traded AS (
        SELECT symbol, percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) / 100 AS cr,
               (ARRAY_AGG(close ORDER BY date DESC))[1] AS px
          FROM nse_universe_history
         WHERE date >= CAST(? AS DATE)
           AND series IN ('EQ', 'BE')
         GROUP BY symbol)
    SELECT n.symbol
      FROM nse_stocks n LEFT JOIN traded t ON t.symbol = n.symbol
     WHERE (n.status = 'ACTIVE' AND COALESCE(n.instrument_type, 'equity') = 'equity'
            AND COALESCE(n.is_asm, 0) = 0 AND COALESCE(n.gsm_stage, 0) = 0
            AND t.cr >= CASE WHEN n.core_universe THEN CAST(? AS DOUBLE PRECISION) ELSE CAST(? AS DOUBLE PRECISION) END
            AND t.px >= CASE WHEN n.core_universe THEN CAST(? AS DOUBLE PRECISION) ELSE CAST(? AS DOUBLE PRECISION) END)
        OR EXISTS (SELECT 1 FROM portfolio_holdings h WHERE h.symbol = n.symbol AND h."sellDate" IS NULL)
"""


def refresh_core_universe(conn, min_size: int = MIN_SIZE) -> set:
    """Recompute membership, store it in nse_stocks.core_universe and return the symbols.

    Raises, leaving the stored flags alone, when the result is implausibly small."""
    # Anchored on the latest bhavcopy, not the calendar, so a late file cannot empty the list. Read separately:
    # as a subquery it hides the range from the planner, which then walks all 3.6M rows.
    last = conn.execute("SELECT MAX(date) FROM nse_universe_history").fetchone()[0]
    since = date.fromisoformat(str(last)[:10]) - timedelta(days=LOOKBACK_DAYS) if last else date.max
    members = {r[0] for r in conn.execute(_MEMBERS_SQL, (since, EXIT_CR, ENTER_CR, MIN_PRICE, ENTER_PRICE)).fetchall()}
    if len(members) < min_size:
        raise RuntimeError(f"core universe came out at {len(members)} stocks (expected at least {min_size})")
    current = {r[0] for r in conn.execute("SELECT symbol FROM nse_stocks WHERE core_universe").fetchall()}
    changes = [(True, s) for s in sorted(members - current)] + [(False, s) for s in sorted(current - members)]
    if changes:
        conn.executemany("UPDATE nse_stocks SET core_universe = ? WHERE symbol = ?", changes)
    conn.commit()
    return members


def core_only(stocks: list) -> list:
    """The core names of a per-stock fetch list: symbols, dicts with "symbol", or rows that start with the symbol.

    Returns the list unchanged when the flag cannot be read or is implausibly small, so a bad flag costs run time,
    never data. COLLECT_FULL_UNIVERSE=1 switches it off (a full backfill, unit tests). Not for prices, the bhavcopy or ASM/GSM: membership itself is computed from those."""
    if os.environ.get("COLLECT_FULL_UNIVERSE") == "1":
        return stocks
    try:
        conn = connect()
        try:
            core = {r[0] for r in conn.execute("SELECT symbol FROM nse_stocks WHERE core_universe").fetchall()}
        finally:
            conn.close()
    except Exception as exc:
        print(f"[core_universe] flag unreadable ({exc}); collecting all {len(stocks)} stocks")
        return stocks
    if len(core) < MIN_SIZE:
        print(f"[core_universe] only {len(core)} flagged; collecting all {len(stocks)} stocks")
        return stocks
    kept = [s for s in stocks if (s if isinstance(s, str) else s["symbol"] if isinstance(s, dict) else s[0]).upper() in core]
    print(f"[core_universe] {len(kept)} of {len(stocks)} stocks")
    return kept


if __name__ == "__main__":
    with connect() as _conn:
        print(f"[core_universe] {len(refresh_core_universe(_conn))} stocks")
