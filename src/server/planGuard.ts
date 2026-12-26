/**
 * Live check of a published plan against the session it was published for (AF-20261119-21).
 *
 * The canonical plans are written at ~22:30 IST for the next session, and nothing looked at them again
 * until the next night: a Buy whose stock opened below its stop, or that ran through its target, or that
 * got a negative price-sensitive filing at 11:00, still read "ACTIVE" all day. This classifies each plan
 * from the 5-minute live quote (open / day high / day low / last) and flags high-impact bearish news
 * published after the plan. Display and alerting only: it changes no score, weight or ranking, and the
 * plan's own entry zone, stop and target are the only thresholds used.
 */
import { dbAll } from './dbAsync';
import { fetchRescaledSincePlan } from './planEvents';
import type { LiveQuote, LiveQuoteSnapshot } from './liveQuotes';

export type LivePlanState =
  | 'PRICE_SCALE_CHANGED'
  | 'GAPPED_BELOW_STOP' | 'STOP_HIT' | 'STOP_AND_TARGET_TOUCHED' | 'TARGET_HIT'
  | 'GAPPED_ABOVE_ENTRY' | 'IN_ENTRY_ZONE' | 'ABOVE_ENTRY' | 'BELOW_ENTRY' | 'ACTIVE';

export interface PlanLevels {
  entryLow: number | null;
  entryHigh: number | null;
  stop: number | null;
  target: number | null;
}

export interface LivePlanCheck {
  state: LivePlanState;
  label: string;
  /** true for states where the published plan should not be acted on as written. */
  invalidated: boolean;
}

const IST_MS = 19_800_000;

const LABEL: Record<LivePlanState, [string, boolean]> = {
  PRICE_SCALE_CHANGED: ['Split or bonus since this plan: its price levels no longer apply', true],
  GAPPED_BELOW_STOP: ['Opened below the stop: plan invalid', true],
  STOP_HIT: ['Stop touched today: plan invalid', true],
  STOP_AND_TARGET_TOUCHED: ['Stop and target both touched today', true],
  TARGET_HIT: ['Target touched today', true],
  GAPPED_ABOVE_ENTRY: ['Opened above the entry zone and never came back: do not chase', true],
  IN_ENTRY_ZONE: ['Trading inside the entry zone', false],
  ABOVE_ENTRY: ['Above the entry zone', false],
  BELOW_ENTRY: ['Below the entry zone, above the stop', false],
  ACTIVE: ['Active', false],
};

const n = (v: unknown): number | null => {
  const x = typeof v === 'string' ? Number(v) : v;
  return typeof x === 'number' && Number.isFinite(x) && x > 0 ? x : null;
};

export function planLevels(row: Record<string, unknown>): PlanLevels {
  return {
    entryLow: n(row.entry_zone_low), entryHigh: n(row.entry_zone_high),
    stop: n(row.stop_loss), target: n(row.target_1),
  };
}

/**
 * True when the snapshot was taken during a session that opened after the plan was published. Before
 * that, the quote's open/high/low belong to the session the plan was BUILT from, and judging the plan
 * against them would use information the plan already priced in.
 */
export function sessionAfterPublish(publishedAt: unknown, snap: Pick<LiveQuoteSnapshot, 'asOf' | 'marketOpen'>): boolean {
  if (snap.marketOpen !== true || !snap.asOf || publishedAt == null) return false;
  const asOf = new Date(snap.asOf).getTime();
  const pub = new Date(publishedAt instanceof Date ? publishedAt : String(publishedAt)).getTime();
  if (!Number.isFinite(asOf) || !Number.isFinite(pub)) return false;
  const istDay = new Date(asOf + IST_MS).toISOString().slice(0, 10);
  const sessionOpen = Date.parse(`${istDay}T09:15:00+05:30`);
  return sessionOpen > pub && asOf >= sessionOpen;
}

/**
 * Pure: the plan's state against today's live quote, or null when there is no usable price. `rescaled` = a split or
 * bonus took effect after publication (planEvents.fetchRescaledSincePlan), so no level can be compared with the price.
 */
export function livePlanCheck(levels: PlanLevels, q: LiveQuote | undefined | null, rescaled = false): LivePlanCheck | null {
  const price = q?.price ?? null;
  if (price == null) return null;
  const low = q?.low ?? price;
  const high = q?.high ?? price;
  const open = q?.open ?? null;
  const { entryLow, entryHigh, stop, target } = levels;
  const stopHit = stop != null && low <= stop;
  const targetHit = target != null && high >= target;

  let state: LivePlanState = 'ACTIVE';
  if (rescaled) state = 'PRICE_SCALE_CHANGED';
  else if (stop != null && open != null && open <= stop) state = 'GAPPED_BELOW_STOP';
  else if (stopHit && targetHit) state = 'STOP_AND_TARGET_TOUCHED';
  else if (stopHit) state = 'STOP_HIT';
  else if (targetHit) state = 'TARGET_HIT';
  else if (entryHigh != null && open != null && open > entryHigh && low > entryHigh) state = 'GAPPED_ABOVE_ENTRY';
  else if (entryLow != null && entryHigh != null && price >= entryLow && price <= entryHigh) state = 'IN_ENTRY_ZONE';
  else if (entryHigh != null && price > entryHigh) state = 'ABOVE_ENTRY';
  else if (entryLow != null && price < entryLow) state = 'BELOW_ENTRY';

  const [label, invalidated] = LABEL[state];
  return { state, label, invalidated };
}

/**
 * Picks whose stop or target was reached after publication, from the stored 15-minute bars. The live quote covers only
 * market hours, so a pick closed at 11:00 read as active again from about 15:35 until the next ranking (AF-20261224-95).
 * A failed read is an empty map: the badge is extra, the list is not.
 */
export async function fetchPlanClosures(
  plans: Array<{ symbol: string; publishedAt: unknown; stop: unknown; target: unknown }>, rescaled: Set<string> = new Set(),
): Promise<Map<string, LivePlanCheck>> {
  const out = new Map<string, LivePlanCheck>();
  const usable = plans.flatMap((p) => {
    const pub = new Date(p.publishedAt instanceof Date ? p.publishedAt : String(p.publishedAt)).getTime();
    const stop = n(p.stop), target = n(p.target);
    return Number.isFinite(pub) && stop != null && target != null && !rescaled.has(p.symbol)
      ? [{ symbol: p.symbol, at: new Date(pub).toISOString(), stop, target }] : [];
  });
  if (!usable.length) return out;
  try {
    const rows = await dbAll<{ symbol: string; day: string; stop_hit: boolean; target_hit: boolean }>(
      `SELECT DISTINCT ON (b.symbol) b.symbol, CAST((b.datetime AT TIME ZONE 'Asia/Kolkata')::date AS TEXT) AS day,
              b.low <= p.stop AS stop_hit, b.high >= p.target AS target_hit
         FROM (VALUES ${usable.map(() => '(CAST(? AS TEXT), CAST(? AS TIMESTAMPTZ), CAST(? AS FLOAT8), CAST(? AS FLOAT8))').join(', ')})
              AS p(symbol, at, stop, target)
         JOIN intraday_ohlcv b ON b.symbol = p.symbol AND b.datetime > p.at AND b.low > 0
        WHERE b.datetime > ? AND b.interval = '15m' AND (b.low <= p.stop OR b.high >= p.target)
        ORDER BY b.symbol, b.datetime`,
      [...usable.flatMap((p) => [p.symbol, p.at, p.stop, p.target]), usable.map((p) => p.at).sort()[0]],
    );
    for (const r of rows) {
      const state: LivePlanState = r.stop_hit && r.target_hit ? 'STOP_AND_TARGET_TOUCHED' : r.stop_hit ? 'STOP_HIT' : 'TARGET_HIT';
      const what = state === 'STOP_HIT' ? 'stop reached' : state === 'TARGET_HIT' ? 'target reached' : 'stop and target both reached';
      out.set(r.symbol, { state, label: `Closed: ${what} on ${r.day}`, invalidated: true });
    }
  } catch (e) {
    console.warn('[planGuard] stored-bar closings unavailable:', (e as Error).message);
  }
  return out;
}

export interface NewsRow { title: string; published_at: unknown; symbols_json: string | null }

const MACRO_DISQUALIFIERS = ['gold import', 'anti-drone missile', 'supermoon', 'gta 6', 'marathon', 'nitish setu'];
const ROUNDUP_HEADLINE_RE = /\b(stock picks|stocks to watch|stocks? to buy|top picks|buzzing stocks|stocks in news|market wrap|sector wrap|gainers\b.*\blosers)\b|\bnifty\s*(?:500|50)\s*:/i;

// "Why did Bosch crash 95%?": the price change of a split or bonus, which is not bad news (AF-20261223-40).
const SPLIT_ARTICLE_RE = /\bbonus\b.*\bsplit\b|\bsplit\b.*\bbonus\b|\bbonus (issue|shares?)\b|\b(stock|share) split\b|\bex-(split|bonus)\b/i;

// First words shared by several companies: one of them alone does not say which company a headline means.
const GROUP_NAME_RE = /^(adani|aditya|bajaj|bharat|birla|global|godrej|hdfc|hindustan|hitech|icici|india|indian|indo|jindal|jsw|khaitan|kotak|mahindra|national|power|reliance|state|steel|tata|united|vedanta)$/i;
// "... shares slip - Kotak Neo": the publisher after the last dash is not part of the headline.
const PUBLISHER_RE = /\s+[-|–]\s+[^-|–]{2,40}$/;

/** Does the title name this company? "Bosch plunges 11%" names BOSCHLTD; "Tata Motors" does not name TATASTEEL (AF-20261225-06). */
export function titleNamesCompany(title: string, companyName: string | undefined): boolean {
  const words = (companyName ?? '').split(/[^\p{L}\p{N}&]+/u).filter(Boolean);
  const need = words.slice(0, GROUP_NAME_RE.test(words[0] ?? '') ? 2 : 1);
  if (!need.length || need.join('').length < 4 || (need.length === 1 && GROUP_NAME_RE.test(need[0]))) return false;
  return new RegExp(`(?<![\\p{L}\\p{N}])${need.join('[^\\p{L}\\p{N}]+')}(?![\\p{L}\\p{N}])`, 'iu').test(title.replace(PUBLISHER_RE, ''));
}

/**
 * Pure: high-impact bearish headlines per symbol published after each plan, newest first, at most 2.
 * `names` = company name per symbol, so an article tagged with several stocks still counts for one it names.
 * `rescaled` = symbols whose split or bonus took effect since the plan; articles about it are left out.
 */
export function eventRisk(
  plans: Array<{ symbol: string; publishedAt: unknown }>, news: NewsRow[], rescaled: Set<string> = new Set(),
  names: Map<string, string> = new Map(),
): Map<string, string[]> {
  const out = new Map<string, string[]>();
  const at = (v: unknown) => new Date(v instanceof Date ? v : String(v)).getTime() || 0;
  const sorted = [...news].sort((a, b) => at(b.published_at) - at(a.published_at));
  for (const p of plans) {
    const pub = new Date(p.publishedAt instanceof Date ? p.publishedAt : String(p.publishedAt)).getTime();
    if (!Number.isFinite(pub)) continue;
    const hits: string[] = [];
    const symRe = new RegExp(`\\b${p.symbol}\\b`, 'i');
    for (const item of sorted) {
      const t = new Date(item.published_at instanceof Date ? item.published_at : String(item.published_at)).getTime();
      if (!Number.isFinite(t) || t <= pub) continue;
      let syms: unknown = [];
      try { syms = JSON.parse(item.symbols_json ?? '[]'); } catch { syms = []; }
      if (!Array.isArray(syms) || !syms.includes(p.symbol)) continue;
      // Filter out obvious syndicated macro news mismatches and multi-stock roundups that lack the stock's symbol
      if (MACRO_DISQUALIFIERS.some((d) => item.title.toLowerCase().includes(d)) && !symRe.test(item.title)) continue;
      if (ROUNDUP_HEADLINE_RE.test(item.title) && !symRe.test(item.title)) continue;
      if (rescaled.has(p.symbol) && SPLIT_ARTICLE_RE.test(item.title)) continue;
      if (syms.length >= 3 && !symRe.test(item.title) && !titleNamesCompany(item.title, names.get(p.symbol))) continue;
      if (!hits.includes(item.title)) hits.push(item.title);
      if (hits.length === 2) break;
    }
    if (hits.length) out.set(p.symbol, hits);
  }
  return out;
}

/** High-impact bearish news published after the earliest plan. Throws when the read fails. */
export async function readEventRisk(plans: Array<{ symbol: string; publishedAt: unknown }>): Promise<Map<string, string[]>> {
  const times = plans.map((p) => new Date(p.publishedAt instanceof Date ? p.publishedAt : String(p.publishedAt)).getTime())
    .filter(Number.isFinite);
  if (!times.length) return new Map();
  const news = await dbAll<NewsRow>(
    `SELECT title, published_at, symbols_json FROM news_sentiment_items
      WHERE impact = 'HIGH' AND sentiment = 'BEARISH' AND published_at > ?
      ORDER BY published_at DESC`,
    [new Date(Math.min(...times)).toISOString()],
  );
  const names = await dbAll<{ symbol: string; name: string }>(
    'SELECT symbol, name FROM nse_stocks WHERE symbol = ANY(?)', [plans.map((p) => p.symbol)]);
  return eventRisk(plans, news, await fetchRescaledSincePlan(plans), new Map(names.map((r) => [r.symbol, r.name])));
}

/** As readEventRisk, but a failed read is an empty map: for callers that only add warnings. */
export async function fetchEventRisk(plans: Array<{ symbol: string; publishedAt: unknown }>): Promise<Map<string, string[]>> {
  try {
    return await readEventRisk(plans);
  } catch (e) {
    console.warn('[planGuard] event-risk news unavailable:', (e as Error).message);
    return new Map();
  }
}
