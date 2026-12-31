/**
 * The Shortlist as shown on the home page, Alpha, Best Picks, the evening message and the morning brief (AF-20261231-03).
 * shortlist.py decides who joins and leaves, once per session; this is the only reader, so the five places cannot disagree.
 */
import { dbAll } from './dbAsync';
import { loadLiveQuotes } from './liveQuotes';
import { fetchEntryBlocks, fetchEventRisk, fetchPlanClosures, livePlanCheck, sessionAfterPublish } from './planGuard';
import { fetchPlanEvents, fetchRescaledSincePlan } from './planEvents';
import { parsePythonJson } from './parsePythonJson';
import { runPython } from './pythonRunner';
import { fetchTradeFacts, type TradeFacts } from './tradeFacts';
import { rankLabel, type ShortlistRecord } from '../lib/shortlist';

/** shortlist.py PROTOCOL.windows and min_median_cr. */
const SESSIONS: Record<string, number> = { SWING: 5, POSITIONAL: 15 };
const JOINING_CR = 20;
const BUY = new Set(['Buy', 'Strong Buy']);

interface StoredPlace {
  symbol: string; timeframe: string; sector: string; joined: string; stop: number; target: number;
  priced_on: string; anchor: number; rank: number; of: number; left: string | null; reason: string | null;
}
interface StoredList { session: string; places: StoredPlace[] }

export interface ShortlistPlace {
  symbol: string; sector: string; timeframe: string;
  joined: string; isNew: boolean;
  /** Session number `day` of `days`, after which the plan ends. */
  day: number; days: number;
  stop: number; target: number;
  rank: number | null; of: number;
  livePrice: number | null; changePct: number | null;
  /** From the opening price it joined at to the latest price, before costs. Null until it has traded. */
  sinceJoinedPct: number | null;
  /** Reasons to look twice, in plain words. The stock stays on the list: the rules apply only on joining. */
  notes: string[];
  planEvents: string[]; reason: string | null;
  entryLow: number | null; entryHigh: number | null;
  screenersJson: string | null; screenerCount: number | null; engineCoverage: number | null; score: number | null;
  tradeFacts: TradeFacts | null;
}
export interface Shortlist {
  /** The session the list is for, and the newest ranking's. They differ when tonight's list was not made. */
  session: string | null; rankedFor: string | null; upToDate: boolean;
  places: ShortlistPlace[]; record: ShortlistRecord | null;
}

/** Job step after unified_ranker.py. The "do not enter" rule stays in planGuard.ts, so its answer is handed to the script. */
export async function updateShortlist(): Promise<void> {
  const ranked = await dbAll<{ symbol: string }>(
    `SELECT symbol FROM unified_recommendations WHERE computed_at = (SELECT max(computed_at) FROM unified_recommendations)`);
  const blocks = await fetchEntryBlocks(ranked.map((r) => r.symbol), { quotes: new Map(), marketOpen: false });
  await runPython('shortlist.py', ['--blocked', [...blocks.keys()].join(','), '--persist'], 3 * 60_000);
}

async function readStored() {
  const rows = await dbAll<{ list: string | null; record: string | null; ranked_for: string | null }>(
    `SELECT (SELECT value FROM app_settings WHERE key = 'shortlist') AS list,
            (SELECT value FROM app_settings WHERE key = 'shortlist_record') AS record,
            (SELECT substring(max(computed_at), 1, 10) FROM unified_recommendations) AS ranked_for`);
  const list = parsePythonJson<StoredList>(rows[0]?.list), rankedFor = rows[0]?.ranked_for ?? null;
  return { list, record: parsePythonJson<ShortlistRecord>(rows[0]?.record), rankedFor, upToDate: !!list && list.session === rankedFor };
}

/** The evening message waits for this: the ranking is committed about a minute before the list made from it. */
export async function shortlistIsUpToDate(): Promise<boolean> {
  return (await readStored()).upToDate;
}

export async function fetchShortlist(): Promise<Shortlist> {
  const { list, record, rankedFor, upToDate } = await readStored();
  const held = (list?.places ?? []).filter((p) => p.left == null);
  const base = { session: list?.session ?? null, rankedFor, upToDate, record };
  if (!list || !held.length) return { ...base, places: [] };

  const symbols = held.map((p) => p.symbol);
  const ph = symbols.map(() => '?').join(',');
  const from = held.map((p) => p.priced_on).sort()[0];
  const published = held.map((p) => ({ symbol: p.symbol, publishedAt: p.joined }));
  const [now, plans, bars, live, facts, rescaled] = await Promise.all([
    dbAll<{ symbol: string; rank: number; of: number; classification: string }>(
      `SELECT * FROM (SELECT symbol, classification, unified_score,
              (row_number() OVER (ORDER BY unified_score DESC, symbol))::int AS rank, (count(*) OVER ())::int AS of
         FROM unified_recommendations WHERE computed_at = (SELECT max(computed_at) FROM unified_recommendations)
          AND unified_score IS NOT NULL AND unified_score <> 'NaN'::float8) r WHERE symbol IN (${ph})`, symbols),
    dbAll<Record<string, any>>(
      `SELECT DISTINCT ON (r.symbol) r.symbol, r.valid_until, r.trade_reasoning, r.entry_zone_low, r.entry_zone_high, r.screener_names_json,
              r.bullish_screener_count, r.engine_coverage_count, r.unified_score
         FROM unified_recommendations r JOIN (VALUES ${held.map(() => '(?, ?)').join(', ')}) AS p(symbol, joined)
           ON r.symbol = p.symbol AND substring(r.computed_at, 1, 10) = p.joined
        ORDER BY r.symbol, r.computed_at DESC`, held.flatMap((p) => [p.symbol, p.joined])),
    dbAll<{ symbol: string; date: string; open: number | null; close: number | null }>(
      `SELECT symbol, CAST(date AS TEXT) AS date, open, close FROM stock_ohlcv
        WHERE symbol IN ('NIFTY50', ${ph}) AND date >= ? AND COALESCE(is_suspect, 0) = 0 ORDER BY date`, [...symbols, from]),
    loadLiveQuotes(),
    fetchTradeFacts(symbols),
    fetchRescaledSincePlan(published),
  ]);
  const barsOf = new Map<string, Map<string, { open: number | null; close: number | null }>>();
  for (const b of bars) {
    if (!barsOf.has(b.symbol)) barsOf.set(b.symbol, new Map());
    barsOf.get(b.symbol)!.set(b.date.slice(0, 10), b);
  }
  // A split or bonus rewrites the stored bars, so the published levels move with them (call_attribution.py price_basis).
  const levels = new Map(held.map((p) => {
    const f = (barsOf.get(p.symbol)?.get(p.priced_on)?.close ?? p.anchor) / p.anchor;
    const k = Math.abs(f - 1) > 0.04 ? f : 1;
    return [p.symbol, { k, stop: p.stop * k, target: p.target * k }];
  }));
  const moved = new Set([...rescaled].filter((s) => levels.get(s)?.k === 1));   // in force today, stored bars not rewritten yet
  const planOf = new Map(plans.map((r) => [r.symbol as string, r]));
  const [closures, blocks, news, events] = await Promise.all([
    fetchPlanClosures(held.map((p) => ({ symbol: p.symbol, publishedAt: p.joined, ...levels.get(p.symbol)! })), moved),
    fetchEntryBlocks(symbols, live),
    fetchEventRisk(published),
    fetchPlanEvents(held.map((p) => ({ symbol: p.symbol, validUntil: planOf.get(p.symbol)?.valid_until }))).catch((e) => {
      console.warn('[shortlist] plan events unavailable:', (e as Error).message);
      return new Map<string, string[]>();
    }),
  ]);
  const ranks = new Map(now.map((r) => [r.symbol, r]));
  const sessions = [...(barsOf.get('NIFTY50')?.keys() ?? [])];

  const places = held.map((p): ShortlistPlace => {
    const { stop, target } = levels.get(p.symbol)!;
    const plan = planOf.get(p.symbol), rank = ranks.get(p.symbol), quote = live.quotes.get(p.symbol), own = barsOf.get(p.symbol);
    const isNew = p.joined === list.session, fact = facts.get(p.symbol) ?? null, traded = fact?.medianTradedCr ?? null;
    const zone = (v: unknown) => (isNew && Number(v) > 0 ? Number(v) : null);
    const entryLow = zone(plan?.entry_zone_low), entryHigh = zone(plan?.entry_zone_high);
    const check = (sessionAfterPublish(p.joined, live) ? livePlanCheck({ entryLow, entryHigh, stop, target }, quote, moved.has(p.symbol)) : null)
      ?? closures.get(p.symbol) ?? null;
    const entry = own?.get(p.joined)?.open ?? null;
    const price = quote?.price ?? [...(own?.values() ?? [])].at(-1)?.close ?? null;
    const notes = [
      check?.invalidated ? check.label : null,
      blocks.get(p.symbol)?.label ?? null,
      !rank ? 'No longer in the ranking' : !BUY.has(rank.classification) ? `No longer ranked a Buy (${rankLabel(rank.rank, rank.of)})` : null,
      traded != null && traded < JOINING_CR ? `Now trades ₹${traded} crore a day, under the ₹${JOINING_CR} crore needed to join` : null,
      ...(news.get(p.symbol) ?? []).map((title) => `News since it joined: ${title}`),
    ].filter((x): x is string => !!x);
    return {
      symbol: p.symbol, sector: p.sector, timeframe: p.timeframe, joined: p.joined, isNew,
      day: sessions.filter((d) => d >= p.joined && d < list.session).length + 1, days: SESSIONS[p.timeframe] ?? 0,
      stop, target, rank: rank?.rank ?? null, of: rank?.of ?? p.of,
      livePrice: price, changePct: quote?.changePct ?? null,
      sinceJoinedPct: entry && price && !moved.has(p.symbol) ? (price / entry - 1) * 100 : null,
      notes, planEvents: events.get(p.symbol) ?? [], reason: plan?.trade_reasoning ?? null, entryLow, entryHigh,
      screenersJson: plan?.screener_names_json ?? null, screenerCount: plan?.bullish_screener_count ?? null,
      engineCoverage: plan?.engine_coverage_count ?? null, score: plan?.unified_score ?? null, tradeFacts: fact,
    };
  });
  return { ...base, places };
}
