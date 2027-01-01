/**
 * Scheduled events that fall inside a published plan's life (AF-20261117-14).
 *
 * Owner decision 2026-11-18: tag only -- no score change. The ranker penalised only results
 * already filed; a corporate-action ex-date or the monthly F&O expiry inside the hold window can
 * move the stock more than the plan's own stop/target distance. Results dates are already shown
 * from `technical_signals.days_to_next_results`, so this adds ex-dates and expiry. An event is
 * tagged only when it falls on or before the plan's own `valid_until`, so no new cutoff is
 * invented. Expiry is the last-Tuesday rule (no holiday shift, see fnoService.lastTuesdayExpiry).
 */
import { dbAll } from './dbAsync';
import { lastTuesdayExpiry } from './fnoService';

const IST_MS = 19_800_000;
export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ACTION_LABEL: Record<string, string> = {
  dividend: 'Ex-dividend', bonus: 'Bonus ex-date', split: 'Split ex-date', rights: 'Rights ex-date',
};

export interface PlanWindow { symbol: string; validUntil: unknown }
export interface CorporateActionRow { symbol: string; action_type: string; event_date: string }

/** The IST calendar day of a timestamp / date value, or null when it cannot be read. */
export function istDay(v: unknown): string | null {
  if (v == null) return null;
  if (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)) return v;
  const d = v instanceof Date ? v : new Date(String(v));
  return Number.isFinite(d.getTime()) ? new Date(d.getTime() + IST_MS).toISOString().slice(0, 10) : null;
}

const short = (iso: string) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;

/** Pure: event labels per symbol, ordered by date, each inside [today, the plan's valid_until]. */
export function buildPlanEvents(
  plans: PlanWindow[], actions: CorporateActionRow[], fnoSymbols: Set<string>, today: string, expiry: string,
): Map<string, string[]> {
  const out = new Map<string, string[]>();
  for (const p of plans) {
    const until = istDay(p.validUntil);
    if (!until) continue;
    const events: Array<[string, string]> = [];
    for (const a of actions) {
      if (a.symbol !== p.symbol || !/^\d{4}-\d{2}-\d{2}$/.test(String(a.event_date ?? ''))) continue;
      if (a.event_date < today || a.event_date > until) continue;
      events.push([a.event_date, `${ACTION_LABEL[a.action_type] ?? `${a.action_type} ex-date`} ${short(a.event_date)}`]);
    }
    if (fnoSymbols.has(p.symbol) && expiry >= today && expiry <= until) {
      events.push([expiry, `F&O expiry ${short(expiry)}`]);
    }
    if (events.length) out.set(p.symbol, [...new Set(events.sort().map(e => e[1]))]);
  }
  return out;
}

/** Declared ex-dates on or after `from` (IST day), from every source we store. */
async function fetchCorporateActions(symbols: string[], from: string): Promise<CorporateActionRow[]> {
  const ph = symbols.map(() => '?').join(',');
  return dbAll<CorporateActionRow>(
    // Dates are DATE columns: compare their ISO text (LIKE/substring on a DATE raises). Since T+1
    // settlement an Indian record date is the ex-date. The weekly per-stock history alone missed any
    // action declared and executed between two Saturday crawls (AF-20261119-20), so the two daily
    // forward calendars are read as well; one event seen by several sources collapses to one label.
    `SELECT symbol, action_type, record_date::text AS event_date
       FROM stock_corporate_action_history
      WHERE symbol IN (${ph}) AND record_date IS NOT NULL
        AND record_date::text >= ?
     UNION ALL
     SELECT symbol,
            CASE WHEN action_type LIKE 'DIVIDEND%' THEN 'dividend' ELSE LOWER(action_type) END,
            ex_date::text
       FROM corporate_actions
      WHERE symbol IN (${ph}) AND action_type IN ('DIVIDEND', 'DIVIDEND_SPECIAL', 'BONUS', 'SPLIT')
        AND ex_date::text >= ?
     UNION ALL
     SELECT symbol,
            CASE WHEN LOWER(category) LIKE '%bonus%' THEN 'bonus'
                 WHEN LOWER(category) LIKE '%split%' THEN 'split'
                 ELSE 'dividend' END,
            COALESCE(ex_date, record_date)::text
       FROM nse_filed_corporate_actions
      WHERE symbol IN (${ph}) AND COALESCE(ex_date, record_date) IS NOT NULL
        AND (LOWER(category) LIKE '%dividend%' OR LOWER(category) LIKE '%bonus%' OR LOWER(category) LIKE '%split%')
        AND COALESCE(ex_date, record_date)::text >= ?`,
    [...symbols, from, ...symbols, from, ...symbols, from],
  );
}

const rescalesPlan = (a: CorporateActionRow, publishedMs: number, today: string) =>
  (a.action_type === 'split' || a.action_type === 'bonus') && a.event_date <= today
    && Date.parse(`${a.event_date}T09:15:00+05:30`) > publishedMs;

/** For plans of one symbol: the first split or bonus day after each plan was published, or null. */
export async function fetchRescaleDays(symbol: string, publishedAt: string[], now: Date = new Date()): Promise<Array<string | null>> {
  const times = publishedAt.map((p) => new Date(p).getTime());
  const actions = await fetchCorporateActions([symbol], istDay(new Date(Math.min(...times)))!);
  const today = istDay(now)!;
  return times.map((t) => actions.filter((a) => rescalesPlan(a, t, today)).map((a) => a.event_date).sort()[0] ?? null);
}

/** Per plan: did a split or bonus take effect after it was published? Throws when the read fails. */
export async function rescaledSincePublish(
  plans: Array<{ symbol: string; publishedAt: unknown }>, now: Date = new Date(),
): Promise<boolean[]> {
  const times = plans.map((p) => new Date(p.publishedAt instanceof Date ? p.publishedAt : String(p.publishedAt)).getTime());
  const known = times.filter(Number.isFinite);
  if (!known.length) return plans.map(() => false);
  const actions = await fetchCorporateActions([...new Set(plans.map((p) => p.symbol))], istDay(new Date(Math.min(...known)))!);
  const today = istDay(now)!;
  return plans.map((p, i) => actions.some((a) => a.symbol === p.symbol && rescalesPlan(a, times[i], today)));
}

/**
 * Symbols whose plan was published before a split or bonus that has since taken effect: the plan's levels are on the
 * old price scale, so comparing them with today's price is meaningless (AF-20261223-10). A failed read is an empty set.
 */
export async function fetchRescaledSincePlan(
  plans: Array<{ symbol: string; publishedAt: unknown }>, now: Date = new Date(),
): Promise<Set<string>> {
  try {
    const rescaled = await rescaledSincePublish(plans, now);
    return new Set(plans.filter((_, i) => rescaled[i]).map((p) => p.symbol));
  } catch (e) {
    console.warn('[planEvents] split and bonus check unavailable:', (e as Error).message);
    return new Set();
  }
}

export async function fetchPlanEvents(plans: PlanWindow[], now: Date = new Date()): Promise<Map<string, string[]>> {
  const symbols = [...new Set(plans.filter(p => p.validUntil != null).map(p => p.symbol))];
  if (!symbols.length) return new Map();
  const today = new Date(now.getTime() + IST_MS).toISOString().slice(0, 10);
  const ph = symbols.map(() => '?').join(',');
  const [actions, fno] = await Promise.all([
    fetchCorporateActions(symbols, today),
    dbAll<{ symbol: string }>(`SELECT symbol FROM nse_stocks WHERE fno_eligible = 1 AND symbol IN (${ph})`, symbols),
  ]);
  const expiry = lastTuesdayExpiry(new Date(now.getTime() + IST_MS));
  return buildPlanEvents(plans, actions, new Set(fno.map(r => r.symbol)), today, expiry);
}
