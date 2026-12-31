/**
 * Intraday alerts for published plans that today's session has invalidated (AF-20261119-21).
 *
 * Runs inside the 15-minute intraday pipeline (market hours only). Sends one Telegram message listing
 * plans that newly opened below their stop, touched the stop or target, opened above the entry zone
 * and never came back, or got high-impact bearish news after publication. Older still-open picks
 * (WATCHED_PLANS_SQL) report only stop and target touches, labelled with their plan date. Each (symbol, state) is
 * sent at most once per IST day, and each headline once in 30 days (AF-20261224-63). Report only: nothing here changes a score.
 */
import { NOT_SAME_DAY_SQL } from '../lib/shortlist';
import { dbAll, dbGet, dbRun } from './dbAsync';
import { loadLiveQuotes } from './liveQuotes';
import { fetchRescaledSincePlan } from './planEvents';
import { fetchEntryBlocks, fetchEventRisk, livePlanCheck, planLevels, sessionAfterPublish } from './planGuard';
import { sanitizeMarkdown, telegramService } from './telegramService';

const IST_MS = 19_800_000;
const KEY_PREFIX = 'plan_guard_alerted:';

interface PlanRow {
  symbol: string; computed_at: unknown; generated_at: unknown; entry_zone_low: number | null; entry_zone_high: number | null;
  stop_loss: number | null; target_1: number | null; current: boolean;
}

/**
 * Every top-tier Buy published in the last 30 days (top 60 of its own run, the tier Best Picks and the
 * evening digest publish), latest plan per stock, still inside valid_until and not yet through its stop
 * or target after publication (generated_at: a run dated D is published the evening before D, so D's
 * own session counts). Watching only today's top 60 left a stock that dropped out
 * of the list unwatched while its published plan was still open (AF-20261217-05). `current` marks the
 * latest run; today's touches are judged from the live quote, not from stored bars.
 */
export const WATCHED_PLANS_SQL = `
  WITH tiers AS (
    SELECT symbol, computed_at, generated_at, entry_zone_low, entry_zone_high, stop_loss, target_1, valid_until, unified_score,
           ROW_NUMBER() OVER (PARTITION BY computed_at ORDER BY unified_score DESC) AS rn
      FROM unified_recommendations
     WHERE computed_at::date >= (SELECT MAX(computed_at) FROM unified_recommendations)::date - 30
       AND classification IN ('Buy', 'Strong Buy') AND ${NOT_SAME_DAY_SQL} AND conviction_level IN ('S_ELITE', 'A_HIGH')),
  latest AS (SELECT DISTINCT ON (symbol) * FROM tiers WHERE rn <= 60 ORDER BY symbol, computed_at DESC)
  SELECT l.symbol, l.computed_at, l.generated_at, l.entry_zone_low, l.entry_zone_high, l.stop_loss, l.target_1, l.unified_score,
         l.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations) AS current
    FROM latest l
   WHERE (l.valid_until IS NULL OR l.valid_until >= now())
     AND NOT EXISTS (
       SELECT 1 FROM intraday_ohlcv b
        WHERE b.symbol = l.symbol
          AND b.datetime > COALESCE(l.generated_at, l.computed_at::date::timestamp AT TIME ZONE 'Asia/Kolkata')
          AND b.datetime < ((now() AT TIME ZONE 'Asia/Kolkata')::date::timestamp AT TIME ZONE 'Asia/Kolkata')
          AND (b.low <= l.stop_loss OR b.high >= l.target_1))`;

const OLDER_PLAN_STATES = new Set(['PRICE_SCALE_CHANGED', 'GAPPED_BELOW_STOP', 'STOP_HIT', 'STOP_AND_TARGET_TOUCHED', 'TARGET_HIT']);

/** A repost often adds only " - Publisher" to the headline (AF-20261223-41). */
const sameAlert = (a: string, b: string) => a === b || a.startsWith(`${b} - `) || b.startsWith(`${a} - `);

/** Pure: the alert lines not yet sent today, and the updated sent-set. */
export function newAlertLines(
  items: Array<{ key: string; line: string }>, alreadySent: string[],
): { lines: string[]; sent: string[] } {
  const seen = new Set(alreadySent);
  const lines: string[] = [];
  for (const it of items) {
    if ([...seen].some((k) => sameAlert(k, it.key))) continue;
    seen.add(it.key);
    lines.push(it.line);
  }
  return { lines, sent: [...seen] };
}

export interface OpenActionablePick {
  symbol: string;
  price: number;
  entryLow: number | null;
  entryHigh: number | null;
  stop: number | null;
  target: number | null;
  state: 'IN_ENTRY_ZONE' | 'BELOW_ENTRY';
}

/** Pure: once-per-day 09:30 IST summary of top published Buy plans trading inside/below entry zone. */
export function formatOpenActionableSummary(picks: OpenActionablePick[], istDate: string): string | null {
  if (!picks.length) return null;
  const lines = picks.slice(0, 10).map((p) => {
    const status = p.state === 'IN_ENTRY_ZONE' ? 'in entry zone' : 'below entry, above stop';
    const zone = p.entryLow != null && p.entryHigh != null
      ? `${p.entryLow.toFixed(2)}–${p.entryHigh.toFixed(2)}`
      : (p.entryLow ?? p.entryHigh)?.toFixed(2) ?? 'n/a';
    const sl = p.stop != null ? p.stop.toFixed(2) : 'n/a';
    const tgt = p.target != null ? p.target.toFixed(2) : 'n/a';
    return `• *${sanitizeMarkdown(p.symbol)}* ₹${p.price.toFixed(2)} (${status}) — Zone ${zone} · SL ${sl} · Target ${tgt}`;
  });
  return [
    `🔔 *Market-Open Actionable Check* — ${istDate}`,
    ...lines,
    '_Filtered from top published plans using live quotes; nothing here re-scores a stock._',
  ].join('\n');
}

export async function sendPlanGuardAlerts(now: Date = new Date()): Promise<{ skipped?: string; sent: number }> {
  const live = await loadLiveQuotes();
  const plans = await dbAll<PlanRow>(`SELECT * FROM (${WATCHED_PLANS_SQL}) w ORDER BY current DESC, unified_score DESC`);
  if (!plans.length) return { skipped: 'no published plans', sent: 0 };
  const newest = plans.map((p) => String(p.computed_at)).sort().at(-1);
  if (!sessionAfterPublish(newest, live)) return { skipped: 'no live session since publication', sent: 0 };

  const published = plans.map((p) => ({ symbol: p.symbol, publishedAt: p.generated_at ?? p.computed_at }));
  const risk = await fetchEventRisk(published);
  const rescaled = await fetchRescaledSincePlan(published, now);
  const blocks = await fetchEntryBlocks(plans.map((p) => p.symbol), live);
  const items: Array<{ key: string; line: string }> = [];
  const openActionable: OpenActionablePick[] = [];
  for (const p of plans) {
    const quote = live.quotes.get(p.symbol);
    const levels = planLevels(p as unknown as Record<string, unknown>);
    const check = livePlanCheck(levels, quote, rescaled.has(p.symbol));
    if (check?.invalidated && (p.current || OLDER_PLAN_STATES.has(check.state))) {
      const px = quote?.price != null ? ` (₹${quote.price})` : '';
      const of = p.current ? '' : ` (plan of ${String(p.computed_at).slice(0, 10)})`;
      items.push({ key: `${p.symbol}:${check.state}`, line: `• *${sanitizeMarkdown(p.symbol)}* ${sanitizeMarkdown(check.label)}${of}${px}` });
    } else if (p.current && check && !blocks.has(p.symbol) && quote?.price != null && (check.state === 'IN_ENTRY_ZONE' || check.state === 'BELOW_ENTRY')) {
      openActionable.push({
        symbol: p.symbol,
        price: quote.price,
        entryLow: levels.entryLow,
        entryHigh: levels.entryHigh,
        stop: levels.stop,
        target: levels.target,
        state: check.state,
      });
    }
    for (const h of risk.get(p.symbol) ?? []) {
      const of = p.current ? '' : ` (plan of ${String(p.computed_at).slice(0, 10)})`;
      items.push({ key: `${p.symbol}:news:${h}`, line: `• *${sanitizeMarkdown(p.symbol)}*${of} news since plan: ${sanitizeMarkdown(h)}` });
    }
  }

  const istNow = new Date(now.getTime() + IST_MS);
  const istDate = istNow.toISOString().slice(0, 10);
  const istMinutes = istNow.getUTCHours() * 60 + istNow.getUTCMinutes();
  const key = KEY_PREFIX + istDate;
  const row = await dbGet<{ value: string }>('SELECT value FROM app_settings WHERE key = ?', [key]);
  let already: string[] = [];
  try { already = row?.value ? JSON.parse(row.value) : []; } catch { already = []; }
  const seenList = Array.isArray(already) ? already : [];
  // A plan stays watched for days, so its old headlines came back every morning. "<Company>: NSE
  // Announcements" is the title of every filing, so the same title on a later day is new news.
  const earlier = (await dbAll<{ value: string }>(
    'SELECT value FROM app_settings WHERE key >= ? AND key < ?',
    [KEY_PREFIX + new Date(istNow.getTime() - 30 * 86_400_000).toISOString().slice(0, 10), key],
  )).flatMap((r) => { try { return JSON.parse(r.value) as string[]; } catch { return []; } })
    .filter((k) => k.includes(':news:') && !k.endsWith(': NSE Announcements'));
  const { lines, sent: seen } = newAlertLines(items, [...seenList, ...earlier]);
  const carried = new Set(earlier);
  const sent = seen.filter((k) => !carried.has(k));

  // A key is stored only once Telegram accepted its message, so a refused alert goes out on the next run.
  let totalSent = 0;
  let stored = seenList;
  // Send the Market-Open Actionable Check once per day during the 09:15-10:15 IST opening window.
  if (istMinutes >= 9 * 60 + 15 && istMinutes <= 10 * 60 + 15 && !stored.includes('open_summary')) {
    const summaryMsg = formatOpenActionableSummary(openActionable, istDate);
    if (summaryMsg && await telegramService.sendMarkdownMessage(summaryMsg)) {
      stored = [...stored, 'open_summary'];
      totalSent += openActionable.length;
    }
  }

  if (lines.length && await telegramService.sendMarkdownMessage(
    ['⚠️ *Published plans changed in today\'s session*', ...lines,
     '_Plan levels are the published ones; nothing here re-scores a stock._'].join('\n'),
  )) {
    stored = [...new Set([...stored, ...sent])];
    totalSent += lines.length;
  }

  if (stored !== seenList) {
    await dbRun(
      'INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value',
      [key, JSON.stringify(stored)],
    );
  }
  return { sent: totalSent };
}
