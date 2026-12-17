/**
 * Intraday stop/target-hit alerts for open recommendation_log plans (AF-20261117-15).
 *
 * A published plan's stop or target used to surface only at EOD grading. After each 15-minute
 * intraday-fetcher run this compares today's intraday low/high with each ACTIVE BUY plan's
 * effective stop (`COALESCE(trailing_stop, stop_loss)`, AF-20261117-03) and `target_1`, and sends
 * one Telegram message per tick listing newly touched levels. `stop_alerted_at` /
 * `target_alerted_at` make each event alert once; they are stamped only after delivery succeeds,
 * so a failed send retries on the next tick. Alerts only -- grading stays with outcome_resolver.
 */
import { dbAll, dbRun } from './dbAsync';
import { sanitizeMarkdown, telegramService } from './telegramService';

const MAX_LINES = 40;

/**
 * Plans worth a stop/target alert (AF-20261217-07). Not `intraday`: those plans are logged after the close from
 * screener membership whose intraday component is a constant (AF-20261210-06) and graded -0.35%/plan a day net
 * (t -2.79, 6 of 20 days positive, 2026-11-17..12-16), so their level touches are noise presented as signals.
 */
export const ALERTED_PLAN_SQL = `COALESCE(timeframe, '') <> 'intraday'`;

export interface PlanBarRow {
  id: number;
  symbol: string;
  stop_loss: number | null;
  trailing_stop: number | null;
  target_1: number | null;
  entry_price?: number | null;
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
  aboveEntry?: boolean;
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
      const entry = num(r.entry_price);
      hits.push({
        id: r.id,
        symbol: r.symbol,
        kind: trailing ? 'TRAILING_STOP' : 'STOP',
        level: stop!,
        price: low!,
        confirmed,
        ...(lastClose != null ? { lastPrice: lastClose } : {}),
        ...(trailing && entry != null && stop! >= entry ? { aboveEntry: true } : {}),
      });
    }
    if (target != null && high != null && high >= target && !r.target_alerted_at && !r.stop_alerted_at) {
      hits.push({ id: r.id, symbol: r.symbol, kind: 'TARGET', level: target, price: high });
    }
  }
  return hits;
}

const LABEL: Record<PlanHit['kind'], string> = {
  STOP: 'stop', TRAILING_STOP: 'trailing stop', TARGET: 'target',
};

const MACRO_STOP_VELOCITY_THRESHOLD = 8;

export function formatPlanHits(hits: PlanHit[], istDate: string): string {
  const both = new Set(
    hits.filter(h => h.kind === 'TARGET').map(h => h.id)
      .filter(id => hits.some(h => h.id === id && h.kind !== 'TARGET')),
  );
  // Long-term plans are re-published daily, so one stock can hold several open plans: one line and one
  // macro count per stock, not per plan row (AF-20261217-04).
  const stopStocks = new Set(hits.filter(h => h.kind !== 'TARGET').map(h => h.symbol));
  const macroAlert = stopStocks.size >= MACRO_STOP_VELOCITY_THRESHOLD
    ? [`⚡ *Macro Alert*: High stop velocity (${stopStocks.size} stocks touched a stop in 15m). Broad pullback detected — check index trend before liquidating.`]
    : [];

  const groups = new Map<string, PlanHit[]>();
  for (const h of hits) {
    const key = `${h.symbol}|${h.kind === 'TARGET' ? 'T' : 'S'}`;
    groups.set(key, [...(groups.get(key) ?? []), h]);
  }
  const grouped = [...groups.values()];
  const lines = grouped.slice(0, MAX_LINES).map(g => {
    const h = g[0];
    const plans = g.length > 1 ? ` (${g.length} open plans)` : '';
    if (h.kind === 'TARGET') {
      return `• *${sanitizeMarkdown(h.symbol)}* — target ₹${h.level.toFixed(2)} reached (high ₹${h.price.toFixed(2)})${plans}`;
    }
    const protectedExit = h.aboveEntry ? ' — at/above entry, gain protected' : '';
    if (h.confirmed === false && h.lastPrice != null) {
      return `• *${sanitizeMarkdown(h.symbol)}* — ${LABEL[h.kind]} ₹${h.level.toFixed(2)} wick-grazed (low ₹${h.price.toFixed(2)}, bounced to ₹${h.lastPrice.toFixed(2)})${protectedExit}${plans}`;
    }
    return `• *${sanitizeMarkdown(h.symbol)}* — ${LABEL[h.kind]} ₹${h.level.toFixed(2)} touched (low ₹${h.price.toFixed(2)})${protectedExit}${plans}`;
  });
  const more = grouped.length - lines.length;
  return [
    `🔔 *Plan levels touched* — ${istDate} (15-min bars)`,
    ...macroAlert,
    ...lines,
    ...(more > 0 ? [`…and ${more} more`] : []),
    ...(both.size ? ['_Stop and target both touched today: 15-min bars cannot tell which came first._'] : []),
    '_Alert only; EOD grading decides the outcome._',
  ].join('\n');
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
 * No TRAIL class (AF-20261217-04): trailing_stop keeps ratcheting after a stop alert, so today's value cannot say
 * whether the stop that fired was above entry (58 of 171 checked were not); needs the level stamped at alert time.
 */
export const HIT_KIND_SQL = `(CASE
  WHEN target_alerted_at IS NOT NULL AND stop_alerted_at IS NOT NULL
       AND abs(extract(epoch FROM target_alerted_at - stop_alerted_at)) < 300 THEN 'BOTH'
  WHEN target_alerted_at IS NOT NULL THEN 'TARGET'
  WHEN stop_alerted_at IS NOT NULL THEN 'STOP'
END)`;

/** When the plan's own outcome happened: a target stamp (TARGET or same-tick BOTH) wins over a later stop. */
export const HIT_AT_SQL = `COALESCE(target_alerted_at, stop_alerted_at)`;

export interface PlanCohortRow {
  grp: string;
  plans: number | string;
  target: number | string;
  stop: number | string;
  both: number | string;
  avg_break_even: number | string | null;
  graded?: number | string;
  avg_net_return?: number | string | null;
}

/**
 * Per-timeframe plan outcomes. Success = target first among plans that hit one level;
 * break-even = the success rate a plan needs, (E-S)/(T-S). Graded net return is outcome_resolver's verdict
 * (next-open fill, costs), the number that says whether the plans make money.
 */
export function summarizePlanCohort(rows: PlanCohortRow[]) {
  const pct = (v: number) => Number((v * 100).toFixed(1));
  return rows.map((r) => {
    const plans = Number(r.plans), targetHits = Number(r.target), stopHits = Number(r.stop), bothHits = Number(r.both);
    const decided = targetHits + stopHits;
    const be = r.avg_break_even == null ? null : Number(r.avg_break_even);
    const net = r.avg_net_return == null ? null : Number(r.avg_net_return);
    return {
      timeframe: r.grp,
      plans, targetHits, stopHits, bothHits,
      neither: plans - targetHits - stopHits - bothHits,
      successPct: decided > 0 ? pct(targetHits / decided) : null,
      breakEvenPct: be != null && Number.isFinite(be) ? pct(be) : null,
      graded: Number(r.graded ?? 0),
      avgNetReturnPct: net != null && Number.isFinite(net) ? Number(net.toFixed(2)) : null,
    };
  });
}

export async function checkRecPlanHits(now: Date = new Date()): Promise<{ checked: number; alerted: number }> {
  const istDate = new Date(now.getTime() + 19_800_000).toISOString().slice(0, 10);
  const sessionStart = `${istDate}T09:15:00+05:30`;
  // Entry is the session after signal_date, so only plans signalled before today are open today.
  const rows = await dbAll<PlanBarRow>(
    `SELECT r.id, r.symbol, r.stop_loss, r.trailing_stop, r.target_1, r.entry_price,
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
  const hits = detectPlanHits(rows);
  if (!hits.length) return { checked: rows.length, alerted: 0 };

  if (!(await telegramService.isConfigured())) {
    console.info(`[REC PLAN ALERTS] Telegram not configured or disabled; skipping ${hits.length} plan-level alert(s), nothing stamped`);
    return { checked: rows.length, alerted: 0 };
  }

  const delivered = await telegramService.sendMarkdownMessage(formatPlanHits(hits, istDate));
  if (!delivered) throw new Error(`Telegram delivery failed for ${hits.length} plan-level alert(s)`);

  const stopIds = hits.filter(h => h.kind !== 'TARGET').map(h => h.id);
  const targetIds = hits.filter(h => h.kind === 'TARGET').map(h => h.id);
  if (stopIds.length) {
    await dbRun(`UPDATE recommendation_log SET stop_alerted_at = now() WHERE id IN (${stopIds.map(() => '?').join(',')})`, stopIds);
  }
  if (targetIds.length) {
    await dbRun(`UPDATE recommendation_log SET target_alerted_at = now() WHERE id IN (${targetIds.map(() => '?').join(',')})`, targetIds);
  }
  return { checked: rows.length, alerted: hits.length };
}
