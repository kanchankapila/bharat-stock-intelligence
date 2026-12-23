import { dbGet } from './dbAsync';

// MAX(date) on technical_signals returns a day whose first partial scan may hold only a few
// hundred rows with NULL win_probability (live 2026-10-08: 392 of ~2,165). Readers that join
// "the latest day" then show blank or heuristic confidence all session. A day is complete once
// it holds at least half the largest daily count of the last 14 days.
export const LATEST_COMPLETE_TS_DATE_SQL = `(
  SELECT MAX(c.date) FROM (
    SELECT date, COUNT(*) AS n FROM technical_signals WHERE date >= CURRENT_DATE - 14 GROUP BY date
  ) c
  WHERE c.n >= 0.5 * (SELECT MAX(m.n) FROM (
    SELECT COUNT(*) AS n FROM technical_signals WHERE date >= CURRENT_DATE - 14 GROUP BY date
  ) m)
)`;

// The scan covers every symbol in stock_ohlcv, which also holds indices, so technical_signals has
// index rows (NIFTYSMALLCAP). A list of stocks must leave them out: same rule as the
// recommendation_log writer.
export const isListedEquitySql = (symbolExpr: string): string => `EXISTS (
  SELECT 1 FROM nse_stocks eq WHERE eq.symbol = ${symbolExpr} AND eq.status = 'ACTIVE'
    AND COALESCE(eq.instrument_type, 'equity') = 'equity')`;

// AF-20261008-45: win_probability ranks stocks but is not a probability (out of sample, no
// recalibration beat a constant base rate). Readers show its percentile within the latest
// complete day's scored universe instead: 0-100, 100 = highest, ties share the lower rank,
// absent when the stock has no win_probability that day. Level-free, so drift cannot move it.
// MATERIALIZED: the planner expects one outer row here, so a plain subquery is ranked again per joined row.
export const ML_RANK_PCT_SQL = `(
  WITH ranked AS MATERIALIZED (
    SELECT symbol, ROUND((100 * percent_rank() OVER (ORDER BY wp))::numeric, 1)::float8 AS "mlRankPct"
    FROM (
      SELECT symbol, NULLIF(win_probability, 'NaN'::float8) AS wp
      FROM technical_signals WHERE date = ${LATEST_COMPLETE_TS_DATE_SQL}
    ) s
    WHERE wp IS NOT NULL
  )
  SELECT symbol, "mlRankPct" FROM ranked
)`;

export async function mlRankPctFor(symbol: string): Promise<number | null> {
  const row = await dbGet<{ mlRankPct: number | null }>(`SELECT "mlRankPct" FROM ${ML_RANK_PCT_SQL} r WHERE symbol = ?`, [symbol]);
  return row?.mlRankPct ?? null;
}

/** The latest session present in stock_ohlcv: the TS twin of as_of.logical_write_floor(). A
 *  technical row must carry the date of the bar it was computed from; dating it by the wall clock
 *  filed the previous session's bar under today for every in-session scan (2026-11-12). */
export async function latestBarDate(): Promise<string | null> {
  const row = await dbGet<{ d: string | null }>(`SELECT MAX(date)::text AS d FROM stock_ohlcv`);
  return row?.d ?? null;
}

export async function latestCompleteSignalDate(): Promise<string | null> {
  const row = await dbGet<{ d: string | null }>(`SELECT ${LATEST_COMPLETE_TS_DATE_SQL}::text AS d`);
  return row?.d ?? null;
}
