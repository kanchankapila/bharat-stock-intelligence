/**
 * telegramRecommendations.ts — builds the daily stock-recommendation digest sent to Telegram.
 *
 * Replaces the per-signal alert path in websocketService.ts, which was gated on
 * `signalType === 'BUY' && confidence >= 85`. That gate became unreachable on 2026-07-12 when
 * commit 0609a49 ("demote LLM from signal generator to explainer") swapped the LLM's
 * self-reported confidence (85-98) for the quant win_probability (max 0.406 across the
 * universe today) -- the last alert fired on 2026-07-18 and nothing has been sent since.
 *
 * Reads the canonical ranking tables rather than individual signals:
 *   - the Shortlist (shortlist.ts, decided after unified_ranker.py) -> swing / positional picks
 *   - intraday_recommendations (intraday_ranker.py, every 15m) -> intraday picks
 *
 * Every pick carries its horizon, the reason it was selected, and the screeners it appears in.
 */
import { dbAll } from './dbAsync';
import { telegramService, sanitizeMarkdown } from './telegramService';
import { normaliseHorizon, type CanonicalHorizon } from './horizon';
import { parsePythonJson } from './parsePythonJson';
import { fetchEntryBlocks } from './planGuard';
import { loadLiveQuotes } from './liveQuotes';
import { fetchShortlist, type Shortlist } from './shortlist';
import { deriveCallState, type ForwardTestReport } from '../lib/callState';
import { SHORTLIST_NAME, plainRating, rankLabel, recordLine } from '../lib/shortlist';
export { normaliseHorizon } from './horizon';

/** Picks shown per horizon. Telegram caps a message at 4096 chars; see splitForTelegram. */
export const MAX_PICKS_PER_HORIZON = 5;
/** Screener names listed per pick before overflow is summarised as "+N more". */
export const MAX_SCREENERS_PER_PICK = 4;

export type Horizon = CanonicalHorizon;

export interface Pick {
  symbol: string;
  horizon: Horizon;
  action: string;
  /** Place in the full ranking, shown instead of the label. Null when the stock has left the ranking. */
  rank?: number | null;
  of?: number | null;
  /** Set for a Shortlist stock that joined on an earlier session. */
  running?: { day: number; days: number; sinceJoinedPct: number | null } | null;
  score: number | null;
  conviction: string | null;
  entry: number | null;
  /** Top of the entry zone; the ranker computes risk_reward from it (worst fill). */
  entryHigh?: number | null;
  stopLoss: number | null;
  target: number | null;
  riskReward: number | null;
  sector: string | null;
  reason: string | null;
  screeners: string[];
  screenerCount: number;
  engineCoverage: number | null;
  executionWarning?: string | null;
  /** Ex-dates / F&O expiry scheduled before the plan expires (AF-20261117-14). */
  planEvents?: string[];
  source: 'unified' | 'intraday';
}

export interface DigestData {
  date: string;
  regime: string | null;
  /** The Shortlist. */
  longTerm: Pick[];
  shortlistNote?: string | null;
  shortlistRecord?: string;
  intraday: Pick[];
  intradayGated: boolean;
  intradayGateReason: string | null;
  totalBuys: number;
  call: ReturnType<typeof deriveCallState>;
}

/**
 * Horizon labels. `unified_recommendations.timeframe` is inherited from whichever source
 * supplied the entry/target levels (confluence_signals.suggested_timeframe or
 * recommendation_log.timeframe), so it carries the vendor's own casing -- normalise it.
 */
const HORIZON_LABEL: Record<Horizon, string> = {
  INTRADAY: 'INTRADAY (same session)',
  SWING: 'SWING (days to weeks)',
  // Canonical outcome/expiry contracts grade POSITIONAL at 15 trading sessions. Calling this
  // "months" advertised a horizon the platform neither predicts nor keeps alive.
  POSITIONAL: 'POSITIONAL (up to 15 sessions)',
};

/**
 * Every source spelling of each horizon, folded onto the three canonical buckets.
 * AF-20261001-06: the platform carried FIVE unmapped horizon vocabularies (confluence
 * {INTRADAY,SWING,POSITIONAL}, recommendation_log {long_term}, technical_signals
 * {'Positional (2-4W)','Swing (3-7D)'}, the screener catalog {intraday,short_term,long_term},
 * and the grading horizons). Mirrors `_TIMEFRAME_ALIASES` in unified_ranker.py -- keep the two
 * in step, they normalise the same column from opposite ends of the pipeline.
 *
 * The bug this fixes here specifically: everything unrecognised used to fall through to
 * 'POSITIONAL', so 'short_term' and 'Swing (3-7D)' -- week-scale ideas -- were labelled
 * months-scale in the Telegram digest. Conservative-by-default is right for an UNKNOWN value,
 * wrong for a known synonym.
 */
export { sanitizeMarkdown } from './telegramService';

function parseScreeners(json: string | null | undefined): { names: string[]; count: number } {
  if (!json) return { names: [], count: 0 };
  try {
    const parsed = JSON.parse(json);
    const bull: string[] = Array.isArray(parsed?.bull_screeners) ? parsed.bull_screeners : [];
    const cleaned = bull.map((s) => sanitizeMarkdown(s)).filter(Boolean);
    return { names: cleaned, count: cleaned.length };
  } catch {
    return { names: [], count: 0 };
  }
}

/** Truncate on a word boundary so a reason never ends mid-word ("...with a PE ratio o"). */
export function truncateWords(text: string, max: number): string {
  if (text.length <= max) return text;
  const cut = text.slice(0, max);
  const lastSpace = cut.lastIndexOf(' ');
  return `${(lastSpace > max * 0.6 ? cut.slice(0, lastSpace) : cut).replace(/[.,;:\s]+$/, '')}...`;
}

function fmtPrice(v: number | null): string {
  if (v == null || !Number.isFinite(v)) return 'n/a';
  return `${v.toFixed(2)}`;
}

/** Older stored narratives can mix bearish names into bullish examples or be raw JSON. */
function safePickReason(reason: string | null): string | null {
  if (!reason || /^\s*\[?\s*\{/.test(reason)) return null;
  const example = /\b\d+\s+bullish scanners?\s*\(/gi;
  let match: RegExpExecArray | null;
  while ((match = example.exec(reason)) !== null) {
    const open = example.lastIndex - 1;
    let depth = 1;
    let end = open + 1;
    while (end < reason.length && depth > 0) {
      if (reason[end] === '(') depth++;
      if (reason[end] === ')') depth--;
      end++;
    }
    if (depth !== 0) return null;
    reason = reason.slice(0, open).trimEnd() + reason.slice(end);
    example.lastIndex = match.index;
  }
  return reason;
}

/**
 * Rows the ranker classifies as actionable. `unified_ranker._classify` emits title-case
 * labels ('Strong Buy'/'Buy'), NOT the SCREAMING_CASE enum the table's name suggests --
 * querying for 'BUY' silently returns nothing.
 */
const BUY_CLASSIFICATIONS = ['Strong Buy', 'Buy'];

// The latest-day filter below stays on the bare computed_at column: wrapped in substring() it cannot
// use idx_ur_date_score and read the whole table (up to 31 s per call, 2026-12-22).

/** The Shortlist as message picks: the same stocks, plans and notes as the pages (AF-20261231-03). */
export function shortlistPicks(list: Shortlist): Pick[] {
  return list.places.map((p) => {
    const scr = parseScreeners(p.screenersJson);
    return {
      symbol: p.symbol,
      horizon: normaliseHorizon(p.timeframe),
      action: 'Buy',
      rank: p.rank,
      of: p.of,
      running: p.isNew ? null : { day: p.day, days: p.days, sinceJoinedPct: p.sinceJoinedPct },
      score: null,
      conviction: null,
      entry: p.entryLow,
      entryHigh: p.entryHigh,
      stopLoss: p.stop,
      target: p.target,
      riskReward: null,
      sector: p.sector,
      reason: p.reason,
      screeners: scr.names,
      screenerCount: p.screenerCount ?? scr.count,
      engineCoverage: p.engineCoverage,
      executionWarning: p.notes.join(' · ') || null,
      planEvents: p.planEvents,
      source: 'unified' as const,
    };
  });
}

/** Said in the message whenever the list is not tonight's, so an old list is never read as a new one. */
export function shortlistNote(list: { session: string | null; rankedFor: string | null; upToDate: boolean }): string | null {
  if (list.upToDate) return null;
  return list.session
    ? `The Shortlist was not updated for ${list.rankedFor ?? 'the latest ranking'}. Below is the list made for ${list.session}.`
    : 'The Shortlist has not been made yet.';
}

/**
 * Intraday-horizon picks from the unified ranker (`timeframe = 'INTRADAY'`, inherited from
 * whichever source supplied the levels). A separate engine from intraday_ranker.py, so its
 * emission gate does not apply -- but they are labelled by source in the digest so the two
 * are never conflated. Without this they would be dropped entirely: excluded from the
 * multi-day section for being intraday, and invisible to the intraday-engine query.
 */
export async function fetchUnifiedIntradayPicks(limit = MAX_PICKS_PER_HORIZON): Promise<Pick[]> {
  const rows = await dbAll<any>(
    `SELECT * FROM (
       SELECT symbol, unified_score, conviction_level, classification, timeframe, valid_until,
              entry_zone_low, entry_zone_high, stop_loss, target_1, risk_reward, sector,
              trade_reasoning, screener_names_json, engine_coverage_count, bullish_screener_count,
              (row_number() OVER (ORDER BY NULLIF(unified_score, 'NaN'::float8) DESC NULLS LAST, symbol))::int AS rank, (count(*) OVER ())::int AS of
         FROM unified_recommendations
        WHERE computed_at >= (SELECT substring(max(computed_at), 1, 10) FROM unified_recommendations)) r
      WHERE classification IN (?, ?)
        AND valid_until > CURRENT_TIMESTAMP
        AND upper(timeframe) = 'INTRADAY'
      ORDER BY unified_score DESC
      LIMIT ?`,
    [...BUY_CLASSIFICATIONS, limit],
  );
  const blocks = await fetchEntryBlocks(rows.map((r) => r.symbol), await loadLiveQuotes());
  return rows.map((r) => {
    const scr = parseScreeners(r.screener_names_json);
    return {
      symbol: r.symbol,
      horizon: 'INTRADAY' as const,
      action: r.classification,
      rank: r.rank ?? null,
      of: r.of ?? null,
      score: r.unified_score,
      conviction: r.conviction_level,
      entry: r.entry_zone_low,
      entryHigh: r.entry_zone_high,
      stopLoss: r.stop_loss,
      target: r.target_1,
      riskReward: r.risk_reward,
      sector: r.sector,
      reason: r.trade_reasoning,
      screeners: scr.names,
      screenerCount: r.bullish_screener_count ?? scr.count,
      engineCoverage: r.engine_coverage_count,
      executionWarning: blocks.get(r.symbol)?.label ?? null,
      source: 'unified' as const,
    };
  });
}

/**
 * Intraday picks come from the dedicated intraday engine. That engine downgrades every Buy to
 * Hold while its emission gate is closed (its own trailing realised PnL is not positive), so
 * filtering on Buy here inherits the gate rather than re-deriving it -- there is no way for
 * this digest to publish an intraday call the engine itself has suppressed.
 */
export async function fetchIntradayPicks(
  limit = MAX_PICKS_PER_HORIZON,
  onlyDate?: string,
): Promise<Pick[]> {
  const rows = await dbAll<any>(
    `SELECT symbol, intraday_score, conviction_level, classification, cmp, entry_price,
            stop_loss, target_1, risk_reward, reasoning, bullish_count
       FROM intraday_recommendations
      WHERE substring(computed_at, 1, 10) = ${onlyDate ? '?' : `(
              SELECT max(substring(computed_at, 1, 10)) FROM intraday_recommendations)`}
        AND classification IN (?, ?)
      ORDER BY intraday_score DESC
      LIMIT ?`,
    [...(onlyDate ? [onlyDate] : []), ...BUY_CLASSIFICATIONS, limit],
  );
  return rows.map((r) => ({
    symbol: r.symbol,
    horizon: 'INTRADAY' as const,
    action: r.classification,
    score: r.intraday_score,
    conviction: r.conviction_level,
    entry: r.entry_price ?? r.cmp,
    stopLoss: r.stop_loss,
    target: r.target_1,
    riskReward: r.risk_reward,
    sector: null,
    reason: r.reasoning,
    screeners: [],
    screenerCount: r.bullish_count ?? 0,
    engineCoverage: null,
    source: 'intraday' as const,
  }));
}

/**
 * Detect the closed gate from what the engine already writes, rather than recomputing the
 * trailing-PnL check here (two implementations of the same rule would drift).
 */
export async function fetchIntradayGateState(onlyDate?: string): Promise<{ gated: boolean; reason: string | null }> {
  const row = await dbAll<any>(
    `SELECT reasoning FROM intraday_recommendations
      WHERE substring(computed_at, 1, 10) = ${onlyDate ? '?' : `(
              SELECT max(substring(computed_at, 1, 10)) FROM intraday_recommendations)`}
        AND reasoning LIKE ?
      LIMIT 1`,
    [...(onlyDate ? [onlyDate] : []), '%EMISSION GATED%'],
  );
  if (row.length === 0) return { gated: false, reason: null };
  return {
    gated: true,
    reason: "the intraday engine's trailing realised edge is not positive",
  };
}

/** The web page's verdict rule. An honesty read must not stop the send, and unread means unproven. */
export async function fetchCallState(): Promise<DigestData['call']> {
  try {
    const rows = await dbAll<{ value: string | null }>(`SELECT value FROM app_settings WHERE key = 'forward_test_report'`);
    return deriveCallState(parsePythonJson<ForwardTestReport>(rows[0]?.value));
  } catch (e) {
    console.warn('[TelegramRecs] forward test snapshot unavailable:', (e as Error).message);
    return deriveCallState(null);
  }
}

/**
 * Which rows of the dedicated intraday engine a send may carry. The engine's rows are only
 * actionable on the session they were ranked for, so:
 *   'today'  -- the pre-open send: only the run the 07:50 IST intraday-preopen job wrote today.
 *   'none'   -- the post-close digest: every engine row is from a session that has already ended.
 *   'latest' -- legacy/preview behaviour (most recent session, whatever it was).
 */
export type EngineIntradayMode = 'today' | 'none' | 'latest';

function istDate(now = Date.now()): string {
  return new Date(now + 5.5 * 3600_000).toISOString().slice(0, 10);
}

export async function buildRecommendationsDigest(
  opts: { engineIntraday?: EngineIntradayMode } = {},
): Promise<DigestData> {
  const mode = opts.engineIntraday ?? 'latest';
  const onlyDate = mode === 'today' ? istDate() : undefined;
  const [shortlist, engineIntraday, unifiedIntraday, engineGate, call] = await Promise.all([
    fetchShortlist(),
    mode === 'none' ? Promise.resolve([] as Pick[]) : fetchIntradayPicks(MAX_PICKS_PER_HORIZON, onlyDate),
    fetchUnifiedIntradayPicks(),
    mode === 'none' ? Promise.resolve({ gated: false, reason: null }) : fetchIntradayGateState(onlyDate),
    fetchCallState(),
  ]);
  let gate = engineGate;
  if (mode === 'today' && engineIntraday.length === 0 && !engineGate.gated) {
    const ran = await dbAll<any>(
      `SELECT 1 FROM intraday_recommendations WHERE substring(computed_at, 1, 10) = ? LIMIT 1`, [onlyDate],
    );
    if (ran.length === 0) {
      gate = { gated: true, reason: "today's pre-open intraday ranking did not run" };
    }
  }

  // Dedicated intraday engine first, then top up from the unified ranker's intraday-horizon
  // rows (skipping any symbol already present) so the section is never silently empty while
  // real intraday-tagged picks exist.
  const seen = new Set(engineIntraday.map((p) => p.symbol));
  const intraday = [
    ...engineIntraday,
    ...unifiedIntraday.filter((p) => !seen.has(p.symbol)),
  ].slice(0, MAX_PICKS_PER_HORIZON);

  const meta = await dbAll<any>(
    `SELECT max(substring(computed_at, 1, 10)) AS d,
            max(regime) AS regime,
            count(*) FILTER (WHERE classification IN ('Strong Buy', 'Buy')) AS buys
       FROM unified_recommendations
      WHERE computed_at >= (SELECT substring(max(computed_at), 1, 10) FROM unified_recommendations)`,
  );

  return {
    date: meta[0]?.d ?? new Date().toISOString().slice(0, 10),
    regime: meta[0]?.regime ?? null,
    longTerm: shortlistPicks(shortlist),
    shortlistNote: shortlistNote(shortlist),
    shortlistRecord: recordLine(shortlist.record),
    intraday,
    intradayGated: gate.gated,
    intradayGateReason: gate.reason,
    totalBuys: Number(meta[0]?.buys ?? 0),
    call,
  };
}

function renderPick(p: Pick, idx: number): string {
  const lines: string[] = [];
  const sector = p.sector && p.sector !== 'Unknown' ? ` · ${sanitizeMarkdown(p.sector)}` : '';
  lines.push(`*${idx}. ${sanitizeMarkdown(p.symbol)}* — ${p.of ? rankLabel(p.rank, p.of) : plainRating(p.action)}${sector}`);
  lines.push(`🕒 Horizon: *${HORIZON_LABEL[p.horizon]}*`);

  const scoreBits: string[] = [];
  if (p.score != null && Number.isFinite(p.score)) scoreBits.push(`Score ${p.score.toFixed(1)}/100`);
  if (p.conviction) scoreBits.push(`Conviction ${sanitizeMarkdown(p.conviction)}`);
  if (p.engineCoverage != null) scoreBits.push(`${p.engineCoverage} contributing engines`);
  if (scoreBits.length) lines.push(`📊 ${scoreBits.join(' · ')}`);

  if (p.executionWarning) lines.push(`⚠️ ${sanitizeMarkdown(p.executionWarning)}`);
  if (p.planEvents?.length) lines.push(`📅 Before this plan expires: ${sanitizeMarkdown(p.planEvents.join(' · '))}`);

  if (p.entry != null || p.stopLoss != null || p.target != null) {
    const zone = p.entryHigh != null && p.entry != null && p.entryHigh > p.entry;
    const rr = p.riskReward != null && Number.isFinite(p.riskReward)
      ? ` · R:R ${p.riskReward.toFixed(2)}${zone ? ` (from ${fmtPrice(p.entryHigh!)})` : ''}`
      : '';
    const entry = zone ? `${fmtPrice(p.entry)}–${fmtPrice(p.entryHigh!)}` : fmtPrice(p.entry);
    lines.push(`💰 Entry ${entry} · SL ${fmtPrice(p.stopLoss)} · Target ${fmtPrice(p.target)}${rr}`);
  }

  // The narrative's count is confluence's own scoring set; the screener line uses the ranker's
  // catalog count. Quote one number per message: the list's (AUROPHARMA read 43 beside 57).
  const reason = safePickReason(p.reason)
    ?.replace(/\b\d+(\s+bullish scanners?)\b/i, (m, rest) => (p.screenerCount > 0 ? `${p.screenerCount}${rest}` : m));
  if (reason) lines.push(`💡 Why: _${truncateWords(sanitizeMarkdown(reason), 320)}_`);

  if (p.screeners.length) {
    const shown = p.screeners.slice(0, MAX_SCREENERS_PER_PICK);
    const extra = p.screenerCount - shown.length;
    lines.push(`🔎 Screeners: ${shown.join('; ')}${extra > 0 ? ` (+${extra} more)` : ''}`);
  } else if (p.screenerCount > 0) {
    lines.push(`🔎 Screeners: ${p.screenerCount} bullish matches`);
  }

  return lines.join('\n');
}

/** A stock already on the list: where it stands, without repeating why it joined. */
function renderRunning(p: Pick): string {
  const r = p.running!;
  const move = r.sinceJoinedPct == null ? '' : ` · ${r.sinceJoinedPct >= 0 ? '+' : ''}${r.sinceJoinedPct.toFixed(1)}% since it joined`;
  return [
    `*${sanitizeMarkdown(p.symbol)}* — session ${r.day} of ${r.days}${move}`,
    `SL ${fmtPrice(p.stopLoss)} · Target ${fmtPrice(p.target)} · ${rankLabel(p.rank, p.of)}`,
    ...(p.executionWarning ? [`⚠️ ${sanitizeMarkdown(p.executionWarning)}`] : []),
    ...(p.planEvents?.length ? [`📅 Before this plan expires: ${sanitizeMarkdown(p.planEvents.join(' · '))}`] : []),
  ].join('\n');
}

export function renderDigest(d: DigestData): string {
  const out: string[] = [];
  out.push(`📈 *BHARAT STOCK INTELLIGENCE — ${d.call.state === 'EDGE' ? 'DAILY PICKS' : 'DAILY WATCH-LIST'}*`);
  out.push(`_${d.date}${d.regime ? ` · Market regime: ${sanitizeMarkdown(d.regime)}` : ''}_`);
  out.push(`_${sanitizeMarkdown(d.call.message)}_`);

  out.push(`\n━━━━━━━━━━━━━━━━━━━━\n*📋 ${SHORTLIST_NAME.toUpperCase()}*`);
  if (d.shortlistNote) out.push(`⚠️ ${sanitizeMarkdown(d.shortlistNote)}`);
  const running = d.longTerm.filter((p) => p.running), fresh = d.longTerm.filter((p) => !p.running);
  if (d.longTerm.length === 0) {
    out.push('_No stock is on the list today._');
  } else {
    out.push('_The same list is on the home page, Alpha and Best Picks. Each stock stays until its stop, its target or its last session._');
  }
  if (fresh.length) out.push('*New today*');
  fresh.forEach((p, i) => out.push(renderPick(p, i + 1)));
  if (running.length) out.push('*Still running*');
  running.forEach((p) => out.push(renderRunning(p)));
  if (d.shortlistRecord) out.push(`_${sanitizeMarkdown(d.shortlistRecord)}_`);

  out.push('\n━━━━━━━━━━━━━━━━━━━━\n*⚡ TODAY ONLY (same-day calls)*');
  if (d.intraday.length > 0) {
    if (d.intradayGated) {
      // Be explicit about provenance: the dedicated intraday engine is suppressed, so these
      // are the unified ranker's intraday-horizon picks — a different engine, not a bypass.
      // Their entry levels come from confluence_signals, which only computes pre-open and
      // in the evening (gated off during market hours since 2026-08-05) and is never
      // refreshed once trading starts — so "Entry" here can be a stale pre-market price by
      // the time this is read mid-session. Say so rather than let it look like a live quote.
      out.push(`_Dedicated intraday engine is paused (${d.intradayGateReason}). Below are the unified ranker's intraday-horizon picks — their entry levels are anchored on the previous session's close and do not update once trading begins; check a live quote before acting._`);
    }
    d.intraday.forEach((p, i) => out.push(renderPick(p, i + 1)));
  } else if (d.intradayGated) {
    // Say why, rather than showing an unexplained empty section. Publishing intraday calls
    // the engine has measured as negative-expectancy would be worse than publishing none.
    out.push(`_No intraday calls published — ${d.intradayGateReason}, so the engine is holding fire._`);
  } else {
    out.push('_No qualifying intraday picks in the latest scan._');
  }

  out.push('\n━━━━━━━━━━━━━━━━━━━━');
  out.push(`_${d.totalBuys} buy-rated stocks in today's full ranking._`);
  out.push('_The Buy rating is a relative rank, not a calibrated win probability._');
  out.push('_Research output, not investment advice. Verify before trading._');
  return out.join('\n\n');
}

/**
 * Telegram rejects messages over 4096 chars. Split on the blank-line boundaries the renderer
 * already produces so a pick is never cut in half.
 */
export function splitForTelegram(text: string, limit = 3900): string[] {
  if (text.length <= limit) return [text];
  const blocks = text.split('\n\n');
  const chunks: string[] = [];
  let cur = '';
  for (const b of blocks) {
    if (cur && cur.length + b.length + 2 > limit) {
      chunks.push(cur);
      cur = b;
    } else {
      cur = cur ? `${cur}\n\n${b}` : b;
    }
  }
  if (cur) chunks.push(cur);
  return chunks;
}

export async function sendRecommendationsDigest(
  opts: { engineIntraday?: EngineIntradayMode } = {},
): Promise<{ sent: boolean; picks: number }> {
  const data = await buildRecommendationsDigest(opts);
  const picks = data.longTerm.length + data.intraday.length;

  if (picks === 0 && !data.intradayGated) {
    // Nothing to say and no gate to explain -- stay quiet rather than send an empty digest.
    console.log('[TelegramRecs] No picks and no gate to report; skipping send.');
    return { sent: false, picks: 0 };
  }

  const chunks = splitForTelegram(renderDigest(data));
  let allOk = true;
  for (const chunk of chunks) {
    const ok = await telegramService.sendMarkdownMessage(chunk);
    if (!ok) allOk = false;
  }
  console.log(`[TelegramRecs] Sent ${chunks.length} message(s) with ${picks} picks (ok=${allOk})`);
  return { sent: allOk, picks };
}
