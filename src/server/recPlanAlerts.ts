/**
 * Intraday stop/target touches of open recommendation_log plans (AF-20261117-15), recorded, not messaged.
 *
 * After each 15-minute intraday-fetcher run this compares today's intraday low/high with each ACTIVE BUY plan's
 * effective stop (`COALESCE(trailing_stop, stop_loss)`, AF-20261117-03) and `target_1`, and stamps
 * `stop_alerted_at` (with `stop_alerted_level`, the stop that fired) / `target_alerted_at` once per event.
 * No Telegram message (AF-20261217-05): these are scoring_engine's research plans, whose levels differ from the
 * published plan for the same stock; the published plans' touches go out from planGuardAlerts. Grading stays
 * with outcome_resolver.
 */
import { dbAll, dbRun } from './dbAsync';
import { rescaledSincePublish } from './planEvents';

/**
 * Plans whose touches are recorded (AF-20261217-07). Not `intraday`: those plans are logged after the close from
 * screener membership whose intraday component is a constant (AF-20261210-06) and graded -0.35%/plan a day net
 * (t -2.79, 6 of 20 days positive, 2026-11-17..12-16), so their level touches are noise presented as signals.
 */
export const ALERTED_PLAN_SQL = `COALESCE(timeframe, '') <> 'intraday'`;

export interface PlanBarRow {
  id: number;
  symbol: string;
  generated_at?: unknown;
  stop_loss: number | null;
  trailing_stop: number | null;
  target_1: number | null;
  stop_alerted_at: string | null;
  target_alerted_at: string | null;
  day_low: number | null;
  day_high: number | null;
  last_close?: number | null;
}

export interface PlanHit {
  id: number;
  symbol: string;
  kind: 'STOP' | 'TRAILING_STOP' | 'TARGET';
  level: number;
  price: number;
  confirmed?: boolean;
  lastPrice?: number;
}

const num = (v: unknown): number | null => {
  const n = v == null ? NaN : Number(v);
  return Number.isFinite(n) ? n : null;
};

/** Newly touched levels. A plan already stopped out gets no later target alert. */
export function detectPlanHits(rows: PlanBarRow[]): PlanHit[] {
  const hits: PlanHit[] = [];
  for (const r of rows) {
    const low = num(r.day_low);
    const high = num(r.day_high);
    const published = num(r.stop_loss);
    const trail = num(r.trailing_stop);
    const stop = trail ?? published;
    const target = num(r.target_1);
    const lastClose = num(r.last_close);
    const stopHit = stop != null && low != null && low <= stop && !r.stop_alerted_at;
    if (stopHit) {
      const trailing = trail != null && (published == null || trail > published);
      const confirmed = lastClose != null ? lastClose <= stop : true;
      hits.push({
        id: r.id,
        symbol: r.symbol,
        kind: trailing ? 'TRAILING_STOP' : 'STOP',
        level: stop!,
        price: low!,
        confirmed,
        ...(lastClose != null ? { lastPrice: lastClose } : {}),
      });
    }
    if (target != null && high != null && high >= target && !r.target_alerted_at && !r.stop_alerted_at) {
      hits.push({ id: r.id, symbol: r.symbol, kind: 'TARGET', level: target, price: high });
    }
  }
  return hits;
}

/** First IST calendar date of an N-day window ending today; null for "all". */
export function istWindowStart(now: Date, days: number): string | null {
  if (days <= 0) return null;
  const ist = new Date(now.getTime() + 19_800_000);
  ist.setUTCDate(ist.getUTCDate() - (days - 1));
  return ist.toISOString().slice(0, 10);
}

/** A naive timestamp stored in UTC (e.g. intraday cycle_at) marked as UTC; already-zoned values pass through. */
export function naiveUtcIso(raw: string | null | undefined): string | null {
  if (!raw) return null;
  return /[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : `${raw}Z`;
}

/**
 * One plan's touch outcome from its alert stamps (AF-20261217-04); NULL when it touched neither level.
 * A target is never alerted after a stop (detectPlanHits), so stamps from different 15-minute ticks mean the
 * target came first: only stamps from the same tick are ambiguous.
 * TRAIL (AF-20261217-05) = a stop that fired at or above entry, judged on `stop_alerted_level` (stamped when it
 * fired), never on today's trailing_stop, which keeps ratcheting (58 of 171 checked had fired below entry).
 * Rows stamped before that column existed stay STOP.
 */
export const HIT_KIND_SQL = `(CASE
  WHEN target_alerted_at IS NOT NULL AND stop_alerted_at IS NOT NULL
       AND abs(extract(epoch FROM target_alerted_at - stop_alerted_at)) < 300 THEN 'BOTH'
  WHEN target_alerted_at IS NOT NULL THEN 'TARGET'
  WHEN stop_alerted_at IS NOT NULL AND stop_alerted_level >= entry_price THEN 'TRAIL'
  WHEN stop_alerted_at IS NOT NULL THEN 'STOP'
END)`;

/** The IST date a plan stopped being open: first stop, target or grading; an expired plan with none, at its horizon. */
const closedOn = (a: string) => `COALESCE(
  (LEAST(${a}.stop_alerted_at, ${a}.target_alerted_at, ${a}.resolved_at) AT TIME ZONE 'Asia/Kolkata')::date,
  CASE WHEN ${a}.status <> 'ACTIVE' THEN ${a}.signal_date + (COALESCE(${a}.horizon_days, 15) * 7 / 5)::int END)`;

/**
 * Row `r` opens a position (AF-20261217-06). scoring_engine re-issues a long-term plan every day while the stock stays a
 * Buy; a re-issue while a position is open is that position, not a new trade. Positions chain per stock, timeframe and
 * source: the first plan opens one, and the next opens with the first plan signalled on or after the day the current
 * position's own plan closed (a trader who was stopped out re-enters on the next Buy, even while older re-issues are
 * still open). Open positions (no close yet) take every later re-issue.
 */
export const POSITION_START_SQL = `r.id IN (
  WITH RECURSIVE starts AS (
    SELECT * FROM (
      SELECT DISTINCT ON (symbol, COALESCE(timeframe, ''), source)
             id, symbol, timeframe, source, signal_date, ${closedOn('f')} AS closed_on
        FROM recommendation_log f
       WHERE rec_type IN ('BUY', 'STRONG_BUY') AND ${ALERTED_PLAN_SQL}
       ORDER BY symbol, COALESCE(timeframe, ''), source, signal_date, id) seed
    UNION ALL
    SELECT n.* FROM starts s
     CROSS JOIN LATERAL (
       SELECT p.id, p.symbol, p.timeframe, p.source, p.signal_date, ${closedOn('p')} AS closed_on
         FROM recommendation_log p
        WHERE p.symbol = s.symbol AND COALESCE(p.timeframe, '') = COALESCE(s.timeframe, '')
          AND p.source IS NOT DISTINCT FROM s.source AND p.rec_type IN ('BUY', 'STRONG_BUY')
          AND p.signal_date > s.signal_date AND p.signal_date >= s.closed_on
        ORDER BY p.signal_date, p.id LIMIT 1) n
     WHERE s.closed_on IS NOT NULL)
  SELECT id FROM starts)`;

/** When the plan's own outcome happened: a target stamp (TARGET or same-tick BOTH) wins over a later stop. */
export const HIT_AT_SQL = `COALESCE(target_alerted_at, stop_alerted_at)`;

export interface PlanCohortRow {
  grp: string;
  plans: number | string;
  target: number | string;
  stop: number | string;
  trail?: number | string;
  both: number | string;
  avg_break_even: number | string | null;
  graded?: number | string;
  avg_net_return?: number | string | null;
}

/**
 * Per-timeframe plan outcomes. Success = target first among plans that hit one level (a trailing exit at or
 * above entry counts as decided without the target);
 * break-even = the success rate a plan needs, (E-S)/(T-S). Graded net return is outcome_resolver's verdict
 * (next-open fill, costs), the number that says whether the plans make money.
 */
export function summarizePlanCohort(rows: PlanCohortRow[]) {
  const pct = (v: number) => Number((v * 100).toFixed(1));
  return rows.map((r) => {
    const plans = Number(r.plans), targetHits = Number(r.target), stopHits = Number(r.stop), bothHits = Number(r.both);
    const trailHits = Number(r.trail ?? 0);
    const decided = targetHits + stopHits + trailHits;
    const be = r.avg_break_even == null ? null : Number(r.avg_break_even);
    const net = r.avg_net_return == null ? null : Number(r.avg_net_return);
    return {
      timeframe: r.grp,
      plans, targetHits, stopHits, trailHits, bothHits,
      neither: plans - targetHits - stopHits - trailHits - bothHits,
      successPct: decided > 0 ? pct(targetHits / decided) : null,
      breakEvenPct: be != null && Number.isFinite(be) ? pct(be) : null,
      graded: Number(r.graded ?? 0),
      avgNetReturnPct: net != null && Number.isFinite(net) ? Number(net.toFixed(2)) : null,
    };
  });
}

export async function checkRecPlanHits(now: Date = new Date()): Promise<{ checked: number; stamped: number }> {
  const istDate = new Date(now.getTime() + 19_800_000).toISOString().slice(0, 10);
  const sessionStart = `${istDate}T09:15:00+05:30`;
  // Entry is the session after signal_date, so only plans signalled before today are open today.
  const rows = await dbAll<PlanBarRow>(
    `SELECT r.id, r.symbol, r.generated_at, r.stop_loss, r.trailing_stop, r.target_1,
            r.stop_alerted_at, r.target_alerted_at, b.day_low, b.day_high, b.last_close
       FROM recommendation_log r
       JOIN (SELECT symbol, MIN(low) AS day_low, MAX(high) AS day_high,
                   (ARRAY_AGG(close ORDER BY datetime DESC))[1] AS last_close
               FROM intraday_ohlcv
              WHERE datetime >= ?::timestamptz
              GROUP BY symbol) b ON b.symbol = r.symbol
      WHERE r.status = 'ACTIVE' AND r.rec_type IN ('BUY', 'STRONG_BUY')
        AND r.signal_date < ?::date
        AND r.stop_alerted_at IS NULL
        AND ${ALERTED_PLAN_SQL}`,
    [sessionStart, istDate],
  );
  const touched = detectPlanHits(rows);
  // The day's low on the new price scale is far below a stop set before a split (AF-20261231-04). A failed read throws:
  // the next run sees the same day low, and a wrong mark is permanent.
  const publishedAt = new Map(rows.map(r => [r.id, r.generated_at]));
  const rescaled = await rescaledSincePublish(touched.map(h => ({ symbol: h.symbol, publishedAt: publishedAt.get(h.id) })), now);
  const hits = touched.filter((_, i) => !rescaled[i]);
  const stops = hits.filter(h => h.kind !== 'TARGET');
  const targetIds = hits.filter(h => h.kind === 'TARGET').map(h => h.id);
  if (stops.length) {
    await dbRun(
      `UPDATE recommendation_log r SET stop_alerted_at = now(), stop_alerted_level = v.level
         FROM (VALUES ${stops.map(() => '(?::bigint, ?::float8)').join(', ')}) AS v(id, level)
        WHERE r.id = v.id`,
      stops.flatMap(h => [h.id, h.level]),
    );
  }
  if (targetIds.length) {
    await dbRun(`UPDATE recommendation_log SET target_alerted_at = now() WHERE id IN (${targetIds.map(() => '?').join(',')})`, targetIds);
  }
  return { checked: rows.length, stamped: hits.length };
}
