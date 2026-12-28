/**
 * BullMQ queues & workers
 *
 * Two queues:
 *   stock-refresh  – repeatable job every 5 min, refreshes all NSE live prices
 *   ai-signals     – per-stock AI analysis jobs, concurrency 3
 *
 * Both require Redis.  If Redis is unavailable the module exports no-op stubs
 * and the server falls back to the legacy setInterval approach.
 */

import { Queue, Worker, QueueEvents, Job, ConnectionOptions } from 'bullmq';
import { fetchAllLiveStocks } from './liveStockData';
import { cacheDelPrefix } from './cacheService';
import { FILED_CORP_ACTIONS_CACHE_PREFIX } from './cacheKeys';
import { redisReconnectDelay } from './redisRetry';
import { generateStockAnalysis } from '../services/aiService';
import { dbGet, dbAll, dbRun } from './dbAsync';
import Redis from 'ioredis';
import { REDIS_BASE } from './redisConfig';
import { runPython } from './pythonRunner';
import { parseFactorBacktestOutput, type FactorBacktestFactor, type FactorBacktestResult } from './factorBacktestOutput';
import { withFactorBacktestSlot } from './factorBacktestGate';
import { withTrendlyneSlot } from './trendlyneGate';
import { UNIFIED_RANKER_TIMEOUT_MS } from './jobBudgets';
import { registerScreenerJobs } from './jobs/screeners.jobs';
import { addJobWithCatchup, reclaimStaleActiveJobs } from './jobs/registerJob';
import { registerAgentJobs } from './jobs/agents.jobs';
import { registerOperationsJobs, resolveOutcomesResilient } from './jobs/operations.jobs';
import { registerSyncJobs } from './jobs/sync.jobs';
import { registerDlJobs, processDLPython } from './jobs/dl.jobs';
import { registerTrendlyneWeeklyJobs } from './jobs/trendlyneWeekly.jobs';
import { registerConfluenceJobs } from './jobs/confluence.jobs';
import { registerDigestJobs } from './jobs/digests.jobs';
import { alphaQuant } from './alphaQuantClient';

import { syncNiftyTraderScores, syncTrendlyneScores } from './syncProprietaryScores';
import { syncTrendlyneTechnicals } from './technicalIntelligenceService';
import { fetchDeliveryMap } from './deliveryFetcher';
import { updateMonitorState } from './monitoringService';
import { StepTracker, tolerateCompletedCrash } from './jobSteps';
import { updateTrailingStops } from './trailingStopUpdater';
import { runTrendlyneMetricsBulkFetch } from './trendlyneDailyFetchService';
import { isClosingBarPass, isMarketOpen, isTradingHolidayToday, shouldSkipOnTradingHoliday } from './marketStatusService';
import {
  isDormant, shouldStartNewCycle, pickRandomBatch, randomDelayMs, DORMANT_RECHECK_MS,
  getCycleState, startNewCycle, completeCycle, getPendingStocksForCycle, upsertChecklistResult,
  markChecklistAttempted,
} from './trendlyneChecklistCycle';
import { fetchTrendlyneChecklist } from './trendlyneService';

import { pythonApi } from './pythonApi';
import { recordHeartbeat, startHeartbeatMonitor, bullJobDurationMs } from './jobHeartbeat';
import { startJobWatchdog, buildDailyDigest } from './jobWatchdog';
import { telegramService, sanitizeMarkdown, sanitizeMarkdownWithCode } from './telegramService';
import { sendAccuracyDigest } from './signalAccuracyDigest';
import { sendPlanGuardAlerts } from './planGuardAlerts';
import { sendLearningReview } from './learningReview';
import { waitForRankerInputsLogged } from './rankerReadiness';
import { cycleSlotMs, waitForIntradayBars } from './intradayReadiness';

// Keep the literal failed-heartbeat write for this aggregate in one place. The worker has
// several mutually exclusive accounting failures, but duplicating the write at every branch
// makes static/runtime audits unable to prove one batch produces at most one terminal record.
function recordTrendlyneDailyFailure(message?: string, durationMs?: number) {
  return recordHeartbeat('trendlyne-daily-fetch', 'failed', message, durationMs);
}

// ─── Redis connection shared across all BullMQ objects ───────────────────────

export function makeConnection(isProbe = false): any {
  const base = {
    ...REDIS_BASE,
    connectTimeout: isProbe ? 2000 : 30000,
    keepAlive: 30000,
    noDelay: true,            // disable Nagle — reduces EPIPE risk on burst writes
    showFriendlyErrorStack: false,
  };

  if (isProbe) {
    return {
      ...base,
      maxRetriesPerRequest: 0,
      enableOfflineQueue: false,
      autoResubscribe: false,
      retryStrategy: () => null,
    };
  }

  return {
    ...base,
    maxRetriesPerRequest: null,
    enableOfflineQueue: true,
    autoResubscribe: true,
    retryStrategy: redisReconnectDelay,
  };
}

// ─── Queue names ─────────────────────────────────────────────────────────────

export const QUEUE_STOCK_REFRESH        = 'stock-refresh';
export const QUEUE_AI_SIGNALS           = 'ai-signals';
export const QUEUE_WALK_FORWARD_OPTIMIZE = 'walk-forward-optimize';
export const QUEUE_FACTOR_BACKTEST       = 'factor-backtest';
export { QUEUE_STOCK_SCORING, QUEUE_MC_SCREENER_SYNC, QUEUE_ETNOW_SCREENER_SYNC, QUEUE_ET_MARKETSTATS_SYNC, QUEUE_FUNDAMENTALS_SYNC, QUEUE_QUANT_SCORING } from './jobs/screeners.jobs';
export const QUEUE_TECHNICAL_SIGNALS    = 'technical-signals';
export const QUEUE_SIGNAL_OUTCOMES      = 'signal-outcomes';
export const QUEUE_NEWS_SENTIMENT       = 'news-sentiment';
export const QUEUE_TRENDLYNE_INTRADAY   = 'trendlyne-intraday';
export const QUEUE_ML_DAILY_OPS        = 'ml-daily-ops';
export const QUEUE_ML_NIGHTLY_EXTRAS   = 'ml-nightly-extras';
export const QUEUE_ML_WEEKLY_DATA      = 'ml-weekly-data';
export const QUEUE_ML_WEEKLY_RETRAIN   = 'ml-weekly-retrain';
export const QUEUE_INTRADAY_FETCHER    = 'intraday-fetcher';
// Ground-truth mover screener capture (see mover_screener_fetcher.py): persists the day's
// Top Gainers/Losers, gap-up/down, price-shocker lists into mover_snapshots before they
// scroll away -- the ground truth for reverse_engineering_study.py.
export const QUEUE_MOVER_CAPTURE       = 'mover-screener-capture';
// Intraday slot capture of the NT live cross-section (mover_screener_fetcher.py
// --intraday): one POST -> ntlive_<HHMM>_market + local screens, several times a day.
export const QUEUE_MOVER_INTRADAY      = 'mover-intraday-capture';
let moverQueue: Queue | undefined;
let moverWorker: Worker | undefined;
let moverIntradayQueue: Queue | undefined;
let moverIntradayWorker: Worker | undefined;
export { QUEUE_RESEARCH_PREMARKET, QUEUE_RESEARCH_POSTCLOSE, QUEUE_OUTCOME_RESOLVER } from './jobs/operations.jobs';
export { QUEUE_SCREENER_PERFORMANCE, QUEUE_COMPANY_PROFILES_SYNC, QUEUE_TICKERTAPE_SCORECARD } from './jobs/sync.jobs';
export { QUEUE_NSE_SYNC, QUEUE_ANALYST_ESTIMATES_SYNC } from './jobs/sync.jobs';
export { QUEUE_DL_MACRO_FETCH, QUEUE_DL_FEATURE_REFRESH, QUEUE_DL_INFERENCE, QUEUE_DL_REGIME_UPDATE, QUEUE_DL_RETRAIN_WEEKLY } from './jobs/dl.jobs';
export { QUEUE_TRENDLYNE_MIDWEEK, QUEUE_TRENDLYNE_RATIOS_MONTHLY } from './jobs/trendlyneWeekly.jobs';
export { QUEUE_CONFLUENCE_COMPUTE, QUEUE_CONFLUENCE_OUTCOMES } from './jobs/confluence.jobs';
export { QUEUE_JOB_DIGEST, QUEUE_RECOMMENDATIONS_DIGEST } from './jobs/digests.jobs';
export const QUEUE_OHLCV_BACKFILL       = 'ohlcv-backfill';
export const QUEUE_UNIFIED_RANKER       = 'unified-ranker';
export { QUEUE_AGENT_DATA_SCIENTIST, QUEUE_AGENT_STRATEGIST, QUEUE_AGENT_AUDITOR, QUEUE_AGENT_OPTIMIZER, QUEUE_AGENT_MORNING_ALPHA } from './jobs/agents.jobs';
export const QUEUE_QUANT_EOD_SYNC = 'quant-eod-sync';
export const QUEUE_TRENDLYNE_DAILY_FETCH = 'trendlyne-daily-fetch';
export const QUEUE_LIVE_SCREENER_COLLECT = 'live-screener-collect';
export const QUEUE_TRENDLYNE_CHECKLIST_CYCLE = 'trendlyne-checklist-cycle';
export const QUEUE_GDELT_SENTIMENT = 'gdelt-sentiment';

const BULK_CACHE_KEY      = 'live-stocks-bulk';
const BULK_TTL_SECONDS    = 5 * 60;
const REFRESH_REPEAT_MS   = BULK_TTL_SECONDS * 1000;

// ─── Module-level handles (null when Redis unavailable) ───────────────────────

export let stockRefreshQueue:      Queue | null = null;
export let aiSignalsQueue:         Queue | null = null;
export let stockScoringQueue:      Queue | null = null;
export let mcScreenerSyncQueue:    Queue | null = null;
export let etnowScreenerSyncQueue: Queue | null = null;
export let etMarketstatsSyncQueue: Queue | null = null;
export let trendlyneScreenerSyncQueue: Queue | null = null;
export let nseScreenerSyncQueue:   Queue | null = null;  // PHASE 2: NSE master data sync
export let fundamentalsSyncQueue:  Queue | null = null;
export let quantScoringQueue:      Queue | null = null;
export let walkForwardOptimizeQueue: Queue | null = null;
export let factorBacktestQueue: Queue<FactorBacktestParams, FactorBacktestRunResult> | null = null;
export let technicalSignalsQueue:  Queue | null = null;
export let signalOutcomesQueue:    Queue | null = null;
export let newsSentimentQueue:     Queue | null = null;
export let trendlyneIntradayQueue: Queue | null = null;
export let trendlyneDailyFetchQueue: Queue | null = null;
export let trendlyneMidweekQueue: Queue | null = null;
export let trendlyneRatiosMonthlyQueue: Queue | null = null;
export let tickertapeScorecardQueue: Queue | null = null;

let stockWorker:              Worker | null = null;
let signalWorker:             Worker | null = null;
let scoringWorker:            Worker | null = null;
let mcScreenerSyncWorker:     Worker | null = null;
let etnowScreenerSyncWorker:  Worker | null = null;
let etMarketstatsSyncWorker:  Worker | null = null;
let trendlyneScreenerSyncWorker: Worker | null = null;
let nseScreenerSyncWorker:    Worker | null = null;  // PHASE 2: NSE worker
let fundamentalsSyncWorker:   Worker | null = null;
let quantScoringWorker:       Worker | null = null;
let walkForwardOptimizeWorker: Worker | null = null;
let factorBacktestWorker: Worker<FactorBacktestParams, FactorBacktestRunResult> | null = null;
let technicalSignalsWorker:   Worker | null = null;
let newsSentimentWorker:      Worker | null = null;
let trendlyneIntradayWorker:  Worker | null = null;
let trendlyneDailyFetchWorker: Worker | null = null;
let trendlyneMidweekWorker: Worker | null = null;
let trendlyneRatiosMonthlyWorker: Worker | null = null;
let tickertapeScorecardWorker: Worker | null = null;
export let companyProfilesSyncQueue: Queue | null = null;
export let quantEodSyncQueue: Queue | null = null;
export let quantEodSyncWorker: Worker | null = null;
let companyProfilesSyncWorker: Worker | null = null;
export let outcomeResolverQueue: Queue | null = null;
let outcomeResolverWorker: Worker | null = null;
export let mlDailyOpsQueue: Queue | null = null;
let mlDailyOpsWorker: Worker | null = null;
export let mlNightlyExtrasQueue: Queue | null = null;
let mlNightlyExtrasWorker: Worker | null = null;
export let mlWeeklyDataQueue: Queue | null = null;
let mlWeeklyDataWorker: Worker | null = null;
export let mlWeeklyRetrainQueue: Queue | null = null;
let mlWeeklyRetrainWorker: Worker | null = null;
export let intradayFetcherQueue: Queue | null = null;
let intradayFetcherWorker: Worker | null = null;
export let gdeltSentimentQueue: Queue | null = null;
export let researchPremarketQueue: Queue | null = null;
export let researchPostcloseQueue: Queue | null = null;
let researchPremarketWorker: Worker | null = null;
let researchPostcloseWorker: Worker | null = null;
export let dlMacroFetchQueue:       Queue | null = null;
export let dlFeatureRefreshQueue:   Queue | null = null;
export let dlRegimeUpdateQueue:     Queue | null = null;

let dlMacroFetchWorker:       Worker | null = null;
let dlFeatureRefreshWorker:   Worker | null = null;
let dlRegimeUpdateWorker:     Worker | null = null;

export let ohlcvBackfillQueue: Queue | null = null;
let ohlcvBackfillWorker:       Worker | null = null;

export let confluenceComputeQueue:  Queue | null = null;
export let confluenceOutcomesQueue: Queue | null = null;
let confluenceComputeWorker:  Worker | null = null;
let confluenceOutcomesWorker: Worker | null = null;
let confluenceFallbackTimer:  ReturnType<typeof setInterval> | null = null;
export let liveScreenerCollectQueue: Queue | null = null;
let liveScreenerCollectWorker: Worker | null = null;
let liveScreenerFallbackTimer: ReturnType<typeof setInterval> | null = null;

export let screenerPerfQueue: Queue | null = null;
let screenerPerfWorker: Worker | null = null;
export let agentDataScientistQueue: Queue | null = null;
export let agentStrategistQueue:    Queue | null = null;
export let agentAuditorQueue:       Queue | null = null;
export let agentOptimizerQueue:     Queue | null = null;
export let agentMorningAlphaQueue:  Queue | null = null;
let agentDataScientistWorker: Worker | null = null;
let agentStrategistWorker:    Worker | null = null;
let agentAuditorWorker:       Worker | null = null;
let agentOptimizerWorker:     Worker | null = null;
let agentMorningAlphaWorker:  Worker | null = null;
export let unifiedRankerQueue: Queue | null = null;
export let unifiedRankerWorker: Worker | null = null;
let trendlyneChecklistCycleQueue: Queue | null = null;
let trendlyneChecklistCycleWorker: Worker | null = null;


// ─── Stock-refresh worker processor (PHASE 1: Now persists OHLCV) ──────────

async function processStockRefresh(job: Job): Promise<{ count: number; persisted: number; skipped?: boolean; success?: boolean; failedSteps?: string[]; monitorAlreadyRecorded?: boolean }> {
  // 2026-08-06: the exchange never opened on a trading holiday, so there is no new EOD OHLCV
  // bar to persist -- fetchAndPersistOHLCVData() would just re-fetch/re-write yesterday's
  // close. Never dispatched by closed-day-early-batch, so a plain holiday check is enough.
  if (await shouldSkipOnTradingHoliday(job)) {
    console.log('[QUEUE] stock-refresh skipped — trading holiday, no new EOD bar to persist');
    return { count: 0, persisted: 0, skipped: true };
  }
  const T = new StepTracker('stock-refresh');
  const { fetchAndPersistOHLCVData } = await import('./liveStockData');
  const result = await fetchAndPersistOHLCVData();
  // Alert delivery must not abort the OHLCV persist that already succeeded, but it used to be
  // a bare .catch(console.error) -- every ACTIVE price_alerts row could silently stop firing
  // with stock-refresh still stamped green. finish() records the run; the handler below does not.
  await checkPriceAlerts().catch(e => T.fail('checkPriceAlerts', e));
  const verdict = T.finish();
  return { ...result, success: verdict.ok, failedSteps: verdict.failedSteps, monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
}

// Evaluates ACTIVE price_alerts against the just-refreshed live prices and pushes a broadcastAlert
// (sse.ts) for each threshold crossed — the piece that was missing: the SSE pipe + AlertsToast UI
// already existed end-to-end, nothing ever called broadcastAlert().
async function checkPriceAlerts(): Promise<void> {
  const active = await dbAll<{ id: number; userId: string; symbol: string; condition: string; thresholdPrice: number }>(
    `SELECT id, "userId", symbol, condition, "thresholdPrice" FROM price_alerts WHERE status = 'ACTIVE'`
  );
  if (active.length === 0) return;

  const symbols = new Set(active.map(a => a.symbol));
  const { getOrRefreshAllStocks } = await import('./liveStockData');
  const stocks = await getOrRefreshAllStocks();
  const priceBySymbol = new Map<string, number>();
  for (const s of stocks as any[]) {
    if (symbols.has(s.symbol)) priceBySymbol.set(s.symbol, s.price);
  }

  const { broadcastAlert } = await import('./sse');
  for (const alert of active) {
    const price = priceBySymbol.get(alert.symbol);
    if (price === undefined || !Number.isFinite(price)) continue;
    const crossed = alert.condition === 'ABOVE' ? price >= alert.thresholdPrice : price <= alert.thresholdPrice;
    if (!crossed) continue;

    await dbRun(
      `UPDATE price_alerts SET status = 'TRIGGERED', "triggeredAt" = now(), "triggeredPrice" = ? WHERE id = ? AND status = 'ACTIVE'`,
      [price, alert.id]
    );
    broadcastAlert({
      id: `price-alert-${alert.id}`,
      type: 'SUCCESS',
      title: `${alert.symbol} ${alert.condition === 'ABOVE' ? 'crossed above' : 'fell below'} ₹${alert.thresholdPrice}`,
      message: `Now ₹${price.toFixed(2)}`,
      userId: alert.userId,
    });
  }
}

// ─── AI-signals worker processor ─────────────────────────────────────────────

async function processAISignal(job: Job): Promise<void> {
  const { symbol, stockData } = job.data as { symbol: string; stockData: Record<string, unknown> };

  const { gateAISignal, getAISignalMinConfidence, gateOnQuant, getAISignalMinWinProb,
          upsertUnifiedSignal, checkSurveillanceGate } = await import('./signals');

  // Cheap DB-only gates FIRST, before spending a Gemini call. Both of these are
  // independent of the LLM's output, so if either would reject the signal there is no reason
  // to generate one at all — this is what actually cuts inference volume/cost, not the
  // after-the-fact gates below.
  const survGate = await checkSurveillanceGate(symbol);
  if (survGate) {
    await job.updateProgress(100);
    return;
  }

  // LLM demotion: the LLM proposes a direction, but the quant model decides actionability.
  // The LLM's self-confidence is uncorrelated with realized outcomes, so emission is gated on
  // the stock's win_probability — the scoring engine only writes one for stocks it endorsed —
  // not the LLM's confidence. No quant endorsement ⇒ the LLM signal is not persisted.
  // Reads calibrated_win_probability (COALESCE to raw) — was reading raw unconditionally,
  // inconsistent with scoring_engine.py/unified_ranker sizing, which already prefer the
  // regime-fair calibrated value (2026-07-18 gating follow-up).
  const wpRow = await dbGet<{ win_probability: number | null }>(
    "SELECT COALESCE(calibrated_win_probability, win_probability) AS win_probability FROM technical_signals WHERE symbol = ? AND win_probability IS NOT NULL ORDER BY date DESC LIMIT 1",
    [symbol],
  );
  const winProb = wpRow?.win_probability ?? null;
  const qgate = gateOnQuant(winProb, await getAISignalMinWinProb());
  if (!qgate.persist) {
    await job.updateProgress(100);
    return;
  }

  const analysis = await generateStockAnalysis(symbol, stockData);

  // Actionability gate: only persist conviction BUY/SELL signals above the confidence
  // floor. Drops HOLD and sub-threshold noise so the DB matches what the UI surfaces and
  // the backtester sees clean, actionable data. (See docs/.../ai-signal-gate-design.md)
  const threshold = await getAISignalMinConfidence();
  const gate = gateAISignal(analysis as any, threshold);
  if (!gate.persist) {
    await job.updateProgress(100);
    return;
  }

  const now = new Date().toISOString();

  // Override the LLM's hallucinated price levels with ATR-grounded barriers (2.5×/1.5×
  // ATR, clamped) anchored to the model's entry. The LLM has no sense of a stock's
  // realized range, which made ~76% of AI signals expire NEUTRAL (target unreachable)
  // while stops still fired. Fall back to the LLM levels only if history is too thin
  // to compute an ATR.
  const { getAtrBarriers } = await import('./atrBarriers');
  const direction = gate.signalType === 'SELL' ? 'short' : 'long';
  const barriers = await getAtrBarriers(symbol, analysis.entry ?? null, direction);
  const entryPrice = barriers?.entryPrice ?? analysis.entry ?? null;
  const targetPrice = barriers?.targetPrice ?? analysis.target ?? null;
  const stopLoss = barriers?.stopLoss ?? analysis.stopLoss ?? null;

  // Write to unified_signals so outcome resolver and reward engine can track AI signal performance.
  // Demotion: confidence_score/quant_score now carry the quant win_probability (outcome-correlated),
  // and the LLM's text is stored as ai_reasoning (narrative) rather than as the signal's authority.
  const quantConfidence = Math.round(winProb! * 100);
  await upsertUnifiedSignal('AI', {
    symbol,
    signalDate: now.split('T')[0],
    signalType: gate.signalType,
    entryPrice,
    targetPrice,
    stopLoss,
    confidenceScore: quantConfidence,
    quantScore: quantConfidence,
    reasoning: analysis.reasoning ?? null,
    aiReasoning: analysis.reasoning ?? null,
    generatedAt: now,
  });

  // Broadcast via WebSocket so the frontend gets a real-time alert
  try {
    const { wsSignalService } = await import('./websocketService');
    wsSignalService.broadcastNewSignal({
      type: 'new_signal',
      symbol,
      timestamp: now,
      source: 'AI',
      generatedAt: now,
      signal: {
        signalType: gate.signalType,
        entryPrice,
        targetPrice,
        stopLoss,
        confidence: quantConfidence,
        reasoning: analysis.reasoning ?? null,
      },
    });
  } catch {
    // WebSocket is best-effort
  }

  // Update job progress so the frontend can display it
  await job.updateProgress(100);
}

// ── Walk-forward-optimize worker processor ─────────────────────────────────
// On-demand (user-triggered), not a daily batch job — data comes straight from
// job.data (the request the tRPC mutation enqueued) and is forwarded to the
// AlphaQuant FastAPI service, which does the actual DE search + simulation.
async function processWalkForwardOptimize(job: Job): Promise<any> {
  console.log(`[QUEUE] Starting walk-forward optimize (${job.data?.start}→${job.data?.end})...`);
  return alphaQuant.walkForwardOptimize(job.data);
}

export interface FactorBacktestParams {
  factor: FactorBacktestFactor;
}

export interface FactorBacktestRunResult {
  factor: FactorBacktestFactor;
  start: string;
  topK: number;
  rebalanceDays: number;
  costBpsPerSide: number;
  minAdt: number;
  survivorshipFill: true;
  longShort: false;
  completedAt: string;
  result: FactorBacktestResult;
  failures: string[];
}

async function processFactorBacktest(job: Job<FactorBacktestParams>): Promise<FactorBacktestRunResult> {
  const { factor } = job.data;
  const start = '2021-01-01';
  const topK = 50;
  const rebalanceDays = 21;
  const costBpsPerSide = 25;
  const minAdt = 10_000_000;
  const args = [
    '--factor', factor,
    '--start', start,
    '--top-k', String(topK),
    '--rebalance', String(rebalanceDays),
    '--cost-bps', String(costBpsPerSide),
    '--min-adt', String(minAdt),
    '--json',
  ];

  await job.updateProgress(5);
  const { stdout, stderr } = await withFactorBacktestSlot(
    () => runPython('factor_backtest.py', args, 25 * 60_000, { exclusiveHeavySlot: true }),
  );
  const parsed = parseFactorBacktestOutput(stdout, stderr);
  const result = parsed.results.find(row => row.factor === factor);
  if (!result) {
    const diagnostics = parsed.failures.join('\n');
    throw new Error(diagnostics || `factor_backtest.py returned no result for ${factor}`);
  }

  await job.updateProgress(100);
  return {
    factor,
    start,
    topK,
    rebalanceDays,
    costBpsPerSide,
    minAdt,
    survivorshipFill: true,
    longShort: false,
    completedAt: new Date().toISOString(),
    result,
    failures: parsed.failures,
  };
}

// ─── ML daily ops worker processor ───────────────────────────────────────────

async function processLiveScreenerCollect(_job: Job): Promise<{ skipped: boolean; success?: boolean; failedSteps?: string[]; monitorAlreadyRecorded?: boolean }> {
  if (!(await isMarketOpen())) {
    console.log('[QUEUE] live-screener-collect skipped — outside NSE market hours');
    // Skipped is not a success -- same bug class as technical-signals (2026-08-12): an
    // unconditional 'success' stamp in the completed handler below used to overwrite
    // whatever this queue's LAST REAL run actually reported.
    return { skipped: true };
  }
  const T = new StepTracker('live-screener-collect');
  const { runLiveScreenerCollection } = await import('./liveScreenerCollector');
  await runLiveScreenerCollection();
  // Non-fatal to collection, but tracked: as a bare .catch(console.warn) the capitulation
  // filter_key could stop being written every 15 min with this job still green.

  // 'todayCapitulation' (2026-08-13): gap-down + opened-at-the-low + top-loser-of-the-day,
  // computed live from intraday_ohlcv (not a NiftyTrader API filter like the ones above).
  // The only combo in this session's signal-accuracy-review work that cleared Bonferroni
  // across its full search space -- factor_backtest.py's single-filter gap_down/gap_up are
  // both significantly NEGATIVE net of costs; this specific triple is +0.5258%/day next-
  // session, t=3.58, p=0.0004, 424 days (measurement.md). Writes into the same
  // live_screener_appearances table under that filter_key -- same run cadence, no schema
  // change, no new consumer needed.
  await runPython('live_capitulation_screener.py', [], 3 * 60_000)
    .catch(e => T.fail('live_capitulation_screener', e));
  const verdict = T.finish();
  return { skipped: false, success: verdict.ok, failedSteps: verdict.failedSteps, monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
}

async function processIntradayFetcher(_job: Job): Promise<{ skipped: boolean; success?: boolean; failedSteps?: string[]; monitorAlreadyRecorded?: boolean }> {
  // Cron is weekday+time only, so it still fires on a trading holiday — guard on the
  // holiday-aware live status so intraday fetches no-op on holidays/off-hours.
  const closingPass = isClosingBarPass(new Date()) && !(await shouldSkipOnTradingHoliday({ name: 'intraday-fetcher' }));
  if (!closingPass && !(await isMarketOpen())) {
    console.log('[QUEUE] intraday-fetcher skipped — outside NSE market hours (weekend/holiday)');
    // Same fix as live-screener-collect above and technical-signals (2026-08-12): the
    // completed handler used to stamp 'success' on this bare return too.
    return { skipped: true };
  }
  // Fetches 15m bars for the full NSE universe (last 24h). Budget raised 600s -> 840s
  // (2026-09-02): the old 600s left a 54s margin over a MEASURED 546s after-hours run
  // (23:18 IST, 145,006 bars / 2,342 symbols), and market-hours runs exceeded it 6x in one
  // day — every overage silently discarded a full fetch. 840s still fits inside the 15-min
  // cadence, and overages now FAIL the job (no .catch) instead of vanishing.
  //
  // NO .catch swallow here (fixed 2026-09-02): a timed-out run silently returned success —
  // job_heartbeat and job_run_history both said 'success' while the fetch wrote nothing, and
  // the failures only surfaced as "untracked step failures" in the daily digest. A failed
  // fetcher must propagate so the .on('failed') handler records it like every sibling job.
  const T = new StepTracker('intraday-fetcher');
  await runPython('intraday_fetcher.py', ['--lookback-days', '1'], 840_000);
  // AF-20261117-15: alert on open plans whose stop/target the fresh 15-min bars just touched.
  const { checkRecPlanHits } = await import('./recPlanAlerts');
  await checkRecPlanHits().catch(e => T.fail('rec_plan_alerts', e));
  const verdict = T.finish();
  return { skipped: false, success: verdict.ok, failedSteps: verdict.failedSteps, monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
}

async function processMoverCapture(_job: Job): Promise<{ skipped: boolean }> {
  // Movers lists only exist on trading days; skip weekends/holidays like intraday-fetcher.
  // NOT isMarketOpen(): this job is deliberately scheduled AFTER close (16:05 IST, see the
  // registration comment below), so "is the market open right now" is guaranteed false on
  // every trading day too -- it skipped unconditionally on both 2026-08-25 and 2026-08-26,
  // never once actually running. shouldSkipOnTradingHoliday() answers the real question
  // ("was today a trading day"), same as the sibling mover-intraday-slot worker.
  if (await shouldSkipOnTradingHoliday({ name: 'mover-screener-capture' })) {
    console.log('[QUEUE] mover-screener-capture skipped — weekend/holiday');
    return { skipped: true };
  }
  // ~2 min: five lightweight JSON list endpoints + one OHLCV pass.
  // Do NOT recordHeartbeat('failed') here — moverWorker.on('failed', ...) below already logs
  // every rejection reaching BullMQ, and this .catch's own throw always reaches it, so logging
  // here too would double-write job_heartbeat/job_run_history for every real failure (same class
  // as quant-eod-sync's double-log, fixed 2026-09-10 — see dual-failure-log in repo-doctor).
  try {
    await runPython('mover_screener_fetcher.py', [], 5 * 60_000);
  } catch (e) {
    console.warn('[QUEUE] mover_screener_fetcher failed:', (e as Error).message);
    throw e;
  }
  return { skipped: false };
}


/**
 * Overall execution budget for a heavy processor.
 *
 * Per-step runPython timeouts don't bound the job as a whole: a step that hangs in TS
 * (network sync, DB lock wait) never returns, the processor promise never settles, and the
 * concurrency-1 slot is held forever — every later run queues behind it. Losing the race
 * rejects the processor so BullMQ frees the slot and fails the job instead of wedging.
 *
 * Caveat: this cannot cancel the work already in flight. Any in-flight HTTP/DB call or
 * Python child keeps running to its own timeout; we only stop waiting on it. Budget must
 * stay under the worker's lockDuration so the timeout fires before stall-detection does.
 */
function withJobTimeout<T>(name: string, budgetMs: number, fn: () => Promise<T>): Promise<T> {
  let timer: NodeJS.Timeout;
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(
      () => reject(new Error(`${name} exceeded its ${Math.round(budgetMs / 60_000)}min execution budget — failing the job to free the worker slot`)),
      budgetMs,
    );
  });
  return Promise.race([fn(), timeout]).finally(() => clearTimeout(timer)) as Promise<T>;
}

/**
 * ACTION_ITEMS #16 follow-up: a red-verified run must PAGE, not just paint the
 * dashboard red — nobody watches BullMQ job results overnight, and surfacing
 * failedSteps was introduced precisely to end silent-green runs. Reported-not-
 * thrown stays the contract with BullMQ (a throw would re-run the whole
 * hours-long chain), so this is the only active notification path. Delivery is
 * fire-and-forget: an alert failure must never fail the job itself.
 */
async function alertFailedSteps(
  jobName: string,
  verdict: { ok: boolean; failedSteps?: string[] },
): Promise<void> {
  if (verdict.ok || !verdict.failedSteps?.length) return;
  const shown = verdict.failedSteps.slice(0, 15);
  const rest = verdict.failedSteps.length - shown.length;
  const text =
    `🚨 *${jobName} finished DEGRADED*\n` +
    `${verdict.failedSteps.length} step(s) failed:\n` +
    shown.map(s => `• ${s}`).join('\n') +
    (rest > 0 ? `\n• …and ${rest} more` : '') +
    `\n\nJob result: success=false (reported, not thrown). Dashboard monitor + server logs have detail.`;
  try {
    await telegramService.sendMarkdownMessage(text);
  } catch (e) {
    console.error('[QUEUE] failed-steps Telegram alert could not be delivered:', (e as Error).message);
  }
}

async function processMlDailyOps(job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[] }> {
  // 2026-08-06: skip the standalone 19:30 IST trigger on a trading holiday -- closed-day-early-
  // batch (queues.ts's QUEUE_CLOSED_DAY) already dispatches a 'closed-day-early'-named run at
  // ~07:10 IST that morning. Running the full ~120-script chain again that same evening off an
  // exchange that never opened would just re-fetch/re-score identical data twice.
  if (await shouldSkipOnTradingHoliday(job)) {
    console.log('[QUEUE] ml-daily-ops skipped — trading holiday (closed-day-early-batch already ran this morning)');
    return { success: true, skipped: true };
  }
  // Dashboard-visible sub-tasks are wrapped in T.run(...) so their monitor state reflects the
  // ACTUAL step outcome (T.finish() at the end).
  //
  // 2026-09-03: every other sub-step now ends in `.catch(e => T.fail('name', e))` instead of a
  // bare `console.warn`. The old comment here claimed an untracked console.warn step "can't
  // create a false-healthy signal" — that was wrong, and it is exactly how mc_index_oi_fetcher
  // sat 3 days stale while this job reported success. T.fail() records the failure into
  // finish()'s verdict (so the job goes 'failed' and the failed-step alert names it) WITHOUT
  // minting a per-step job_heartbeat row, which getStaleJobs() would otherwise flag stale
  // forever. Nothing in this chain swallows a failure any more.
  const T = new StepTracker('ml-daily-ops');
  // Pattern scan on the session's FINAL bar (EOD row lands 16:00 IST). The scheduled scan stops at
  // 15:30 and reads stored bars only, so without this the 22:30 ranker's pattern-fired rows all
  // came from the previous session's bar (2026-11-12, AF-20261112-01). Runs before the
  // grid-ensurer, whose ON CONFLICT DO NOTHING keeps whatever row a scan already wrote.
  await (await import('./technicalSignalsService')).runTechnicalSignalScan()
    .catch(e => T.fail('technical-scan-eod', e));
  // FULL-UNIVERSE feature grid FIRST: the signal scan only writes technical_signals rows
  // for stocks that produced a tradable pattern (14-800/day), so most of the universe had
  // no feature row on most days — starving the ensemble/ranker of a complete cross-section.
  // This guarantees a row for every liquid stock on the latest session BEFORE the enrichment
  // engines below run, so RS/HV/aVWAP/etc. fill the whole grid, not just the signal subset.
  await runPython('backfill_technical_features.py', ['--full-today'], 10 * 60_000)
    .catch(e => T.fail('technical grid-ensurer', e));

  // Forward-capture alt-data: MoneyControl breakout-pattern flags + technical rating onto
  // today's full grid (can't be backfilled — captured daily to accumulate for a future
  // richer breakout model). Runs after the grid-ensurer so it writes onto full-universe rows.
  await runPython('mc_techscanner_fetcher.py', [], 5 * 60_000)
    .catch(e => T.fail('mc_techscanner', e));

  // Fetch extra alt-data from Indiatimes, MarketsMojo, and Trading80.
  // --scope daily: only the 5 endpoints extra_features_parser.py actually reads. It used to
  // fetch all 20 per-stock endpoints (~40,000 requests) and get SIGKILLed at its 30-min budget
  // having covered 55% of the universe -- while the parser, the table's ONLY production
  // consumer, read 5 of them. The other 15 now run weekly (processMlWeeklyRetrain) so the raw
  // corpus stays warm without costing the nightly window. ~10,000 requests, comfortably inside.
  await withTrendlyneSlot(() => runPython('extra_endpoints_fetcher.py', ['--scope', 'daily'], 30 * 60_000))
    .catch(e => T.fail('extra_endpoints_fetcher', e));
  // Separate step ON PURPOSE — do not fold this back into the fetcher. It used to be that
  // script's last statement, so the 30-min timeout kill (which happened every night, see the
  // fetcher's own comment) meant the parse never ran and all 14 ext_* feature columns stayed
  // at ~0%. Run as its own step, the parse still lands whatever the fetch managed to store.
  await runPython('extra_features_parser.py', [], 5 * 60_000)
    .catch(e => T.fail('extra_features_parser', e));

  // InvestSights per-stock TTM/FMP-ratios/growth-metrics/DCF fair-value snapshot (onboard-
  // data-source batch, 2026-08-13) → investsights_fundamentals_history.
  //
  // --limit 300 → 2500 on 2026-09-18 (AF-20260917-07). The 300 was a deliberate placeholder
  // ("no confirmed rate-limit budget from this provider yet ... widen once a real run's timing
  // is known"), and the run that would settle it had never been done. Measured: --limit 1000
  // stored 1000/1000 symbols in 129s with ZERO failures (4 calls/symbol, 8 workers), so the
  // whole reachable universe (2,052 rows qualify) costs ~4.4 min against this 20-min budget --
  // the earlier "~12 min at full limit" note was an estimate against the 300 cap, not a
  // measurement of the full universe. The cap, not the vendor, was the binding constraint on
  // ROE coverage: this table is the only in-repo source of a return_on_equity that agrees with
  // yfinance (Pearson 0.9608, same scale, zero sign flips) now that Yahoo's own field has
  // decayed to 6.1% of the universe. One widened run took stored ROE from 287 → 929 symbols.
  await runPython('investsights_fundamentals_fetcher.py', ['--limit', '2500'], 20 * 60_000)
    .catch(e => T.fail('investsights_fundamentals_fetcher', e));

  // Point-in-time fundamentals snapshot — builds the as-of trail load_training_data joins.
  // Runs in ~2s solo but its DELETE+INSERT…SELECT on fundamentals_history can block far longer on
  // Postgres lock/CPU contention during the startup catch-up burst (was tripping the old 90s budget
  // with a bare SIGTERM). 3 min matches the sibling steps and clears the transient contention window.
  // 6 min: DELETE+INSERT on fundamentals_history can block under Postgres lock/CPU contention;
  // 3 min was clipping on the 2nd daily-ops run (observed 2026-07-14 07:54 under load).
  await runPython('fundamentals_snapshot.py', [], 360_000)
    .catch(e => T.fail('fundamentals_snapshot', e));

  // Same rationale as fundamentals_snapshot above: stock_factor_breakdown is current-state-only
  // (overwritten in place), so this is the only way a future regime-conditional backtest of
  // unified_ranker's REGIME_CAT_TILT will ever have history to fit against.
  await runPython('factor_breakdown_snapshot.py', [], 120_000)
    .catch(e => T.fail('factor_breakdown_snapshot', e));

  // analyst_estimates_snapshot: now a dedicated daily job (analyst-estimates-sync-daily,
  // sync.jobs.ts, Mon–Fri 14:15 UTC) since the hybrid direct-engine rewrite took the full
  // run from ~47 min to ~2.5 min — see that file for why it left the weekly chain.

  // Surveillance gate: ASM/GSM flags → nse_stocks and technical_signals.asm_flag/gsm_stage.
  await runPython('asm_gsm_fetcher.py', [], 2 * 60_000)
    .catch(e => T.fail('asm_gsm_fetcher', e));

  // NSE's official trading-holiday list -> market_holidays (AF-20261221-09). Daily, because NSE
  // publishes the next year in December without a fixed date and moves moon-dependent holidays later.
  await runPython('nse_holiday_fetcher.py', [], 60_000)
    .catch(e => T.fail('nse_holiday_fetcher', e));

  // Trailing chandelier stop ratchet for live ACTIVE positions (Finding #29, 2026-07-28
  // full-stack audit) -- the correct trailing-stop formula already proven in
  // exit_labeler.py/outcome_resolver.py for offline backtest grading had never been applied
  // to actual open positions before this. TS function, runs in-process (no runPython needed).
  await updateTrailingStops()
    .catch(e => T.fail('trailing stop updater', e));
  await T.run('fii-dii-fetcher', () => runPython('fii_dii_fetcher.py', [], 90_000));
  // Deep-history top-up (endpoint-corpus audit §5-1). One call returns all 2,584 daily rows
  // back to 2016 in ~3s, so backfill and daily top-up are the same operation -- there is no
  // separate backfill mode to schedule. Runs AFTER fii_dii_fetcher deliberately: it only ever
  // fills NULLs, so today's authoritative NSE row is already in place and wins. Tolerated
  // (.catch) rather than fatal -- this is a supplementary third-party source, and an outage
  // must not fail the whole daily ML chain the way the drift-detector timeout did.
  await T.run('fii-dii-history', () => runPython('fii_dii_history_fetcher.py', [], 120_000))
    .catch(e => T.fail('fii_dii_history_fetcher', e));
  // Bulk/block deals carrying pctTransacted (% of float) -- the cross-sectionally comparable
  // deal-size field NSE's own feed does not provide (endpoint-corpus audit §5-2). 5 pages of
  // 200 covers several days of deals, so a missed run self-heals on the next one.
  // --insider also lands the feed's insider filings in insider_trades WITH pct_transacted,
  // which NSE's PIT feed does not carry -- insider_features.py's ratio is near-binary, so
  // materiality (a 70%-of-float promoter exit vs a 0.01% one) is the missing dimension.
  await T.run('tickertape-deals', () => runPython('tickertape_deals_fetcher.py', ['--pages', '5', '--insider'], 180_000))
    .catch(e => T.fail('tickertape_deals_fetcher', e));
  await runPython('pcr_fetcher.py', ['--gex'], 90_000)
    .catch(e => T.fail('pcr_fetcher', e));
  // Per-symbol PCR/max-pain/ATM-IV for the DEFAULT_SYMBOLS large-cap set -> stock_options_oi +
  // historical_fno_sentiment. Every OTHER pcr_fetcher.py call site in this file passes --gex
  // (index-level dealer GEX only, writes macro_asset_prices) -- this was the only call that
  // still ran the default per-symbol path, and it was removed at some point without anyone
  // noticing historical_fno_sentiment had no other writer left: found 2026-08-03 via the new
  // data-quality sweep (11+ days stale, `stock_options_oi` masked the gap since so_option_chain_
  // fetcher.py/stock_option_chain_fetcher.py independently keep IT fresh). 20 symbols at NiftyTrader's
  // own 1.5s delay is ~30s, cheap enough for the daily chain.
  await runPython('pcr_fetcher.py', [], 90_000)
    .catch(e => T.fail('pcr_fetcher (per-symbol)', e));
  // Parallel batch — safe to overlap: disjoint target tables (mc_* vs unified_signals vs
  // news_sentiment_items), no shared rows, no advisory locks, and distinct resources
  // (MoneyControl network vs DB-compute vs GPU/FinBERT). The 5-min MC scrape now runs
  // concurrently with the technical engine + news sentiment instead of after them. pythonRunner
  // caps global Python concurrency at 5.
  //
  // ⚠ That count cap does NOT bound MEMORY, and this comment used to claim it did ('so this
  // can't oversubscribe the box') -- corrected 2026-09-12, AF-20260912-13. Five slots can sum
  // past host RAM: on 2026-09-12 strategy_optimizer.py (16,870MB) and dl_trainer.py (13,820MB)
  // ran concurrently on a 23.5GB host and drove commit to 94.3% of 82GB with 339MB available.
  // Memory is bounded by the exclusive heavy slot in pythonRunner.ts (PY_HEAVY_THRESHOLD_MB),
  // not by this number. Do not reason about host memory from MAX_PYTHON_CONCURRENT.
  //
  // institutional_quant_engine.py used to run here, writing quant_scores via a full
  // DELETE+re-INSERT — but quantScoringService.ts's own upsert runs 3.5h later (11 PM IST,
  // quant-scoring queue) and writes the identical column set, so this engine's nightly writes
  // were always clobbered same-night before anything could read them. Retired as an automatic
  // writer (2026-08); still reachable on-demand via mcpServer.ts's run_analytical_engine tool,
  // now upsert-safe (see institutional_quant_engine.py's _save()) so an on-demand run can't
  // null out quantScoringService's/multi_factor_scorer.py's columns either.
  //
  // technical_analysis_engine.py (trend/RSI/MACD/Bollinger/patterns -> unified_signals,
  // signal_source='technical') takes the vacated slot — it had never run on any schedule before
  // this fix, only reachable via the same MCP tool, so signal_source='technical' rows were
  // stale indefinitely between manual triggers.
  await Promise.allSettled([
    runPython('moneycontrol_fetcher.py', [], 900_000)
      .catch(e => T.fail('moneycontrol_fetcher', e)),
    // technical_analysis_engine sweeps the full universe (trend/RSI/MACD/Bollinger/pattern
    // detection → unified_signals) and can exceed 120 s on a RAM-pressured box (measured
    // timeout 2026-08-26 00:07). 300 s matches the default pythonRunner limit and the
    // overhead of the 5-slot concurrency pool.
    runPython('technical_analysis_engine.py', [], 300_000)
      .catch(e => T.fail('technical_analysis_engine', e)),
    T.run('finbert-scorer', () => runPython('finbert_scorer.py', ['--days', '1'], 180_000)),
  ]);
  // iv_features reads the ATM IV that pcr_fetcher just wrote to stock_options_oi → technical_signals.iv_rank.
  // Kept serial: it writes technical_signals, which several later steps also update — avoids row-lock churn.
  // 300s → 10min (AF-20260917-24): failed 2026-09-17 under post-close pool collapse; a
  // 697k-row options_oi aggregation is a once-daily batch step, not a 5-minute one.
  await runPython('iv_features.py', ['--date', 'today'], 10 * 60_000)
    .catch(e => T.fail('iv_features', e));

  // NSE full bhavcopy -> nse_universe_history: the exchange's own record of what actually
  // traded each day, i.e. the POINT-IN-TIME universe. Every other price path here iterates
  // the current nse_stocks master, so anything delisted before today was never fetched --
  // 2,436 of 2,450 symbols in 5.5y of stock_ohlcv are still trading and exactly ONE stopped
  // >12 months ago. Measured against 66 monthly bhavcopies: 1,450 of 3,860 securities that
  // really traded (37.6%) have no stock_ohlcv history at all, and they are systematically
  // the ones that died. Runs before the quality/feature steps so today's row is available.
  await T.run('nse-bhavcopy-fetcher', () => runPython('nse_bhavcopy_fetcher.py', [], 10 * 60_000));

  // Pre-registered closed-at-the-high forward arm (AF-20261217-12, docs/audits/2026-12-17-...): reads only the bhavcopy
  // rows written just above, so it sits here and its next-open candidate list exists before the open it is for.
  // Grades each session once into one app_settings snapshot, changes no score or call, exits 2 on protocol drift;
  // watched by `closed-at-high-shadow-freshness`.
  await runPython('closed_at_high_shadow.py', ['--persist'], 5 * 60_000)
    .catch(e => T.fail('closed_at_high_shadow', e));

  // Exchange F&O files (AF-20261119-19). Both read their sessions from the nse_universe_history row
  // written just above and look back 10 days, so a night that misses a file (published late, NSE
  // block) is filled on the next run. nse_fo_bhav_history_fetcher was a one-shot backfill whose
  // history (2021-01..2026-11-12) went stale a session at a time; participant-wise OI/volume and
  // the F&O ban list had no fetcher at all, and the ban list is served only for the next trade
  // date, so a missed day is lost. Data only: nothing here feeds a score.
  await runPython('nse_fo_bhav_history_fetcher.py', ['--days-back', '10', '--max-requests', '30'], 15 * 60_000)
    .catch(e => T.fail('nse_fo_bhav_history', e));
  await runPython('nse_fo_market_positioning_fetcher.py', ['--days-back', '10'], 5 * 60_000)
    .catch(e => T.fail('nse_fo_market_positioning', e));
  // Reconcile today's stock_ohlcv (written earlier this evening by the stock-refresh queue's
  // own repeatable job, sourced from Yahoo's batch quote endpoint at market close) against the
  // bhavcopy row nse-bhavcopy-fetcher just wrote above.
  // AF-20260903-01: live-verified 2026-09-03 that Yahoo's batch fetch can silently drop a
  // symbol entirely — RELIANCE (NSE's most liquid stock) and, independently, PAYTM both had
  // this happen on real recent sessions — when the miss-count exceeds MAX_INDIVIDUAL_FALLBACKS,
  // the per-symbol retry is skipped for ALL of them, with no error. Dual-write validation
  // phase: runs ALONGSIDE the existing Yahoo write (does not replace it yet) — see
  // reconcile_stock_ohlcv_from_bhavcopy.py's own docstring for the cutover plan once this is
  // proven clean over several sessions. T.run() records a reconciliation failure into the job
  // verdict without aborting the chain, so it cannot silently no-op.
  // 10min (AF-20260917-24): clipped at 5min on 2026-09-17 inside the post-close
  // connection-pool collapse (545 connect-timeouts in the 23:00 IST hour). A full-universe
  // bhavcopy reconcile needs the same once-daily contention headroom the file already gives
  // performance-tracker (15min) and live_screener_resolver (20min) below.
  await T.run('reconcile-stock-ohlcv',
    () => runPython('reconcile_stock_ohlcv_from_bhavcopy.py', [], 10 * 60_000));

  // Back-adjust a split/bonus whose factor TEJ confirms (owner decision 2026-12-12, AF-20261211-03):
  // before bad-print flagging and outcome labels, which would otherwise read the ex-date as a -80%
  // move. Takes the newest verified nightly dump itself and refuses without one; anything TEJ does
  // not confirm stays a manual run of scripts/repair/repair_unadjusted_splits.py. Measured 62 s.
  await runPython('auto_split_repair.py', [], 10 * 60_000)
    .catch(e => T.fail('auto-split-repair', e));

  // The same referee for the 15-minute bars (AF-20261224-92): the live capture is provisional; a session is kept only
  // when it matches the exchange row, else replaced from Upstox or MoneyControl, else taken out. Before every grader and
  // feature step that reads those bars, after the split factors. Looks back 5 sessions; a late exchange file is picked up
  // by the pre-open run.
  await runPython('intraday_day_check.py', [], 20 * 60_000)
    .catch(e => T.fail('intraday-day-check', e));

  // Flag bad-print OHLCV bars first so outcome labels skip them (ohlcv_quality.is_suspect).
  await runPython('ohlcv_quality.py', ['--no-ingest'], 600_000)
    .catch(e => T.fail('ohlcv_quality flag', e));

  // Cross-sectional relative strength from (cleaned) OHLCV → technical_signals.rs_rank_21d/63d.
  // 180 s is tight on this RAM-pressured box (measured timeout 2026-08-26 00:20); 300 s
  // matches the pythonRunner default and the slot-pool overhead. 300s → 10min
  // (AF-20260917-24): clipped AGAIN on 2026-09-17 under pool collapse — a cross-sectional
  // scan over the full 2.7M-row stock_ohlcv is a once-daily batch step and gets batch headroom.
  await runPython('relative_strength.py', [], 10 * 60_000)
    .catch(e => T.fail('relative_strength', e));

  // Cross-sectional ownership flow: sector-relative + universe-rank of MF net flow already
  // stamped on technical_signals → mf_flow_vs_sector / mf_flow_rank. Same-day, no look-ahead.
  // 120s → 5min (AF-20260917-24): one of the 13 steps that failed 2026-09-17 under pool
  // collapse; raised to the file's 5min batch floor with the rest of the feature steps.
  await runPython('ownership_relative.py', [], 5 * 60_000)
    .catch(e => T.fail('ownership_relative', e));

  // multi_factor_scorer.py (quant_scores.mf_*) used to run here — but this step (ml-daily-ops,
  // 7:30 PM IST) runs 3.5h BEFORE quantScoringService.ts's own quant_scores upsert (11 PM IST,
  // quant-scoring queue), exactly inverting the dependency its own docstring claimed ("depends
  // on quant_scores already having today's rows"). It always read yesterday's quant factors.
  // Moved into processQuantScoring() (screeners.jobs.ts), after runQuantScoring(), 2026-08.

  // Market breadth internals (% above 200DMA, A/D ratio, 20d highs, 52w net highs/lows) from stock_ohlcv.
  await runPython('market_breadth.py', ['--days', '420'], 120_000)
    .catch(e => T.fail('market_breadth', e));

  // Rolling 90d insider buy/sell ratio from insider_trades → technical_signals.insider_buy_pct_90d.
  // 60s → 5min (AF-20260917-24): failed 2026-09-17; 60s left zero contention headroom for a
  // step that rolls a 23k-row trade table into technical_signals.
  await runPython('insider_features.py', [], 5 * 60_000)
    .catch(e => T.fail('insider_features', e));

  // Intraday microstructure: opening-range break, VWAP deviation, first-hour vol share.
  // Runs post-close so the full session (9:15–15:30 IST) is in intraday_ohlcv.
  // 60s → 5min (AF-20260917-24): failed 2026-09-17; the intraday_ohlcv hypertable has grown
  // well past what a 60s ceiling assumes.
  await runPython('intraday_features.py', [], 5 * 60_000)
    .catch(e => T.fail('intraday_features', e));

  // Anchored VWAP deviation (20-day rolling anchor from stock_ohlcv) → technical_signals.avwap_deviation_pct.
  // 120s → 5min (AF-20260917-24): failed 2026-09-17; a 20-day rolling anchor over 2.7M rows
  // gets the same 5min floor as its sibling feature steps.
  await runPython('avwap_features.py', [], 5 * 60_000)
    .catch(e => T.fail('avwap_features', e));

  // OI net-change delta (day-over-day total OI % change from stock_options_oi) → oi_net_change_pct.
  // Depends on pcr_fetcher.py having run earlier in this same daily ops cycle.
  // 60s → 5min (AF-20260917-24): failed 2026-09-17; same batch-headroom floor as its siblings.
  await runPython('oi_delta_features.py', [], 5 * 60_000)
    .catch(e => T.fail('oi_delta_features', e));

  // Sector-level F&O sentiment: aggregate stock_options_oi by sector → sector_fo_sentiment.
  // Depends on pcr_fetcher.py (stock_options_oi) and iv_features (per-stock IV) having run.
  await runPython('sector_fo_proxy.py', [], 60_000)
    .catch(e => T.fail('sector_fo_proxy', e));

  // F&O rollover % and cost of carry from NSE bhavcopies → fno_rollover → technical_signals.
  // 3min → 6min (AF-20260917-24): the highest-consequence failure of the 2026-09-17 pool
  // collapse — this step dying left fno_rollover max(date) at 09-16 while every sibling table
  // was 09-17, so unified_ranker consumed a one-day-stale rollover for that session's ranking.
  // Revisit three sessions so a vendor publication delay cannot create a permanent hole after
  // the calendar advances. Existing dates are skipped cheaply by the fetcher.
  await runPython('fno_rollover_fetcher.py', ['--days', '3'], 6 * 60_000)
    .catch(e => T.fail('fno_rollover_fetcher', e));

  // Cash market delivery % from NSE MTO DAT → stock_delivery_volume → technical_signals.
  // 2min → 5min (AF-20260917-24): failed 2026-09-17 under pool collapse; 734k-row table.
  await runPython('delivery_volume_fetcher.py', ['--days', '1'], 5 * 60_000)
    .catch(e => T.fail('delivery_volume_fetcher', e));

  // Block deals from NSE live API → stock_block_deal_daily → technical_signals.
  // 60s → 5min (AF-20260917-24): failed 2026-09-17; 60s assumed an uncontended DB that no
  // longer exists at 23:00 IST.
  await runPython('block_deal_fetcher.py', ['--days', '1'], 5 * 60_000)
    .catch(e => T.fail('block_deal_fetcher', e));

  // MC pricefeed: IND_PE, CAGR 3/5y, consensus PE/PB, delivery avg (fundamentals/delivery only —
  // price/volume columns moved to mc_price_features_ohlcv.py below, see its docstring for why).
  // 2328 stocks × 0.35s = ~14 min
  await runPython('mc_pricefeed_fetcher.py', [], 25 * 60_000)
    .catch(e => T.fail('mc_pricefeed_fetcher', e));

  // Point-in-time mc_ma30/50/150/200_dist_pct, mc_3d_return, mc_52w_high/low_dist_pct,
  // mc_days_from_52wh, mc_ytd_return, mc_vol_ratio -- computed from stock_ohlcv (fresh as of
  // today's 16:00 IST stock-refresh, earlier in the day) rather than MoneyControl's live
  // snapshot. Replaces mc_pricefeed_fetcher's old no-date-filter UPDATE for these columns,
  // which was smearing today's value across a symbol's entire technical_signals history
  // (found 2026-07-19: mc_ma30_dist was the #1 most important ml_ensemble feature and was
  // frozen per-symbol for weeks — see mc_price_features_ohlcv.py's docstring).
  // MUST run after ohlcv_quality.py above -- it reads WHERE is_suspect=0 so a bad-print/
  // extreme-level-shift bar doesn't poison every moving-average window it falls inside.
  // 15min → 25min (AF-20260917-24): failed 2026-09-17; 25min matches its sibling
  // mc_pricefeed_fetcher's budget for the same 2,328-symbol universe.
  await runPython('mc_price_features_ohlcv.py', [], 25 * 60_000)
    .catch(e => T.fail('mc_price_features_ohlcv', e));

  // MC chart patterns: professional pattern detection with target price, stop-loss, direction.
  // Upgraded to bulk market API: 1 request fetches all market patterns in ~0.5s (was 25 min).
  await runPython('mc_chart_patterns_fetcher.py', [], 2 * 60_000)
    .catch(e => T.fail('mc_chart_patterns_fetcher', e));


  // Index/F&O microstructure batch — safe to overlap like the moneycontrol/institutional/finbert
  // group above: each hits a distinct external API and writes its own dedicated index-level
  // table (nt_dashboard/nt_index_pcr_ts/nt_index_oi_eod/macro_asset_prices[distinct symbol
  // keys]/stock_option_features), never technical_signals, so there's no row-lock contention
  // with the per-stock feature writers elsewhere in this pipeline. Was ~9-10 min sequential
  // (six ~2min steps + one 30min step dominating); now bounded by the slowest member.
  await Promise.allSettled([
    // NiftyTrader F&O dashboard: max_pain per stock + directional OI flow (calls vs puts Δoi)
    // for all 147 F&O stocks in a single API call — daily because max pain shifts each session.
    runPython('nt_dashboard_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('nt_dashboard_fetcher', e)),
    // NiftyTrader intraday PCR time series for major indices (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY).
    runPython('nt_pcr_ts_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('nt_pcr_ts_fetcher', e)),
    // NiftyTrader EOD strike-wise OI snapshot — feeds index_max_pain + nt_index_oi_eod.
    runPython('nt_oi_snapshot_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('nt_oi_snapshot_fetcher', e)),
    // India VIX + GIFT NIFTY intraday values + EOD close → macro_asset_prices + nt_index_pcr_ts.
    runPython('nt_vix_fetcher.py', [], 60_000)
      .catch(e => T.fail('nt_vix_fetcher', e)),
    // Market Mood Index (Tickertape fear/greed 0-100) → macro_asset_prices INDIA_MMI.
    runPython('mmi_fetcher.py', [], 60_000)
      .catch(e => T.fail('mmi_fetcher', e)),
    // NiftyTrader per-strike OI change (buildup/unwinding) for index options.
    runPython('nt_change_oi_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('nt_change_oi_fetcher', e)),
    // SmartOptions Greek-enriched option chain for all F&O stocks (Delta/Gamma/Theta/Vega/IV).
    withTrendlyneSlot(() => runPython('so_option_chain_fetcher.py', ['--delay', '0.3'], 30 * 60_000))
      .catch(e => T.fail('so_option_chain_fetcher', e)),
    // Per-stock FUTURES OI/positioning (MC FUTSTK) -> stock_futures_oi_history: open interest,
    // OI change, long/short buildup, rollover %, basis. This is the family measurement.md had
    // recorded as impossible ("no fetcher captures per-stock futures OI"); the endpoint was
    // already in urls_sample.json and simply never built. NOT a signal yet -- it must be graded
    // through factor_edge.py like everything else before anything consumes it. Budget is
    // generous because it is 2 requests per F&O name at a 0.25s pace.
    runPython('mc_stock_futures_oi_fetcher.py', [], 30 * 60_000)
      .catch(e => T.fail('mc_stock_futures_oi_fetcher', e)),
    // Sector Relative Rotation Graph + sector x sector correlation matrix (2026-08-06 urls.txt
    // analysis) → sector_rrg_history/sector_correlation_{pairs,stats,summary}.
    runPython('investsights_sector_intel_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('investsights_sector_intel_fetcher', e)),
    // Cross-sectional PE/ROE/ROCE/growth screener snapshot (onboard-data-source batch,
    // 2026-08-13) → investsights_factor_scores. Paginated batch query, not per-stock —
    // measured ~15s for the full ~5,377-row provider universe, 2 min budget is ample.
    runPython('investsights_factor_scores_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('investsights_factor_scores_fetcher', e)),
    // Ranked institutional buy/sell deal activity (2026-08-06 urls.txt analysis) → institutional_deal_signals.
    runPython('institutional_deals_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('institutional_deals_fetcher', e)),
    // AI-generated earnings-call tone/takeaway (2026-08-06 urls.txt analysis) → concall_takeaways.
    runPython('investsights_concall_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('investsights_concall_fetcher', e)),
    // StockEdge's "Higher Delivery Quantity" top-5 alert list (2026-08-15, promoted from
    // endpoint_registry.py's stockedge_high_delivery_qty, archived-only until now) → stockedge_high_delivery_alerts.
    runPython('stockedge_high_delivery_fetcher.py', [], 60_000)
      .catch(e => T.fail('stockedge_high_delivery_fetcher', e)),
    // Trading80's own buy/sell call list, third-party vendor calls not this platform's own
    // (2026-08-15, promoted from endpoint_registry.py's trading80_call_alerts) → trading80_call_alerts.
    runPython('trading80_call_alerts_fetcher.py', [], 60_000)
      .catch(e => T.fail('trading80_call_alerts_fetcher', e)),
    // MarketsMojo's own model-portfolio picks, entry/exit + live P&L (2026-08-15, promoted from
    // endpoint_registry.py's marketsmojo_stock_picks_history) → marketsmojo_stock_picks.
    runPython('marketsmojo_stock_picks_fetcher.py', [], 60_000)
      .catch(e => T.fail('marketsmojo_stock_picks_fetcher', e)),
    // Market-wide corporate-actions calendar sourced from real NSE filings (2026-08-07
    // urls.txt open-source sourcing pass) → nse_filed_corporate_actions. Daily and cheap (one
    // API call, ~40 rows): the completeness cross-check for mc_corporate_actions_fetcher.py's
    // weekly per-stock crawl, so it should stay fresher than the thing it's checking.
    runPython('investsights_corporate_actions_fetcher.py', [], 2 * 60_000)
      .then(async () => {
        // Invalidate AFTER the fetcher has written. The router caches this same table for
        // 1800s, keyed on the QUERY'S INPUT PARAMETERS
        // (`fund:filed-corp-actions:${daysBack}:${daysForward}:${symbol}`), so this job has no
        // single exact key to hand to cacheDel — only the shared prefix. Without this, the
        // fetcher's stated purpose above could not hold: a cache entry kept being served for
        // up to 30 min after new filings had already landed in the table.
        // cacheDelPrefix is contractually non-throwing (see its own docstring), so a failed
        // invalidation cannot turn a good fetch into a failed job.
        const evicted = await cacheDelPrefix(FILED_CORP_ACTIONS_CACHE_PREFIX);
        if (evicted > 0) {
          console.log(`[CORP ACTIONS] invalidated ${evicted} cached calendar entr${evicted === 1 ? 'y' : 'ies'}`);
        }
      })
      .catch(e => T.fail('investsights_corporate_actions_fetcher', e)),
    // Append-only daily view of the forward earnings calendar (AF-20261115-01); one call, ~4 s.
    runPython('investsights_earnings_calendar_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('investsights_earnings_calendar_fetcher', e)),
    // NDTV Profit futures basis/roll-spread/PCR, independent cross-check for fno_rollover_fetcher.py
    // (2026-08-07 urls.txt follow-up) → ndtv_fno_basis. F&O-eligible universe only (209 symbols) --
    // futures don't exist for the rest of nse_stocks. Live-measured ~7s for the full universe.
    runPython('ndtv_fno_basis_fetcher.py', [], 2 * 60_000)
      .catch(e => T.fail('ndtv_fno_basis_fetcher', e)),
  ]);

  // Earnings beat features (reads stock_earnings_beats, refreshed weekly by earnings_surprise_fetcher).
  // Writes eps_beat_last_q / eps_beat_streak_4q / eps_miss_streak_4q → technical_signals.
  await runPython('earnings_beat_features.py', [], 5 * 60_000)
    .catch(e => T.fail('earnings_beat_features', e));

  // Sector-global benchmark correlation (requires macro_asset_prices from global_macro_fetcher).
  // 3min -> 10min (2026-11-03): both the closed-day and evening chains hit the exact 180s
  // ceiling while competing for technical_signals row locks. Standalone production readback is
  // only 5s, so this is contention headroom, not permission for an unbounded query plan; it
  // matches the neighbouring full-universe feature writers' existing 10-minute budget.
  await runPython('sector_global_corr.py', [], 10 * 60_000)
    .catch(e => T.fail('sector_global_corr', e));

  // Analyst estimate revision drift (EPS + price-target 3m change) from analyst_estimates_history.
  await runPython('analyst_revision.py', [], 2 * 60_000)
    .catch(e => T.fail('analyst_revision', e));

  // Commodity/FX sensitivity: 90d rolling corr of each stock vs CRUDE/GOLD/DXY/SP500.
  // Requires macro_asset_prices to be populated (global_macro_fetcher runs at session start).
  await runPython('commodity_sensitivity.py', [], 3 * 60_000)
    .catch(e => T.fail('commodity_sensitivity', e));

  // Earnings calendar + PEAD categories + price shockers + sector earnings + market breadth.
  await runPython('mc_earnings_fetcher.py', [], 5 * 60_000)
    .catch(e => T.fail('mc_earnings_fetcher', e));

  // F&O expiry countdown (days_to_expiry/is_expiry_day) -- the expiry-side counterpart to
  // days_to_next_results above. nt_fno_expiry's own expiry dates are refreshed weekly
  // (sync_nt_fno_symbols.py, ml-weekly-retrain) since they rarely change, but the countdown
  // itself must recompute daily against today's date, same as days_to_next_results.
  await runPython('expiry_features.py', [], 60_000)
    .catch(e => T.fail('expiry_features', e));

  // Broker research recommendations: named broker BUY/SELL events → mc_broker_reco + technical_signals.
  // Timeout bumped 2min->6min (2026-07-31): fetch_recos() no longer breaks out of pagination on
  // the first stale row (that early-exit was silently dropping recent recs -- the API's
  // reco_data is NOT chronologically sorted, a single page can mix Apr-2026 and Jul-2026 rows
  // in any order). Fixing that means every run now scans all MAX_PAGES=15 pages regardless of
  // --days, live-measured at ~4.6 min end-to-end.
  // 6min -> 15min (2026-09-24): that ~4.6min measurement left only 1.3x headroom, and the
  // budget then failed LIVE -- 2026-09-23 20:23:30 "Timed out after 360000ms", killing the step
  // mid-[RETRY] on page 1 of api.moneycontrol.com getBrokerResearchReco, so ml-daily-ops
  // reported DEGRADED (19 ok, 1 failed) and Telegram got the red alert. The kill was vendor
  // throttling in the evening window, not a workload change: two standalone re-runs off-peak
  // finished in 189.5s and 233.1s (exit 0, 120 recs, 18 symbols updated). Sized from the
  // script's own bounds rather than guessed: retry_get is 3 attempts x 30s timeout + 1+2s
  // backoff (~93s worst case for ONE throttled page) and fetch_recos() pages up to
  // MAX_PAGES=15, so a throttled night is legitimately several minutes longer than an
  // off-peak one. 900s = ~3.9x the slower standalone measurement and ~9 throttled pages of
  // room, the same "size at ~2x measured, then leave headroom" rule as mf_sector_allocation
  // below; still a rounding error inside this job's 3.9h withJobTimeout.
  await runPython('mc_broker_reco_fetcher.py', ['--days', '7'], 15 * 60_000)
    .catch(e => T.fail('mc_broker_reco_fetcher', e));

  // Economic calendar: upcoming high-impact macro events → eco_calendar + macro_asset_prices.
  await runPython('mc_eco_calendar_fetcher.py', [], 60_000)
    .catch(e => T.fail('mc_eco_calendar_fetcher', e));

  // Corporate action calendar: ex-dividend dates + board meeting dates → corporate_actions + technical_signals.
  // Prevents false STOP_LOSS signals on ex-div days; adds pre-earnings drift feature.
  await runPython('mc_corporate_calendar_fetcher.py', [], 60_000)
    .catch(e => T.fail('mc_corporate_calendar_fetcher', e));

  // Screener features: stamp per-stock screener ML features into technical_signals
  // (runs after screener sync so appearances are current)
  await runPython('screener_features_fetcher.py', [], 5 * 60_000)
    .catch(e => T.fail('screener_features_fetcher', e));

  // Sector screener rotation: aggregate bull/bear signals by sector
  await runPython('screener_sector_rotation.py', [], 2 * 60_000)
    .catch(e => T.fail('screener_sector_rotation', e));

  // screener_signal_generator.py is deliberately NOT scheduled (AF-20261001-18): no output since
  // 2026-08-13, its gate refuses Unranked screeners; screener signals come from the intraday scan.

  // Per-stock option chain: expected move + GEX proxy + BS-derived ATM IV + next-month IV
  // term structure → stock_option_features + stock_options_oi + technical_signals.
  // 3min -> 6min (2026-07-18): the term-structure feature adds a second per-symbol API call
  // (next-month expiry chain), roughly doubling this script's request count.
  await runPython('stock_option_chain_fetcher.py', [], 6 * 60_000)
    .catch(e => T.fail('stock_option_chain_fetcher', e));
  // Re-run iv_features after stock chains so per-stock iv_rank reflects BS-computed ATM IV (not just index IV from pcr_fetcher).
  // 90s -> 5min (AF-20260919-01): measured 28.4s clean, but that left only ~3x headroom --
  // thin enough to clip under the same ml-daily-ops-window DB contention AF-20260917-24
  // already diagnosed. The OTHER iv_features call above (line ~759) already runs at a 10min
  // floor for the same reason; this second pass was missed by that fix batch.
  await runPython('iv_features.py', [], 5 * 60_000)
    .catch(e => T.fail('iv_features (stock IV pass)', e));

  // Historical Volatility (HV10/20/30/60d + IV-HV ratio) from stock_ohlcv — no new feed.
  // After the stock IV pass: the ratio divides the iv_rank that pass has just written (AF-20261225-07).
  // The 2026-11-02 run ran this straight after sector_global_corr timed out and then hit
  // the same exact 180s ceiling. Its full 2,158-symbol production run is 10.4s standalone; give
  // the scheduled writer the same lock-contention headroom rather than failing the parent job.
  await runPython('hv_features.py', [], 10 * 60_000)
    .catch(e => T.fail('hv_features', e));

  // EPS surprise streak: beat/miss history from MC actual-estimate API → eps_surprise_history + technical_signals.
  await runPython('eps_surprise_fetcher.py', [], 10 * 60_000)
    .catch(e => T.fail('eps_surprise_fetcher', e));

  // financial_ratios_fetcher + working_capital_fetcher moved to weekly retrain
  // (3058 stocks × 4-5 calls = 61-102 min each; data changes quarterly not daily)

  // Delivery % trend + bulk/block deals + short interest proxy → technical_signals.
  await runPython('delivery_trend_fetcher.py', [], 5 * 60_000)
    .catch(e => T.fail('delivery_trend_fetcher', e));

  // insider_transactions_fetcher.py moved to the weekly retrain (processMlWeeklyRetrain).
  // It cost 14m47 of the nightly critical path (measured 2026-08-12, the single largest step
  // after the two timeout-kills) to refresh a feed whose own data-quality check reports
  // "Latest insider_transactions row is 73.7d old". SEBI PIT filings are event-driven and
  // sparse, not daily -- a nightly re-scrape of the same 90-day window cannot make them
  // fresher. insider_features.py (the 90d rolling ratio that actually feeds technical_signals)
  // still runs nightly and simply reads whatever the weekly fetch last landed.

  // Credit rating events (upgrades/downgrades) from BSE → credit_rating_events + technical_signals.
  await runPython('credit_rating_fetcher.py', [], 3 * 60_000)
    .catch(e => T.fail('credit_rating_fetcher', e));

  // MF sector AUM flow (ET / mcxlivefeeds JSONP feed, replaces dead AMFI disclosure endpoint)
  // → mf_scheme_sector_allocation + mf_sector_allocation + technical_signals.
  // 45 min, not the original 5: measured live 2026-09-04 at 24m10s end-to-end against the real
  // universe (exit 0, 13 sectors aggregated, 2,315 technical_signals rows updated) -- so this
  // step could never once have completed inside its old budget, and it was one of the three
  // ml-daily-ops steps reporting failed every night. Sized at ~2x measured rather than just
  // over it: recurring-bugs.md's repeated defect here is picking a budget with no headroom and
  // never revisiting it as the work grows. Fits inside the job's own 3.9h withJobTimeout.
  await runPython('mf_sector_allocation_fetcher.py', [], 45 * 60_000)
    .catch(e => T.fail('mf_sector_allocation_fetcher', e));

  // Index/macro batch — same rationale as the NT/MMI/option-chain batch above: five distinct
  // external APIs, five distinct index-level destination tables (macro_asset_prices, index_valuation,
  // stock_ohlcv[index symbols only — disjoint from the per-stock rows written elsewhere],
  // mc_advance_decline/market_breadth.adv_decline_ratio, index_option_oi/index_max_pain), no
  // technical_signals writes. Dominated by nifty_pe_fetcher's ~91-index 6-7min run either way,
  // so this collapses ~13 min of sequential 1-10min steps into ~7 min.
  await Promise.allSettled([
    // India macro indicators: PMI, GST, IIP, auto sales, RBI rate → macro_asset_prices.
    runPython('india_macro_fetcher.py', [], 3 * 60_000)
      .catch(e => T.fail('india_macro_fetcher', e)),
    // Index PE/PB/EPS → index_valuation (MoneyControl + Trendlyne, last 30 days).
    // ~35 of the ~91 indices now fall back to a second Trendlyne round-trip per index because
    // MC's graph endpoint returns corrupted data for most sector sub-indices — a full run takes
    // 6-7 minutes, well past the old 3-minute budget.
    runPython('nifty_pe_fetcher.py', ['--days', '30'], 10 * 60_000)
      .catch(e => T.fail('nifty_pe_fetcher', e)),
    // Index OHLC history from MoneyControl → stock_ohlcv (covers SENSEX + indices missing from Yahoo).
    runPython('mc_index_ohlc_fetcher.py', ['--range', '5d'], 3 * 60_000)
      .catch(e => T.fail('mc_index_ohlc_fetcher', e)),
    // NSE/BSE advance-decline raw counts → mc_advance_decline + market_breadth.adv_decline_ratio.
    runPython('mc_advance_decline_fetcher.py', [], 60_000)
      .catch(e => T.fail('mc_advance_decline_fetcher', e)),
    // Index options OI by strike → index_option_oi + index_max_pain (Nifty + BankNifty).
    runPython('mc_index_oi_fetcher.py', [], 3 * 60_000)
      .catch(e => T.fail('mc_index_oi_fetcher', e)),
  ]);

  // BSE event classifier: news_articles → event_signal_score in technical_signals.
  await runPython('bse_event_classifier.py', [], 5 * 60_000)
    .catch(e => T.fail('bse_event_classifier', e));

  // Backfill technical features (RSI/MACD/ADX from stock_ohlcv) for any outcome that
  // still lacks a ts row — keeps ML training coverage high as new signals resolve.
  await runPython('backfill_technical_features.py', [], 5 * 60_000)
    .catch(e => T.fail('backfill_technical_features', e));

  // PEAD model retired 2026-08-20. NOT because eps_growth_yoy/qoq were NULL (that was a stale
  // claim -- verified live, they're genuinely populated: 34,756 pead_score rows / 1,673 symbols
  // / 37 dates, 06-30->08-19, ~1,655-1,661/day most weekdays). Graded via factor_edge.py the
  // same session: no edge at 1/5/10/21d (IC 0.026-0.029, AUC 0.505-0.521, never clears
  // USABLE), and unified_ranker.py does not read it. It was NOT readerless, though: ml_ensemble
  // build_features() (and exit_policy.py through it) kept pead_score / pead_x_event as features,
  // trained on real pre-2026-08-20 values and scored on the 0 default ever since (AF-20261119-17;
  // drop_retired_source_features() now drops them at training). See measurement.md for the
  // grading. Re-add only if pead_score gets a measured consumer AND re-grades positive.

  // These were UNCAUGHT: if outcome resolution threw (e.g. a transient PG/IPv6 blip), the
  // whole daily-ops run aborted here — skipping ALL ML training below AND never reaching the
  // success handler, so the ml-ensemble-score/feature-engineering/fii-dii monitor states
  // showed "never succeeded" for a week. Every step below is now best-effort so the run
  // always completes and the training tail always attempts (scripts are idempotent — a
  // failed one simply retries tomorrow).
  await resolveOutcomesResilient(1).catch(e => T.fail('resolveOutcomes(1)', e));
  await T.run('outcome-resolver-5d', () => resolveOutcomesResilient(5));
  await T.run('outcome-resolver-15d', () => resolveOutcomesResilient(15));

  // Compute excursion path labels for all resolved entries:
  await runPython('exit_labeler.py', ['--limit', '500'], 10 * 60_000)
    .catch(e => T.fail('exit_labeler', e));

  // ── feature-matrix hygiene (2026-07-31 bias audit) ──────────────────────────────
  // Must run AFTER every enrichment fetcher above and BEFORE any training step below.
  //
  // Each enrichment fetcher UPDATEs only the technical_signals row matching its own as-of
  // anchor, so a feature lands on exactly the day its fetcher ran and is NULL on every other
  // day (216 of 306 columns were <50% covered; ~150 at exactly 0%). Training then read them
  // through a bounded lateral join and saw NULL, while live inference read today's row and
  // saw values — train/serve skew. This forward-fills the sparse columns across the grid
  // (strictly forward, capped by age, never backward, so it introduces no look-ahead).
  await T.run('densify-feature-matrix',
    () => runPython('densify_feature_matrix.py', [], 15 * 60_000));

  // Per-symbol EVENT triggers (screener exit-ratio, screener tenure, news attention). Runs
  // AFTER the screener syncs and the news cycles so exited_date and published_at are current
  // for today; it reads screener_appearances + news_symbol_link, writes stock_event_triggers.
  // Advisory only -- deliberately NOT an input to unified_score (see event_triggers.py's
  // docstring for the measurements and for why they are not blended yet).
  await T.run('event-triggers',
    () => runPython('event_triggers.py', [], 10 * 60_000));

  // NOTE: bad-bar flagging deliberately lives in ohlcv_quality.py (which runs earlier in this
  // chain), NOT here. ohlcv_quality.flag_bad_prints() RESETS is_suspect=0 at the top of every
  // run, so a second flagging pass scheduled after it would be silently wiped on the next
  // cycle. The audit's extra checks were merged into ohlcv_quality.flag_malformed_bars()
  // instead; data_integrity_repair.py --bad-bars remains available as a manual one-off.

  // online_learner REMOVED from scheduling 2026-08-31: its live CV AUC measured 0.5017
  // (2026-08-30 run, 266,396 outcomes) — a coin flip that kept an active model_registry row
  // and burned ~3.5min of the nightly Python-slot budget. Nothing reads online_sgd's output
  // in any scoring path (ml_ensemble's incremental warm-start is independent). The script
  // stays on disk for manual runs; its registry row is deactivated.
  // Warm-start LGBM ensemble on the last 3 days of newly-resolved outcomes (+20 boost rounds);
  // keeps the ensemble fresh daily without the cost of a full weekly retrain.
  await T.run('ml-ensemble-incremental', () => runPython('ml_ensemble.py', ['--incremental', '--incr-days', '3', '--label', 'triple_barrier'], 5 * 60_000));

  await T.run('ml-ensemble-score', () => pythonApi.scorePending());

  // Isotonic-recalibrate win_probability against realized WIN/LOSS so sizing/gating use
  // honest probabilities (the ensemble stack is overconfident). Runs after outcomes resolve.
  // Budget: measured 119s uncontended on 2026-07-31 against a 120_000 budget — a 1-second
  // margin, so it only ever passed on a fully idle box and was killed by the timeout on most
  // real runs. Same measure-then-budget correction as exit_labeler/exit_policy before it.
  await runPython('ml_calibration.py', [], 10 * 60_000)
    .catch(e => T.fail('ml_calibration', e));

  // PSI-based feature drift check — writes drift_score to dl_model_performance so
  // scoring_engine applies a win_probability haircut when distributions shift.
  // exit(1) from drift_detector means EMERGENCY_RETRAIN — a deliberate signal, not a crash, so the
  // step stays OK. Nothing is queued: the DL retrain it used to trigger was retired 2026-11-11
  // (AF-20261111-01); drift_score still feeds scoring_engine's win_probability haircut.
  // Budget: measured 57.2s uncontended on 2026-07-31 against a 60_000 budget — a 2.8-second
  // margin. This is a T.run() step (not a tolerated .catch()), so every timeout-kill failed the
  // WHOLE ml-daily-ops parent job: 32 of 66 runs (48%) had last_error='1 steps failed:
  // drift-detector', and the parent's last success was 2 days stale while every sibling step
  // had succeeded. A timeout message does not match the exit-code-1 branch below, so it
  // correctly rethrew — the defect was purely the budget, not the handling.
  await T.run('drift-detector', () =>
    runPython('drift_detector.py', [], 5 * 60_000).catch(async (e: any) => {
      if (e?.code === 1 || (e?.message || '').includes('exit code 1') ||
          (e?.message || '').includes('Command failed')) {
        console.log('[QUEUE] drift-detector: EMERGENCY_RETRAIN signalled (DL retrain retired; nothing queued)');
        return { stdout: '[DRIFT] EMERGENCY_RETRAIN', stderr: '' }; // step succeeds
      }
      throw e; // real crash — propagate
    })
  );

  // cs_ranker daily --score REMOVED 2026-08-31: its registry value 0.176 was read as an
  // AUC but is a held-out rank correlation (0 = chance; retest AF-20261227-23), and its weight in the unified blend is now zeroed
  // (unified_ranker.py REGIME_WEIGHTS). No point scoring a deactivated engine daily.

  // Winner attribution: which stocks actually flew today, did we have them flagged,
  // and which precursors preceded the move → rolling lift → tomorrow's candidate list.
  await runPython('high_flyer_retrospective.py', [], 10 * 60_000)
    .catch(e => T.fail('high_flyer_retrospective', e));

  // Push what the retrospective just computed. Its only reader was a v4 widget, and v4 is not
  // the default shell — so recall and wrong-direction numbers were being produced nightly and
  // read by nobody. Sent here rather than from a separate job so it can never report a stale
  // day. sendAccuracyDigest never throws; an accuracy report must not fail the ML chain.
  await sendAccuracyDigest();

  // Breakout classifier (Lever #4) -- moved here from the weekly retrain (2026-07-17): its
  // only training source, stock_ohlcv, updates once a day at EOD, so daily is the cadence
  // that actually tracks the data rather than going stale for most of the week.
  // T.run (not a bare .catch), ml-promotion-gate-review 2026-08-19: same gap as cs_ranker/
  // exit_policy/online_learner above -- breakout_classifier writes a promotion decision to its
  // baseline pickle file (model_promotion.file_staleness_override_applies) but its failure was
  // invisible to every monitor.
  // Train, then score once with whichever model is active (AF-20261119-18). It used to score
  // twice per run: a --score before training (yesterday's model, as a fallback if training
  // failed) and a --train --score after, which overwrote it. Scoring separately keeps the
  // fallback with one pass. Its blend weight in unified_ranker is 0 (AF-20261026-44); the
  // reader that keeps it scheduled is intraday_ranker.py's W_BREAKOUT.
  // The survivorship fill the classifier trains through admits a delisted symbol only when nse_symbol_isin
  // names its ISIN, and rejects one with no row (AF-20261213-08), so a stale table quietly shrinks the fill.
  // Newest CM bhavcopy only: one request when the file is out, up to seven look-backs when it is not.
  await runPython('nse_symbol_isin_fetcher.py', ['--recent'], 5 * 60_000)
    .catch(e => T.fail('nse_symbol_isin', e));
  await T.run('breakout-classifier-train', () => runPython('breakout_classifier.py', ['--train'], 30 * 60_000));
  await runPython('breakout_classifier.py', ['--score'], 3 * 60_000)
    .catch(e => T.fail('breakout_classifier score', e));
  // movement_predictor.py RETIRED from the nightly chain 2026-11-19 (AF-20261119-18): graded
  // no edge (open-entry 2026-09-11, measurement.md), never wired into any ranker or sizing,
  // and its only readers were monitors. A daily 30-min retrain of an unread no-edge model is
  // runtime cost, the same call as PEAD (above). Re-add only with a measured consumer.

  // Intraday feedback loop: paper-trade today's intraday recs vs the day's OHLC, then reverse-
  // engineer which signals preceded the winners → learned blend weights the ranker leans on.
  // 120s -> 300s (2026-09-22): this exact step took the ml-daily-ops run DEGRADED that evening
  // ("1 steps failed: intraday_outcome_resolver", job_run_history 15:49 UTC) on a timed-out
  // 120s budget, while a standalone re-run of the same script completed in 25.5s -- the
  // shortfall was evening-load contention (the runPython timeout clock starts AFTER the python
  // slot is acquired, so this was pure CPU/DB contention inside the chain, not queue wait), not
  // a workload change. 300s = 12x the measured standalone runtime, same headroom logic as
  // regime_detector.py's 2min -> 4min budget raise in processDlRegimeUpdate. Keep the
  // `.catch -> T.fail` shape: it reaches T.finish()'s verdict so the failure is REPORTED
  // without aborting the remaining steps (scripts/check_recurring_bugs.py's approved form).
  await runPython('intraday_outcome_resolver.py', [], 300_000)
    .catch(e => T.fail('intraday_outcome_resolver', e));
  await runPython('intraday_strategy_learner.py', [], 120_000)
    .catch(e => T.fail('intraday_strategy_learner', e));

  // Explicit budget (AF-20260927-12): 5 min is what the omitted argument used to mean. Measured 16-62 s
  // over 30 days (62 s on the 11-12 contended night), so 5 min is ~5x headroom, now stated, not implied.
  await T.run('reward-engine', () => runPython('reward_engine.py', [], 5 * 60_000));
  // rl_agent (Q-learning over signal episodes) REMOVED 2026-08-31: zero demonstrated edge
  // anywhere in the platform's measurement history (docs/measurement-history.md), and its
  // --update path only recomputed Q-values for rows nothing else creates. rl_q_table /
  // rl_episodes dropped with it. The ranker's identically-named _passes_rl_gate is UNRELATED
  // (a realized-track-record veto over recommendation_log) and stays.

  const { computeSignalTypeStats } = await import('./technicalSignalsService');
  await T.run('signal-type-stats', () => computeSignalTypeStats());

  // news_symbol_link (news_sentiment_items -> symbol index) was built as a ONE-TIME manual
  // backfill on 2026-07-31 and never touched again -- 3,754+ articles published since (found
  // 2026-08-06 while tracing why a real, correctly-tagged, 24h-old bullish CELLO catalyst
  // never influenced its score) had zero linkage rows. The writer is idempotent
  // (ON CONFLICT(news_id, symbol) DO NOTHING, no destructive rebuild in the normal case) and
  // measured 29s uncontended against the live DB -- cheap enough to run nightly, last in this
  // chain so it picks up the day's full news-collection cycles (GNews runs up to every 6h).
  // No dataQualityChecks.ts entry needed: this is a derived index built entirely from two
  // already-monitored tables (news_sentiment_items, nse_stocks), not a new external datasource.
  await T.run('news-symbol-link', () => runPython('data_integrity_repair.py', ['--news-link'], 5 * 60_000));

  // Everything the ranking does not read runs next, in its own job, so it cannot delay the ranking
  // or fail the run the ranking waits for.
  await enqueueNightlyExtras().catch(e => T.fail('ml-nightly-extras hand-off', e));

  // Surface the real per-step outcomes (and a degraded job state if any failed) instead of the
  // old blanket 'success' the completed handler used to stamp on all of these.
  //
  // The job-level result now matches what finish() already writes to the dashboard. It used to
  // be an unconditional `{ success: true }`, so a run where every Python step failed completed
  // green at the BullMQ level while the monitor showed it red (ACTION_ITEMS #16). Reported, not
  // thrown -- this chain runs for hours and throwing would hand it to BullMQ's retry machinery
  // to re-run in full over one failed step.
  const verdict = T.finish();
  await alertFailedSteps('ml-daily-ops', verdict);
  return { success: verdict.ok, failedSteps: verdict.failedSteps };
}

/** Queued by ml-daily-ops as its last step (holiday mornings included), never on a clock. */
async function enqueueNightlyExtras(): Promise<void> {
  if (!mlNightlyExtrasQueue) throw new Error('ml-nightly-extras queue is not initialised');
  await mlNightlyExtrasQueue.add('ml-nightly-extras', {}, { removeOnComplete: 3, removeOnFail: 3 });
}

/**
 * The nightly steps whose output no score, model or ranking reads: grading reports, page data and
 * vendor archives. Reader map: docs/audits/2026-12-24-nightly-steps.md. A step whose output starts
 * feeding the ranking belongs in processMlDailyOps; nightlyCoreExtrasSplit.test.ts lists the rest.
 *
 * The graders come first because they judge the ranking published last night: the 22:30 ranking no
 * longer waits for this job, so a grader that ran late could read tonight's calls instead.
 */
async function processMlNightlyExtras(): Promise<{ success: boolean; failedSteps: string[] }> {
  const T = new StepTracker('ml-nightly-extras');

  // Frozen forward test + selective-accuracy report (2026-10-06): grades the published ranking after costs
  // against the equal-weight liquid universe per coverage tier, on independent windows. Read-only apart from
  // the app_settings snapshot; exits 2 on protocol drift so a changed rule is reported, not blended in.
  // Needs today's prices and outcomes, which ml-daily-ops finished before queueing this job.
  await runPython('forward_test_report.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('forward_test_report', e));

  // Published Buys closed at the first of stop, target or deadline, with their win rate (AF-20261224-95). Read-only
  // apart from its app_settings snapshot; exits 2 on protocol drift; watched by `plan-ledger-freshness`.
  await runPython('plan_ledger.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('plan_ledger', e));

  // Pre-registered gap-up delay shadow (AF-20261126-15): appends each newly gradeable day to one app_settings
  // snapshot, changes no score or entry time, exits 2 on protocol drift; watched by `gap-up-delay-shadow-freshness`.
  // Takes seconds: a 78-day replay ran in 28 s, and a night adds one day.
  await runPython('gap_up_delay_shadow.py', ['--persist'], 5 * 60_000)
    .catch(e => T.fail('gap_up_delay_shadow', e));

  // Market Lab agreement shadow log (docs/audits/2026-12-17-market-lab-agreement-shadow-preregistration.md): stores each
  // Market Lab signal beside our as-of call, changes no score; exits 2 if its ledger is missing; watched by
  // `market-lab-agreement-shadow-recency`.
  await runPython('market_lab_agreement_shadow.py', ['--persist'], 2 * 60_000)
    .catch(e => T.fail('market_lab_agreement_shadow', e));

  // Pre-registered combined reversal + delivery forward arm (AF-20261203-01, docs/audits/2026-12-03-...): grades each
  // newly gradeable 5-session cohort once into one app_settings snapshot, changes no score or call, exits 2 on protocol
  // drift; watched by `combo-reversal-shadow-freshness`. Runs after the day's bhavcopy/delivery rows are in.
  await runPython('combo_reversal_shadow.py', ['--persist'], 5 * 60_000)
    .catch(e => T.fail('combo_reversal_shadow', e));

  // Shadow arms + objective-regime scorecard + alerts (2026-10-09, AF-20261008-16/-17). Same contract as the
  // forward test: read-only apart from one app_settings snapshot, never changes a score, watched by
  // `accuracy-scorecard-freshness`. ~50 s measured against the live DB.
  await runPython('accuracy_scorecard.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('accuracy_scorecard', e));

  // Learning loop (AF-20261119). Why each published Buy missed (one primary cause per miss), then the
  // pre-registered champion/challenger test of every shadow arm against the published ranking. The gate reads
  // the scorecard snapshot written just above. Both are read-only apart from their own outputs and never change a
  // score; watched by `call-attribution-freshness` and `ranker-challenger-gate`. The gate exits 2 on protocol drift.
  await runPython('call_attribution.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('call_attribution', e));
  await runPython('ranker_challenger_gate.py', ['--persist'], 2 * 60_000)
    .catch(e => T.fail('ranker_challenger_gate', e));

  // Frozen paper book (2026-10-27, AF-20261026-73): trades the ranking as a 10-name low-turnover long book
  // after costs and grades it against 200 random books with the same mechanics. Same contract as the
  // forward test (one app_settings snapshot, exits 2 on protocol drift); watched by `paper-book-freshness`.
  await runPython('paper_book.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('paper_book', e));
  // Pre-registered sizing shadow (2026-11-11, AF-20261111-02): re-weights the paper book's own holdings by a
  // breakout-adjusted volatility forecast vs a vol-only one; forward from 2026-11-12, verdict after 60 sessions.
  // Must run after paper_book.py (same holdings). Exits 2 on protocol drift; watched by `sizing-shadow-freshness`.
  await runPython('sizing_shadow_arm.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('sizing_shadow_arm', e));
  // Pre-registered paper test (2026-12-25, AF-20261225-02): published Buys held 10 sessions in names trading Rs 50 crore
  // or more a day, calls from 2026-12-28. Changes no score; exits 2 on protocol drift; watched by `liquid-hold-shadow-freshness`.
  await runPython('liquid_hold_shadow.py', ['--persist'], 5 * 60_000)
    .catch(e => T.fail('liquid_hold_shadow', e));

  // Results-season preview (2026-10-27): rebuilds every quarterly result since 2023-03 point-in-time, grades the
  // frozen ep-v2 forecast walk-forward, scores the next 21 days of reporters and appends them to
  // earnings_preview_snapshots so each call is graded against the result it preceded. Research only: never
  // writes a ranking or component score; exits 2 on protocol drift. ~95 s measured against the live DB.
  await runPython('earnings_preview.py', ['--persist'], 6 * 60_000)
    .catch(e => T.fail('earnings_preview', e));

  // Archive-only baseline observations cannot supply past consensus revisions.
  // This shadow report starts from actual receipt times and never changes a trading score.
  await runPython('earnings_revision_shadow.py', ['--persist'], 2 * 60_000)
    .catch(e => T.fail('earnings_revision_shadow', e));

  // Fridays only (IST): the week's attribution + challenger verdicts as one Telegram message. Never throws.
  await sendLearningReview();

  // Measured 83.6s standalone (2026-08-08) -- well inside the implicit 5min default -- but it
  // runs here alongside ~15 other ml-daily-ops steps hitting the same DB, and 11 of its last
  // 116 scheduled runs (9.5%) timed out at that default under that contention (incl. the run
  // right before this fix, which failed ml-daily-ops outright since this is a T.run() step).
  // Same "give it real headroom for a once-daily batch step" pattern already applied to
  // screener_performance.py/quant-eod-sync/alphaQuant.score elsewhere in this file.
  // The 2026-12-15 run had grown to 235,590 resolved outcomes and hit the 15min budget under
  // nightly DB contention. Prior 224k-row runs completed in ~7min; double the old budget to
  // 30min, leaving clear headroom while the parent job's 390min grace remains unchanged.
  await T.run('performance-tracker', () => runPython('performance_tracker.py', ['--horizon', '5'], 30 * 60_000));
  await runPython('performance_tracker.py', ['--horizon', '15'], 30 * 60_000)
    .catch(e => T.fail('performance_tracker(15)', e));

  // Now a windowed batch-resolve (was per-row N+1, routinely blew the old 180s
  // timeout on any real backlog) — give it real headroom.
  await runPython('live_screener_resolver.py', [], 20 * 60_000)
    .catch(err => T.fail('live_screener_resolver.py', err));

  // AF-20261120-01: the exchange's own screens replace two Trendlyne steps refused with HTTP 405 every night
  // from 2026-11-18 (smartoptions F&O activity, equity market-insight). Most-active contracts and OI spurts are
  // dated by NSE's closing-snapshot timestamp; announcements re-read 3 days so a missed night is filled.
  await runPython('nse_fo_activity_fetcher.py', [], 2 * 60_000)
    .catch(e => T.fail('nse_fo_activity', e));
  await runPython('nse_corporate_announcements_fetcher.py', ['--days-back', '3'], 2 * 60_000)
    .catch(e => T.fail('nse_corporate_announcements', e));

  // NSE's own primary-market IPO calendar (current/upcoming/past issues) → nse_ipo_calendar.
  // Promoted 2026-07-30 via the `nse` (NseIndiaApi) package -- genuinely new data, no prior
  // fetcher in this codebase covered the IPO calendar.
  await runPython('nse_ipo_calendar_fetcher.py', [], 60_000)
    .catch(e => T.fail('nse_ipo_calendar_fetcher', e));

  // MarketsMojo daily-cadence series (onboarded 2026-08-11, backfilled once, never scheduled
  // until now — their dataQualityChecks entries were set at warnDays 3/failDays 5 with no job
  // to satisfy them, so the monitor would have gone red from ~2026-08-14 onward).
  //
  // The "it starts hurting, add a --since" case the old comment here anticipated had already
  // happened and nobody had looked: measured 2026-08-12, this step was SIGKILLed at its 40-min
  // budget EVERY night having covered 214 of 1,792 symbols (12%), after writing 2,010,101 rows
  // to gain 2,787 genuinely new ones. getCardInfo still has no since-parameter — the whole
  // ~9,900-row series arrives regardless — so the fix is on the write side (skip dates already
  // stored, live-measured 13 rows/symbol instead of 9,876) plus an 8-worker fetch (2.02s/symbol
  // serial = 61.7 min, which no budget could have absorbed). Now ~9 min; 30 gives real headroom.
  // 2026-09-15: timed out at 20min under contention (ml-daily-ops reported
  // "1 steps failed: marketsmojo_technical_fetcher"), cascading to DL Engine Inference going
  // stale and the Telegram DI report being ~24h late. 30min absorbs the worst observed spikes.
  // --full forces a complete re-upsert if the vendor ever restates history.
  // 30min → 40min (AF-20260917-24): 30 was sized as "absorbs the worst observed spikes" and
  // was exceeded on 2026-09-17 inside the connection-pool collapse. If this clips again at
  // 40min on a NORMAL night, the fix is the fetcher's own worker count, not this budget.
  await runPython('marketsmojo_technical_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('marketsmojo_technical_fetcher', e));
  // 81 indices, one call each — the BSE-family/sectoral coverage macro_asset_prices lacks.
  await runPython('marketsmojo_index_fetcher.py', [], 10 * 60_000)
    .catch(e => T.fail('marketsmojo_index_fetcher', e));

  // InvestSights rolling PE-band chart (same batch) → investsights_pe_band_history. Corrected
  // 2026-08-14 to the real /market/pe-band/{symbol} path (the initial /fundamentals/{symbol}/
  // pe-band guess 404s -- see the fetcher's own docstring). 20 min budget: one request per
  // symbol; append-only since 2026-11-18 (the vendor restates history from current bands).
  await runPython('investsights_pe_band_fetcher.py', ['--limit', '300'], 20 * 60_000)
    .catch(e => T.fail('investsights_pe_band_fetcher', e));

  // InvestSights per-stock filings/announcements/concall/rating documents (same batch) →
  // investsights_announcement_intel. --limit 200 (heavier payload per symbol than the
  // fundamentals fetcher above, up to ~44 nested filing items/symbol).
  await runPython('investsights_announcement_intel_fetcher.py', ['--limit', '200'], 15 * 60_000)
    .catch(e => T.fail('investsights_announcement_intel_fetcher', e));

  // Superstar-investor conviction tracking (InvestSights) — per-stock entry/exit/increase/
  // decrease by named investors, closing the gap the 2026-08-03 urls.txt field analysis
  // flagged as this platform's top new-data opportunity. ~60 sequential per-investor requests;
  // 5 min budget is generous headroom over the measured sub-minute runtime.
  await runPython('investsights_investor_activity_fetcher.py', [], 5 * 60_000)
    .catch(e => T.fail('investsights_investor_activity_fetcher', e));

  const verdict = T.finish();
  await alertFailedSteps('ml-nightly-extras', verdict);
  return { success: verdict.ok, failedSteps: verdict.failedSteps };
}

// ── Trendlyne checklist cycle processor (self-rescheduling, random interval) ──

async function processTrendlyneChecklistCycle(_job: Job): Promise<{ skipped: boolean }> {
  const queue = trendlyneChecklistCycleQueue!;
  let nextDelayMs = randomDelayMs(15, 45);
  try {
    // Checklist fundamentals (5yr PAT trend, sales growth, etc.) have no intraday sensitivity —
    // unlike trendlyne-intraday-scan/confluence-compute, this job previously had NO market-hours
    // gate at all, so it kept ticking straight through 09:15-15:30 IST, adding concurrent
    // Trendlyne request load on top of the intraday scan's own calls (2026-08-04 job-timing
    // audit). Skip-and-reschedule during market hours, same pattern as every other gated job.
    if (await isMarketOpen()) {
      console.log('[TRENDLYNE-CHECKLIST] Skipped — market hours (checklist data has no intraday sensitivity)');
      // Skipped is not a success -- same bug class fixed for technical-signals, intraday-
      // fetcher, live-screener-collect and trendlyne-intraday-scan (2026-08-12): the
      // completed handler below used to stamp 'success' over this queue's real last outcome.
      return { skipped: true };
    }
    const now = Date.now();
    let { cycleStartedAt, cycleCompletedAt } = await getCycleState();

    if (isDormant(now, cycleCompletedAt)) {
      nextDelayMs = DORMANT_RECHECK_MS;
      return { skipped: false };
    }

    if (shouldStartNewCycle(cycleStartedAt, cycleCompletedAt, now)) {
      await startNewCycle(now);
      cycleStartedAt = now;
    }

    const pending = await getPendingStocksForCycle(cycleStartedAt!);

    if (pending.length === 0) {
      await completeCycle(now);
      nextDelayMs = DORMANT_RECHECK_MS;
      return { skipped: false };
    }

    const batch = pickRandomBatch(pending, 10, 15);
    for (const stock of batch) {
      try {
        const result = await fetchTrendlyneChecklist(stock.tlid);
        if (result) {
          await upsertChecklistResult(stock.symbol, result, Date.now());
        } else {
          await markChecklistAttempted(stock.symbol, Date.now());
        }
      } catch (e: any) {
        console.warn(`[TRENDLYNE-CHECKLIST] Failed for ${stock.symbol}:`, e.message);
        await markChecklistAttempted(stock.symbol, Date.now());
      }
      await new Promise(r => setTimeout(r, 1000 + Math.random() * 1000));
    }

    console.log(`[TRENDLYNE-CHECKLIST] Processed ${batch.length} stocks this run.`);
    return { skipped: false };
  } finally {
    await queue.add('checklist-cycle-tick', {}, { delay: nextDelayMs, removeOnComplete: 3, removeOnFail: 3 });
  }
}

// ── ML weekly DATA prep (fetch + labelling) ───────────────────────────────────
/**
 * Split out of processMlWeeklyRetrain 2026-09-12 (AF-20260912-13). Two reasons, both measured:
 *
 * 1. MEMORY. The Saturday window ran ml-weekly-retrain's fetch prologue, its training half and
 *    dl-retrain-weekly concurrently. Live peaks that day: strategy_optimizer.py 16.87GB +
 *    dl_trainer.py 13.50GB on a 23.5GB box -- commit hit 94.3% of 82GB with 339MB available and
 *    102,856 pages/sec. MAX_PYTHON_CONCURRENT is a COUNT (5) and PY_CHILD_MEM_LIMIT_MB is
 *    PER-TREE (20GB), so both jobs were individually legal and jointly fatal; pythonRunner.ts's
 *    own comment already says 'It is per job tree, not per host: 5 slots can still sum past RAM.'
 *
 * 2. A TRAIN JOB MUST NOT FETCH. Training reads the DB; fetching is a separate weekday concern.
 *    Market data cannot change over a weekend at all -- stock_ohlcv holds ZERO Sat/Sun bars --
 *    and the fundamentals this block pulls are quarterly/monthly, not weekly (measured
 *    2026-09-12: finstack_cashflow_history's newest period_end is 2026-06-30 across 6 distinct
 *    periods; marketsmojo_shareholding_history's periods are quarter-ends).
 *
 * The fetch budgets here sum to ~513 min, which is also why dl-retrain-weekly's '+60min' cron
 * offset and its 'after ml retrain' comment were never true: ml-weekly-retrain's last three
 * runs measured 87.4 / 110.7 / 192.7 min, so the DL job always started mid-fetch.
 *
 * outcome_resolver + exit_labeler come along deliberately: they are label PREP, not training,
 * and exit_policy.py --train depends on exit_labeler having run. Landing labels on Friday
 * strengthens that ordering instead of racing it inside one chain.
 */
async function processMlWeeklyData(_job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[] }> {
  const T = new StepTracker('ml-weekly-data');
  // Keep index_provider_map in sync with live provider index lists.
  await runPython('sync_mc_index_map.py', [], 60_000)
    .catch(e => T.fail('sync_mc_index_map', e));
  // The Trendlyne index id map changes rarely, so a failed refresh (a 403, AF-20261113-26) keeps
  // the stored ids usable and must not mark the whole job DEGRADED; with no stored ids it is a
  // real failure. ponytail: the map has no synced-at stamp, so ids Trendlyne renumbers go
  // unnoticed until a refresh succeeds; add a stamp + age check if that starts to matter.
  await withTrendlyneSlot(() => runPython('sync_tl_index_map.py', [], 60_000))
    .catch(async e => {
      const stored = await dbGet<{ n: number }>(
        "SELECT count(*)::int AS n FROM index_provider_map WHERE provider = 'trendlyne'").catch(() => undefined);
      return (stored?.n ?? 0) > 0 ? T.soft('sync_tl_index_map', e) : T.fail('sync_tl_index_map', e);
    });
  await runPython('sync_nt_fno_symbols.py', [], 60_000)
    .catch(e => T.fail('sync_nt_fno_symbols', e));
  // Refresh earnings beat/miss history (quarterly data, no need to run daily).
  await runPython('earnings_surprise_fetcher.py', [], 20 * 60_000)
    .catch(e => T.fail('earnings_surprise_fetcher', e));
  // MoneyControl block-deal HISTORY (AF-20260914-02). NSE's historical ranges have answered 503
  // on every probe since 2026-09-14 (30/30 dates re-confirmed 09-17 and 09-18), so block_deals
  // could be kept current by the daily NSE `--days 1` path but never backfilled -- and the
  // tickertape crawl that supplied 8,849 of its 8,921 rows is small/mid-cap heavy, leaving
  // RELIANCE/TCS/INFY/HDFCBANK with ZERO rows. That made feature_store.block_deal_* structurally
  // empty for precisely the most liquid names.
  //
  // WEEKLY, not daily, and the cadence is the point: this endpoint returns a symbol's ENTIRE
  // history on every call, so re-walking it daily is write amplification for a handful of new
  // deals that the daily NSE path already captures (recurring-bugs.md: "fetch cadence must match
  // the DATA's own cadence, not the job's convenience"). Its role here is backfill and repair.
  // Measured live 2026-09-18: RELIANCE walks 4 pages to 32 deals reaching 2024-11-06, ~1.5s/symbol.
  await runPython('mc_block_deal_history_fetcher.py', ['--limit', '300'], 20 * 60_000)
    .catch(e => T.fail('mc_block_deal_history_fetcher', e));
  // MF holdings: mf_holdings_fetcher.py REWRITTEN 2026-08-13 -- its old source
  // (mfapps.indiatimes.com's MFPortfolioHolding.cms) was dead (confirmed live, 404 for every
  // symbol, upstream retired). Repointed at ET's shareholding-pattern endpoint
  // (marketservices.indiatimes.com), keyed by the standard ET companyid instead of bse/nse
  // codes -- also fixes a hard LIMIT 200 in the old ID-resolution path. Quarterly disclosure
  // data, weekly crawl is generous.
  await runPython('mf_holdings_fetcher.py', [], 20 * 60_000)
    .catch(e => T.fail('mf_holdings_fetcher', e));
  // MarketsMojo quarterly-cadence series (onboarded 2026-08-11, backfilled once, never
  // scheduled). Weekly, not daily: the vendor only restates these on results/filing days, and
  // their dataQualityChecks entries are warnDays 45 to match. ~1,824 stocks x 0.5s ≈ 15 min each.
  await runPython('marketsmojo_financials_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('marketsmojo_financials_fetcher', e));
  await runPython('marketsmojo_shareholding_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('marketsmojo_shareholding_fetcher', e));
  // nse_shareholding_master_fetcher.py is its own quarterly job, `nse-shareholding-master`
  // (operations.jobs.ts, AF-20261211-06), not a weekly step: it only has news on the 21st-day filing deadline.
  await runPython('marketsmojo_fintrend_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('marketsmojo_fintrend_fetcher', e));
  // Frozen forward test of the score just captured (AF-20261019-02); reads only, seconds.
  await runPython('fintrend_forward_test.py', ['--persist'], 10 * 60_000)
    .catch(e => T.fail('fintrend_forward_test', e));
  // FinStack MCP quarterly cash-flow (onboarded 2026-09-01): the platform's first real
  // QUARTERLY CFO/CFI/CFF/capex/FCF history, fetched by speaking MCP stdio to
  // `python -m finstack.server` (whose cash_flow tool wraps yfinance quarterly_cashflow).
  // Coverage is a SUBSET of NSE names (live-verified: INFY/TCS/WIPRO yes, RELIANCE no) —
  // missing symbols are skipped via the tool's error envelope, never fabricated. Weekly for
  // the same restates-on-results-days reason as the trio above; host needs finstack
  // pip-installed for the PATH python (see finstack_cashflow_fetcher.py's docstring).
  //
  // AF-20260912-14 (after this step's abort failed the verdict 3 weeks running — 09-10
  // "25 symbols rate-limited", 09-11, 09-12): the fetcher now crawls INCREMENTALLY —
  // a 90d checked-marker skip (finstack_cashflow_checked), a 250-symbol date-rotated batch,
  // a pool-wide throttle governor, and an ET annual fallback into et_cashflow_history for
  // the batch (financial_ratios_fetcher's own harvest, reused — separate table, no source
  // mixing). Its exit rule: 0 when any row was written anywhere (Yahoo or ET; DEGRADED
  // stderr still fires for the digest), 1 only for a throttled-and-wrote-nothing outage.
  // Steady state after convergence is a near-no-op like the marketsmojo trio; the residual
  // quarterly backfill converges over ~8 runs and no longer depends on this job's wall time.
  await runPython('finstack_cashflow_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('finstack_cashflow_fetcher', e));

  // SEBI PIT insider filings -> insider_transactions. Moved off the nightly chain 2026-08-13
  // (14m47 of the critical path to re-scrape a 90-day window that changes weekly at most), and
  // the comment recording that move said it had gone "to the weekly retrain" -- but it was
  // never actually added here. Live-verified 2026-09-10: NO invocation existed in queues.ts or
  // jobs/*.jobs.ts, no `job_heartbeat` row and no `job_run_history` entry for it, and the table
  // had frozen at transaction_date 2026-05-02 (~131 days stale, up from the 75.3d recorded when
  // it was first flagged). It had run nowhere for 28 days. (AF-20260910-16.)
  //
  // Why nothing caught it: `insider-trades-recency` is deliberately warn-only because SEBI PIT
  // filings are genuinely event-driven and sparse (data-sources.md's "sparse by nature" case).
  // A warn-only freshness check cannot tell "sparse" from "the writer is gone", so that
  // exemption is exactly the cover a dead fetcher needs -- which is why the durable guard here
  // is queuesMovedStepsAreScheduled.test.ts, not a tighter threshold on the freshness check.
  //
  // `.catch` (not T.run) deliberately: this feeds insider_features.py's 90d rolling ratio, which
  // degrades gracefully to the last landed window. The weekly retrain is already budget-strained
  // (AF-20260910-13), so a slow filing feed must not fail the parent job that also trains models.
  await runPython('insider_transactions_fetcher.py', [], 40 * 60_000)
    .catch(e => T.fail('insider_transactions_fetcher', e));
  // Trendlyne EPS/DivYield series + DVM scores — 2 calls/stock (PE/PB dropped: MC's daily
  // fetch already covers them, fed into the same history tables — see mc_pricefeed_fetcher.py).
  // Scoped to scripts/stocklist.json (~2005 stocks), not the full tlid universe: 2005 stocks
  // × 2 API calls × 0.5s = ~34 min; 150 min timeout is generous headroom
  await withTrendlyneSlot(() => runPython('trendlyne_fundamentals_fetcher.py', [], 150 * 60_000))
    .catch(e => T.fail('trendlyne_fundamentals_fetcher', e));
  // Analyst consensus + price targets: REMOVED from this weekly chain 2026-09-01 —
  // now a dedicated daily BullMQ job (analyst-estimates-sync-daily, sync.jobs.ts,
  // Mon–Fri 14:15 UTC). The hybrid direct-engine rewrite (~2.5 min full universe vs
  // the old ~47 min sequential crawl) made daily cadence cheaper than the old weekly
  // slot; keep cadence claims in sync with jobRegistry.ts's 'analyst-estimates-sync'.
  // The 15 per-stock endpoints extra_features_parser.py does NOT read (ml-daily-ops fetches the
  // 5 it does, nightly). No feature consumes these today — they are kept warm for future
  // feature work, which is a weekly-cadence need, not a reason to spend the nightly window on
  // them. Drop this step rather than let it grow if nothing has parsed them by the next audit.
  await withTrendlyneSlot(() => runPython('extra_endpoints_fetcher.py', ['--scope', 'weekly'], 90 * 60_000))
    .catch(e => T.fail('extra_endpoints_fetcher (weekly scope)', e));
  // insider_transactions_fetcher.py: moved off the nightly chain 2026-08-13 (14m47/night for a
  // feed measured 73.7 days stale), then dropped from this weekly slot entirely 2026-08-14 --
  // NSE's corporates-pit endpoint ignores its own from/to params, so the table it fills
  // (insider_transactions) can structurally never gain a new row regardless of cadence
  // (confirmed live: still MAX(transaction_date)=2026-05-02 after 3+ months of nightly-then-
  // weekly runs). The real ML feature source switched to insider_trades (MoneyControl +
  // Tickertape, fresh to ~1 day) back on 2026-08-07 -- compute_and_write_features() in the same
  // .py file already reads from insider_trades, not this fetch. The 30-min slot bought nothing.
  // Fetcher file, insider_transactions table, and its data-quality check are left in place
  // (still runnable by hand if NSE's endpoint is ever fixed) -- only the schedule is removed.
  // trendlyne_adv_tech_fetcher.py + trendlyne_price_analysis_fetcher.py moved to the
  // trendlyne-midweek queue (Tuesday) to de-conflict from this Sunday batch.
  // trendlyne_overview_fetcher.py moved into company-profiles-sync (dedupes the
  // overview-second-part call both used to make independently).
  // financial_ratios_fetcher.py + working_capital_fetcher.py moved to the
  // trendlyne-ratios-monthly queue (rewritten against ET_Stats — see Tasks 5-6).
  // Best-effort: a resolver blip must NOT skip the ml_ensemble --train below (the whole
  // point of the weekly job). Every step here is idempotent and independently catchable.
  // 15min, EXPLICIT — same implicit-default landmine the weekly performance_tracker calls hit
  // (AF-20260927-12): runPython without a third arg is a 5-min budget. These measured <60s each
  // on 2026-09-26 (batch-capped at 2,000 pending signals) so they fit today, but a data-size
  // jump must fail loudly past a real budget, not at an accidental 300s ceiling.
  await runPython('outcome_resolver.py', ['--horizon', '5'], 15 * 60_000)
    .catch(e => T.fail('weekly outcome_resolver(5)', e));
  await runPython('outcome_resolver.py', ['--horizon', '15'], 15 * 60_000)
    .catch(e => T.fail('weekly outcome_resolver(15)', e));
  // Run exit labeler to resolve excursions. Unlike the daily-ops call (--limit 500), this
  // one is unbounded — it's the weekly catch-up sweep for the full backlog since last
  // Sunday — so it needs real headroom; 10min was SIGTERM-killing it most weeks (2026-07-19).
  await runPython('exit_labeler.py', [], 30 * 60_000)
    .catch(e => T.fail('exit_labeler', e));
  const verdict = T.finish();
  await alertFailedSteps('ml-weekly-data', verdict);
  return { success: verdict.ok, failedSteps: verdict.failedSteps };
}


// ─── DL Python runner ────────────────────────────────────────────────────────

async function processMlWeeklyRetrain(_job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[] }> {
  // Dashboard sub-tasks (ml-ensemble-train) run under T.run so their monitor
  // state reflects the REAL outcome via T.finish() — not the blanket 'success' the completed
  // handler used to stamp. Untracked steps stay best-effort with console.warn.
  const T = new StepTracker('ml-weekly-retrain');
  // Fetch + labelling moved to processMlWeeklyData (ml-weekly-data, Friday) 2026-09-12,
  // AF-20260912-13 -- see that function's docstring for the measured reason. This job is now
  // TRAIN-ONLY and reads the database; it must not regain a fetcher.
  // Retrain the exit policy models. Growing-dataset timeout history: 10min killed it
  // deterministically once signal_excursions reached ~145k rows (bumped to 20min on
  // 2026-07-26, measured 703s uncontended at that size); by the 2026-08-23 run the table had
  // grown to 362k trainable rows (+151%) and 20min became deterministic too -- killed at
  // exactly 1,200,000ms two weeks running (2026-08-17 silently, 2026-08-23 surfaced via
  // job_heartbeat), leaving the live model >1 week stale both times. Re-timed standalone
  // 2026-08-24: ~2,090s (~35min) wall at 362k trainable rows (309k after the fundamentals
  // as-of join) -- confirmed past capacity, not contention; bumped 20min -> 45min, which
  // leaves headroom for roughly another doubling. If it times out again, re-time the script
  // standalone first (contention vs capacity) -- GradientBoosting fits 4 models (2 targets x
  // split-fit + refit-all) at n_estimators=300, so runtime scales with row count. Safe to
  // extend: no chain-level budget wraps this processor (only ml-daily-ops/quant-eod-sync get
  // withJobTimeout) and this worker's 6h lockDuration dwarfs the added 25min.
  // T.run (not a bare .catch), ml-promotion-gate-review 2026-08-19: exit_policy writes a
  // promotion decision to model_registry on every run, and this step's --train call has already
  // timed out silently in production (2026-08-17) with nothing surfacing it beyond this log line
  // -- same fix already applied to ml-ensemble-train below.
  // 2026-08-29: hit the 45min ceiling again (bumped from 20min just 5 days earlier, 2026-08-24)
  // -- the real fix is exit_policy.py's own MAX_TRAINING_ROWS cap (added this session, keeps its
  // query's row count roughly flat instead of growing every week); this bump to 60min is a
  // margin against transient contention on top of that, not a second "wait for it to keep
  // growing" deferral.
  // 2026-09-10: timed out at 60min again (AF-20260910-13). Per the instruction above, the
  // script was re-timed STANDALONE before touching this number rather than bumped a fourth
  // time: 06:04:45Z -> 06:49:54Z = 45m09s, exit 0, on 150k excursions (holdout n=12,790), with
  // the full platform live around it. So this is contention, not capacity -- MAX_TRAINING_ROWS
  // is holding the row count flat as intended. 90min = ~2x the measured standalone run, which
  // covers the >1.33x contention factor the chain actually exhibits instead of the 33% margin
  // that kept failing. Still safe per the note above: nothing wraps this processor in a
  // chain-level budget and the worker's 6h lockDuration dwarfs it.
  // 2026-09-15: timed out at 90min (5400s) on 2026-09-12 under concurrent ml-weekly-retrain
  // load. 120min = ~2.66x measured standalone (45min), absorbing the worst observed contention.
  await T.run('exit-policy-train', () => runPython('exit_policy.py', ['--train'], 120 * 60_000));
  // --tune runs Optuna hyperparameter search (this is what took the model from AUC 0.70 to
  // 0.757 in the first place) — without it, every scheduled retrain silently falls back to
  // untuned defaults, which measured ~0.20 AUC worse on held-out test in one observed run.
  // Soft failure: if ml-ensemble-train crashes (e.g. ValueError in score_pending), log the
  // warning but let the weekly job continue to breakout_classifier, strategy-optimizer, etc.
  // and always reach T.finish() so the heartbeat is written.
  // 2026-12-13: killed at its 90min budget in the 12-13 chain (training rows had grown: 26 -> 90+ min over recent
  // weeks). Re-run alone the same day: 16:05:55 -> 17:23:29 = 77.6min, exit 0, registered id 442 (so 90min left 16%
  // headroom, not the 2x the neighbouring steps carry). 150min = 1.9x that measurement; the worker lockDuration
  // (6h) and the job's graceMinutes (390) still dwarf it.
  await T.run('ml-ensemble-train', tolerateCompletedCrash(T, 'ml-ensemble-train',
    () => runPython('ml_ensemble.py', ['--train', '--tune', '--score', '--label', 'triple_barrier'], 150 * 60_000)))
    .catch(e => T.fail('ml-ensemble-train', e));
  // cs-ranker-train REMOVED 2026-08-31 alongside the daily score and the blend weight:
  // its 0.176 is a held-out rank correlation, not an AUC below a coin flip. Retest: AF-20261227-23.
  // strategy-optimizer and backtest-optimizer left this schedule 2026-12-22 (AF-20261222-80): they
  // rewrote live weights and thresholds from past data with no forward test. Both still run by hand.
  await runPython('backtester.py', ['--start', '2023-01-01'], 30 * 60_000)
    .catch(e => T.fail('backtester', e));
  // 15min, EXPLICIT -- both calls previously omitted the third arg and inherited runPython's
  // 5-min default. 2026-09-26 12:37Z the h=15 pass was killed at exactly 300,000ms mid-run
  // (114k outcome rows) -> 'weekly performance_tracker(15)' failed -> whole job DEGRADED;
  // the h=5 pass survived at 4m46s only by luck. Same workload the daily chain already gives
  // 15 * 60_000 (see its performance-tracker step); standalone daily runs measure 3m14s-4m32s,
  // so 15min ~= 3x measured worst. AF-20260927-12.
  await runPython('performance_tracker.py', ['--horizon', '5'], 15 * 60_000)
    .catch(e => T.fail('weekly performance_tracker(5)', e));
  await runPython('performance_tracker.py', ['--horizon', '15'], 15 * 60_000)
    .catch(e => T.fail('weekly performance_tracker(15)', e));
  // Factor-edge validation: does each candidate vendor/derived score actually predict forward
  // returns? Persists rank IC + cross-sectional AUC per horizon/regime to factor_edge_history so a
  // score that crosses the usable threshold surfaces as history accumulates. Advisory only —
  // nothing sizes on these yet (DVM is still LOW-DATA; re-evaluated every weekly run).
  await runPython('factor_edge.py',
    ['--table', 'trendlyne_dvm_scores', '--scores', 'd_score,v_score,m_score',
     '--horizons', '5,10,21,63', '--by-regime', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (dvm)', e));
  // Same discipline applied to our OWN 8 unified_ranker.py engines, not just third-party scores:
  // does screener/ml/cs/confluence/technical/dl/breakout/smart_money each actually predict
  // forward returns, or is it dead weight in the blend? Advisory only for now (see
  // engine_edge_weight/edge_adjusted_engine_score below, flag-gated off) -- this just measures.
  // unified_score is FIRST in this list deliberately. Until 2026-08-21 it was absent entirely:
  // the 8 component engines were graded weekly while the canonical blended output every
  // dashboard actually shows had NEVER been measured by this harness (checked live:
  // 0 rows in factor_edge_history WHERE score_col='unified_score'). That is the one number a
  // user acts on, and it was the only one with no scheduled IC/AUC verdict.
  await runPython('factor_edge.py',
    ['--table', 'unified_recommendations', '--date-col', 'computed_at',
     '--scores', 'unified_score,screener_stock_score,ml_score,confluence_score,technical_score,dl_score,cs_score,breakout_score,smart_money_score',
     '--horizons', '5,10,21', '--by-regime', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (unified engines)', e));
  // AF-20261026-46: the run above dates each ranking by computed_at -- the ENTRY session it is for
  // -- so its entry lands one session late (measurement.md), it uses close entry, and it never
  // grades 1 session, the horizon the pre-open/intraday surfaces act on. This run dates by
  // generated_at (factor_edge converts it to the IST evening it was produced), enters at the next
  // session's open, adds h=1, and persists under its own table_name
  // ('unified_recommendations__open_entry__generated_at') so the two conventions never share a
  // history. Both run side by side until ~10 sessions confirm the 5/10/21 readings agree within
  // noise; only then retire the computed_at run above.
  await runPython('factor_edge.py',
    ['--table', 'unified_recommendations', '--date-col', 'generated_at', '--entry', 'open',
     '--history-label', 'generated_at',
     '--scores', 'unified_score,ml_score,confluence_score,technical_score,breakout_score',
     '--horizons', '1,5,10,21', '--by-regime', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (unified engines, generated_at open entry)', e));

  // Equal-weight cross-sectional composite of the 6 raw engines -> engine_composite_scores.
  // Persisted so it ACCUMULATES and can be graded honestly; graded immediately below.
  // Measured 2026-08-21: 5d rank IC +0.083 over 46 dates -- the highest 5d IC on this platform
  // and ~7x unified_score's -- but hit_AUC 0.526/0.540 never clears 0.55, so the verdict is
  // "no edge", NOT usable, and it is deliberately not wired into unified_ranker.py. See
  // measurement.md (including the same-day correction retracting an earlier USABLE claim).
  await runPython('engine_composite.py', [], 10 * 60_000)
    .catch(e => T.fail('engine_composite', e));
  await runPython('factor_edge.py',
    ['--table', 'engine_composite_scores', '--date-col', 'date',
     '--scores', 'composite', '--horizons', '1,5,21', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (composite)', e));

  // The RAW engine outputs, upstream of unified_ranker.py's normalization/blend. Graded by hand
  // on 2026-08-20 and never scheduled, so those verdicts were already going stale -- the same
  // "a one-off measurement rots" problem the DVM/unified runs above exist to avoid.
  // movement_probability is deliberately EXCLUDED: its pre-2026-08-20 rows were produced by a
  // train/serve-skew bug (score() skipped the _lag_by_symbol() that load_training_data() applies,
  // so it "predicted" a same-day label from that day's own bar -- AUC 0.894, not real). Grading
  // the column now would just re-persist a tainted verdict, because factor_edge reads the whole
  // table. Re-add once ~20 dates of post-fix rows have accumulated. See measurement.md.
  await runPython('factor_edge.py',
    ['--table', 'technical_signals', '--date-col', 'date',
     '--scores', 'win_probability,cs_score,breakout_probability,signal_score',
     '--horizons', '1,5,21', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (technical_signals)', e));
  // The ensemble's promotion gate reads the OPEN-entry grade of win_probability
  // (ml_ensemble.LIVE_EDGE_TABLE). Nothing scheduled it, so the 2026-12-09 promotion was decided
  // on a 2026-09-27 reading (AF-20261210-12). Same budget as the close-entry run above (~28s on 2026-12-06).
  await runPython('factor_edge.py',
    ['--table', 'technical_signals', '--date-col', 'date', '--entry', 'open',
     '--scores', 'win_probability,cs_score,breakout_probability,signal_score',
     '--horizons', '1,5,21', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (technical_signals open entry)', e));
  // mc_stock_futures_oi_fetcher.py's own docstring/queues.ts comment says this table "must be
  // graded through factor_edge.py like everything else before anything consumes it" -- that
  // grading call never existed until now, so the table was accumulating rows with no scheduled
  // path to a verdict (same gap engine_composite_scores had before it got one). oi_buildup is
  // excluded: it's a vendor text label (Long Buildup/Short Covering/...), not a numeric score,
  // and this platform's one prior test of a vendor's own directional label (mojo_indigraph)
  // measured no edge -- turning it into a signed feature is a measurement decision, not a
  // parsing one, per the fetcher's own docstring. First run will read LOW-DATA (table is <1
  // week old); that's correct, not a bug -- it's what starts the accumulation.
  await runPython('factor_edge.py',
    ['--table', 'stock_futures_oi_history', '--date-col', 'date',
     '--scores', 'oi_change,oi_pct_change,oi_pcr,basis,rollover_pct',
     '--horizons', '1,5,21', '--persist'], 15 * 60_000)
    .catch(e => T.fail('factor_edge (stock_futures_oi)', e));
  // Same as ml-daily-ops above: report the tracker's real verdict rather than a blanket true.
  const verdict = T.finish();
  await alertFailedSteps('ml-weekly-retrain', verdict);
  return { success: verdict.ok, failedSteps: verdict.failedSteps };
}

// ─── Initialise queues & workers ─────────────────────────────────────────────


/**
 * One quant-eod-sync step, under its own execution budget.
 *
 * These steps are TypeScript, so unlike the Python steps (which execFile already bounds and
 * kills) nothing bounds them: a stalled socket or a DB lock wait parks the step forever and
 * wedges the concurrency-1 slot. A blown budget throws, which preserves this job's existing
 * abort-on-step-failure behaviour while naming the culprit instead of failing anonymously.
 *
 * Budgets are PROVISIONAL and deliberately loose. No per-step timings were ever recorded; the
 * only hard data is whole-job runs of 153/157/239 min plus etnow-screener-sync's measured ~11
 * min standalone. They are sized to catch a hang, not to police normal runtime. The duration
 * line logged below is the data needed to tighten them — revisit once a week of runs exists.
 */
async function quantStep<T>(label: string, budgetMin: number, fn: () => Promise<T>): Promise<T> {
  const t0 = Date.now();
  try {
    return await withJobTimeout(`quant-eod-sync:${label}`, budgetMin * 60_000, fn);
  } finally {
    console.log(`[QUANT EOD] ${label} took ${((Date.now() - t0) / 60_000).toFixed(1)}min`);
  }
}

/**
 * Await concurrent steps, then re-throw the first failure.
 *
 * allSettled rather than Promise.all on purpose: all() rejects on the first failure and leaves
 * the siblings running unawaited, which is how you orphan an in-flight sync — the exact class of
 * problem this job already has. Waiting for every step to settle before re-throwing preserves
 * the processor's pre-existing abort-on-step-failure behaviour with no orphans.
 */
async function quantPhase(steps: Promise<unknown>[]): Promise<void> {
  const results = await Promise.allSettled(steps);
  const failed = results.find(r => r.status === 'rejected');
  if (failed) throw (failed as PromiseRejectedResult).reason;
}

async function processQuantEodSync(job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  // 2026-08-06: skip entirely on a trading holiday, no morning replacement -- every phase here
  // (proprietary-score syncs, fundamentals resync, multi-factor scoring) re-derives from the
  // same closed-exchange session's unchanged data. Not wired into closed-day-early-batch's
  // dispatch, same reasoning as processStockScoring/processQuantScoring in screeners.jobs.ts.
  if (await shouldSkipOnTradingHoliday(job)) {
    console.log('[QUEUE] quant-eod-sync skipped — trading holiday, nothing new to sync');
    return { success: true, skipped: true };
  }
  console.log('[QUEUE] quant-eod-sync starting...');
  try {
    // Phase 1 — different vendors (NiftyTrader vs Trendlyne) plus delivery-map, which is a pure
    // in-memory cache warm off NSE's bhavcopy CSV (deliveryFetcher.ts's fetchDeliveryMap -- no DB
    // write at all, confirmed 2026-08-06), so it has zero row/table overlap with either score sync
    // and can run fully concurrently rather than after them. niftytrader-scores/trendlyne-scores
    // both write proprietary_scores_history but under a different `source`, so
    // ON CONFLICT(symbol,date,source,score_type) keeps the rows disjoint; concurrent upserts
    // can't collide.
    console.log('[QUANT EOD] 1. Syncing NiftyTrader & Trendlyne Scores + Delivery Data (concurrent)');
    const today = new Date().toISOString().split('T')[0];
    await quantPhase([
      // 30min budget was hit by the real scheduled run on 2026-08-07 (14% historical fail
      // rate, 8/56 runs). Bumped defensively at the time -- the comment used to say it "could
      // not independently re-time this one" because a standalone script doesn't pick up the
      // live auth token the same way.
      //
      // RE-MEASURED 2026-09-10, and the numbers were available all along: quantStep's own
      // `finally` already logs "[QUANT EOD] <label> took X.Xmin" -- to pm2 STDOUT
      // (logs/pm2-out.log), not the structured app log, which is why nobody found them.
      // Measured `niftytrader-scores`: 2026-09-08 23.8min, 2026-09-09 25.4min, against the
      // 2026-09-07 failure which ran to exactly 45.0min (i.e. it hit the cap, it did not
      // merely exceed a tight one). Typical is ~24-25min, so 45 is ~1.8x the norm and is
      // ADEQUATE -- deliberately NOT bumped again, since the evidence says the 09-07 run was
      // an outlier (vendor-side), not a systematically-too-small budget. Sibling for scale:
      // `trendlyne-technicals` (45min budget) measures 5.1-5.4min typical with observed
      // spikes to 18.1, 29.0 and 32.9min -- same vendor-variance shape, same verdict.
      //
      // If you are here because this failed again: read the durations out of pm2-out.log
      // FIRST (`grep "QUANT EOD.*took" logs/pm2-out.log`) and only raise the budget if the
      // successful runs have actually moved. Raising it on a single failure is how the
      // no-headroom class gets re-created.
      quantStep('niftytrader-scores', 45, () => syncNiftyTraderScores()),
      quantStep('trendlyne-scores', 30, () => syncTrendlyneScores()),
      quantStep('delivery-map', 10, () => fetchDeliveryMap(today)),
    ]);

    // Serial, and deliberately not folded into a phase with any other TRENDLYNE step: overlapping
    // two Trendlyne calls risks the vendor rate-limit this repo has been bitten by before.
    // (delivery-map above is NSE, not Trendlyne, so pairing it with the phase-1 Trendlyne call
    // doesn't reintroduce that risk -- only two Trendlyne calls running concurrently would.)
    console.log('[QUANT EOD] 1.5. Syncing Trendlyne Technical Snapshots');
    await quantStep('trendlyne-technicals', 45, () => syncTrendlyneTechnicals());

    // Trendlyne/MoneyControl/ETNow SCREENER MEMBERSHIP sync, full-universe fundamentals resync,
    // and the index-level PCR/GEX refresh were REMOVED from here 2026-08-04 (job-timing audit).
    // All three were pure duplication, not a safety net:
    //   - mc-screeners / etnow-screeners / trendlyne-screeners already run once, dependency-ordered,
    //     at 18:00/18:20/18:40 IST (et-marketstats-sync/mc-sync/etnow-sync in screeners.jobs.ts) --
    //     well before this job's 22:00 IST slot. Providers publish screener membership once/day
    //     post-close; re-fetching ~1,300-1,400 screeners again 2-4h later re-wrote identical rows.
    //     This is also what a 2026-08-04 failure ("trendlyne-screeners exceeded its 60min execution
    //     budget") was from -- that step no longer exists here; the one clean post-fix run measured
    //     (2026-08-05) took 25.6min total, down from 73-82min pre-fix.
    //   - fundamentals-sync (runFullFundamentalsSync(), a full-universe Yahoo Finance deep pull with
    //     NO staleness filter) has its own dedicated WEEKLY job (sync-fundamentals-weekly, Sunday
    //     08:30 IST). Calling it here too meant "weekly" fundamentals actually ran 6 nights/week --
    //     D/E, ROE, revenue growth etc. don't change day-to-day outside earnings season.
    //   - pcr_fetcher.py --gex (index PCR/GEX) already runs every 15 min during market hours
    //     (market-regime-refresh) and once more in ml-daily-ops (~19:30 IST) -- a 4th same-day call
    //     at 22:00 IST added nothing since index EOD PCR doesn't move after close.
    // See docs session notes 2026-08-04 for the full evidence trail (each call traced to its
    // function body, not just its job name).

    updateMonitorState('quant-eod-sync', 'success', undefined, job.processedOn ? Date.now() - job.processedOn : undefined);
    console.log('[QUEUE] quant-eod-sync completed successfully');
    return { success: true };
  } catch (err: any) {
    // Do NOT call updateMonitorState here — the throw below always propagates through
    // withJobTimeout's Promise.race to the worker's own 'failed' handler (line ~2983), which
    // logs this exact failure. Logging it here too double-wrote job_heartbeat/job_run_history
    // for every non-timeout failure (confirmed 2026-09-10: two identical rows 9ms apart for the
    // 2026-09-07 niftytrader-scores budget failure), inflating the 7-day fail-rate metric.
    console.error('[QUEUE] quant-eod-sync failed:', err.message);
    throw err;
  }
}


// Catch-up throttle. Every queue that missed a slot used to enqueue its make-up run with no
// delay, so a restart fired all of them at once — each queue has its own concurrency-1 worker,
// so N heavy jobs started simultaneously on one box. That burst is what preceded both wedges.
// Staggering start times spreads the herd; the counter is module-level so the stagger is global
// across every addJobWithCatchup call in a single initQueues() pass, not per-queue.
const CATCHUP_STAGGER_MS = 5 * 60_000;
let _catchupSlot = 0;

export async function initQueues(): Promise<boolean> {
  // Suppress BullMQ's per-queue/worker Redis version warnings (Redis 5 works fine here)
  const _origWarn = console.warn.bind(console);
  console.warn = (...args: any[]) => {
    if (typeof args[0] === 'string' && args[0].includes('minimum Redis version')) return;
    _origWarn(...args);
  };

  // 1. Fail-fast probe to see if Redis is even there
  const probeConnection = makeConnection(true);
  const probe = new Redis({ ...(probeConnection as any), lazyConnect: true });
  probe.on('error', () => {}); // silence ioredis default stderr output during probe

  try {
    await probe.connect();
    // Proactively fix the MISCONF RDB snapshot error to prevent BullMQ/Node from crashing
    try {
      await probe.config('SET', 'stop-writes-on-bgsave-error', 'no');
      console.log('[QUEUE] Disabled stop-writes-on-bgsave-error in Redis to prevent MISCONF crashes.');
    } catch (cfgErr: any) {
      console.warn('[QUEUE] Could not update Redis config:', cfgErr.message);
    }
    await probe.quit();
    console.log('[QUEUE] Redis connection probe successful');
  } catch (err: any) {
    try { probe.disconnect(true); } catch (err: unknown) { console.warn('[QUEUE] probe disconnect failed:', (err as Error).message); }
    console.warn = _origWarn;
    console.warn('[QUEUE] Redis unavailable, disabling BullMQ:', err.message);
    return false;
  }

  // 2. Initialise resilient queues & workers
  const connection = makeConnection(false);
  try {
    // ── Stock refresh queue (PHASE 1 FIX: Resume daily OHLCV sync) ────────
    stockRefreshQueue = new Queue(QUEUE_STOCK_REFRESH, { connection });

    // Remove any stale repeatable job
    const repeatables = await stockRefreshQueue.getJobSchedulers();
    for (const r of repeatables) {
      await stockRefreshQueue.removeJobScheduler(r.key);
    }
    
    // Daily sync after market close (4 PM IST = 10:30 AM UTC)
    // This ensures OHLCV data is persisted for backtesting
    await addJobWithCatchup(stockRefreshQueue, 
      'refresh-all-daily',
      {},
      {
        repeat: { pattern: '30 10 * * 1-5' },  // 10:30 AM UTC = 4:00 PM IST, weekdays only
        jobId: 'refresh-all-daily-repeatable',
        removeOnComplete: { age: 86400 },   // Keep completed jobs for 1 day
        removeOnFail: { age: 86400, count: 100 },  // Keep failed jobs for 1 day, max 100
        attempts: 3,
        backoff: { type: 'exponential', delay: 2000 },
      },
    );

    stockWorker = new Worker(
      QUEUE_STOCK_REFRESH,
      processStockRefresh,
      { 
        connection, 
        concurrency: 1,
        lockDuration: 600000, // 10 minutes
        lockRenewTime: 120000, // 2 minutes
      },
    );

    // The monitorAlreadyRecorded guard below: processStockRefresh's own StepTracker already wrote this
    // job's true verdict, and a blanket 'success' stamp here would overwrite it -- the same shape
    // registerJob.ts guards for. Kept OUTSIDE the handler body on purpose: holidayJobSkip.test.ts
    // asserts on a 500-char slice measured from the handler's opening line, so a comment inside it
    // pushes recordHeartbeat out of that window (recurring-bugs.md's marker-distance class).
    stockWorker.on('completed', (job, result) => {
      if (result.skipped) {
        console.log('[QUEUE] stock-refresh completed without new data');
        return;
      }
      console.log(`[QUEUE] stock-refresh completed: ${result.count} stocks`);
      if (result?.monitorAlreadyRecorded) return;
      recordHeartbeat('stock-refresh', 'success', undefined, bullJobDurationMs(job));
    });
    stockWorker.on('failed', (job, err) => {
      console.error(`[QUEUE] stock-refresh failed:`, err.message);
      recordHeartbeat('stock-refresh', 'failed', err?.message, bullJobDurationMs(job));
    });
    stockWorker.on('error', (err) => {
      if ((err as any).code === -2 || err.message?.includes('Missing lock')) return;
      console.error('[QUEUE] stock-refresh error:', err.message);
    });

    // Trigger an immediate first refresh (Paused)
    // await addJobWithCatchup(stockRefreshQueue, 'refresh-all', {}, { removeOnComplete: 1 });

    // ── AI signals queue ─────────────────────────────────────────────────────
    aiSignalsQueue = new Queue(QUEUE_AI_SIGNALS, { connection });

    signalWorker = new Worker(
      QUEUE_AI_SIGNALS,
      processAISignal,
      {
        connection,
        // AI provider is local LM Studio when configured (resolveAiProvider; one model serves requests
        // in turn, so more than 2 would only queue) and the quant/surveillance gates run before the
        // LLM call, so this stays conservative.
        concurrency: 2,
        lockDuration: 600000,    // 10 minutes
        lockRenewTime: 180000,   // 3 minutes renewal
        stalledInterval: 600000, // 10 minutes (Don't check for stalls too frequently)
        maxStalledCount: 2,      // Fewer stalls allowed to trigger fail-fast
        limiter: {
          max: 3,
          duration: 10_000,
        },
      },
    );

    signalWorker.on('completed', (job) => {
      console.log(`[QUEUE] ai-signals job ${job?.data?.symbol} completed successfully`);
      recordHeartbeat('ai-signals', 'success', undefined, bullJobDurationMs(job));
    });

    signalWorker.on('failed', (job, err) => {
      console.warn(`[QUEUE] ai-signals job ${job?.data?.symbol} failed:`, err.message);
      recordHeartbeat('ai-signals', 'failed', err.message, bullJobDurationMs(job));
    });

    signalWorker.on('stalled', (jobId) => {
      console.warn(`[QUEUE] ai-signals job ${jobId} stalled! This usually means the process crashed or the lock expired.`);
    });

    console.log('[QUEUE] BullMQ initialised (stock-refresh + ai-signals)');

    const screenerJobs = await registerScreenerJobs(connection);
    ({ queue: stockScoringQueue, worker: scoringWorker } = screenerJobs.stockScoring);
    ({ queue: mcScreenerSyncQueue, worker: mcScreenerSyncWorker } = screenerJobs.mcScreenerSync);
    ({ queue: etnowScreenerSyncQueue, worker: etnowScreenerSyncWorker } = screenerJobs.etnowScreenerSync);
    ({ queue: etMarketstatsSyncQueue, worker: etMarketstatsSyncWorker } = screenerJobs.etMarketstatsSync);
    ({ queue: trendlyneScreenerSyncQueue, worker: trendlyneScreenerSyncWorker } = screenerJobs.trendlyneScreenerSync);
    ({ queue: fundamentalsSyncQueue, worker: fundamentalsSyncWorker } = screenerJobs.fundamentalsSync);
    ({ queue: quantScoringQueue, worker: quantScoringWorker } = screenerJobs.quantScoring);

    // ── Walk-forward-optimize queue (on-demand, no repeatable schedule) ────────
    walkForwardOptimizeQueue = new Queue(QUEUE_WALK_FORWARD_OPTIMIZE, { connection });

    walkForwardOptimizeWorker = new Worker(
      QUEUE_WALK_FORWARD_OPTIMIZE,
      processWalkForwardOptimize,
      {
        connection,
        concurrency: 1,
        lockDuration: 30 * 60 * 1000, // 30 min — several DE searches back to back per fold
        lockRenewTime: 5 * 60 * 1000,
      },
    );

    walkForwardOptimizeWorker.on('completed', (job) => {
      console.log(`[QUEUE] walk-forward-optimize completed (job ${job.id})`);
    });
    walkForwardOptimizeWorker.on('failed', (job, err) => {
      console.error(`[QUEUE] walk-forward-optimize failed (job ${job?.id}):`, err.message);
    });

    // ── Factor backtest queue (on-demand; shared gate also serializes scheduled picks) ──
    factorBacktestQueue = new Queue<FactorBacktestParams, FactorBacktestRunResult>(
      QUEUE_FACTOR_BACKTEST,
      { connection },
    );
    factorBacktestWorker = new Worker<FactorBacktestParams, FactorBacktestRunResult>(
      QUEUE_FACTOR_BACKTEST,
      processFactorBacktest,
      {
        connection,
        concurrency: 1,
        lockDuration: 30 * 60 * 1000,
        lockRenewTime: 5 * 60 * 1000,
      },
    );
    factorBacktestWorker.on('completed', (job) => {
      console.log(`[QUEUE] factor-backtest completed (job ${job.id})`);
    });
    factorBacktestWorker.on('failed', (job, err) => {
      console.error(`[QUEUE] factor-backtest failed (job ${job?.id}):`, err.message);
    });

    // ── Technical signals queue (every 30 minutes) ──────────────────────────
    technicalSignalsQueue = new Queue(QUEUE_TECHNICAL_SIGNALS, { connection });

    const tsRepeatables = await technicalSignalsQueue.getJobSchedulers();
    for (const r of tsRepeatables) {
      await technicalSignalsQueue.removeJobScheduler(r.key);
    }
    await addJobWithCatchup(technicalSignalsQueue,
      'technical-signals-daily',
      {},
      {
        // Was '*/30 * * * *' (unrestricted, 24/7) -- the only intraday-cadence job in this file
        // without an hours/isMarketOpen guard, so it recomputed RSI/MACD/BB/divergence across
        // the full universe at 2 AM and on weekends/holidays against completely unchanged EOD
        // data. Narrowed to the same 8:30 AM-4:00 PM IST window as intraday-fetcher (one extra
        // post-close run), plus the same in-handler isMarketOpen() check for holiday-awareness.
        // 03:00-10:30 UTC = 08:30-16:00 IST, weekdays (every 30 min). Spans the full NSE session
        // (09:15-15:30 IST) plus a pre-open and post-close cycle either side.
        repeat: { pattern: '*/30 3-10 * * 1-5' },
        jobId: 'technical-signals-daily',
        removeOnComplete: 3,
        removeOnFail: 3,
      },
    );

    technicalSignalsWorker = new Worker(
      QUEUE_TECHNICAL_SIGNALS,
      async (_job: Job) => {
        if (!(await isMarketOpen())) {
          console.log('[QUEUE] technical-signals skipped — outside NSE market hours (weekend/holiday)');
          // Skipped is not a success. The 16:00/19:00 post-close runs used to fall through to the
          // 'completed' handler below and stamp 'success' over the day's real failures -- which is
          // exactly how 13 consecutive failed scans on 2026-08-10/11 left a green heartbeat.
          return { skipped: true };
        }
        const { runTechnicalSignalScan } = await import('./technicalSignalsService');
        await runTechnicalSignalScan();
        return { skipped: false };
      },
      {
        connection,
        concurrency: 1,
        lockDuration: 15 * 60 * 1000, // 15 min
        lockRenewTime: 3 * 60 * 1000,
      },
    );

    technicalSignalsWorker.on('completed', (_job, result?: { skipped?: boolean }) => {
      console.log('[QUEUE] technical-signals completed');
      if (result?.skipped) return;
      updateMonitorState('technical-scan', 'success', undefined, bullJobDurationMs(_job));
    });
    technicalSignalsWorker.on('failed', (_job, err) => {
      console.error('[QUEUE] technical-signals failed:', err.message);
      updateMonitorState('technical-scan', 'failed', err.message, bullJobDurationMs(_job));
    });
    technicalSignalsWorker.on('error', (err) => {
      if ((err as any).code === -2 || err.message?.includes('Missing lock')) return;
      console.error('[QUEUE] technical-signals error:', err.message);
    });

    // ── signal-outcomes: RETIRED 2026-09-30 (AF-20260930-31) ─────────────────
    // signalOutcomesService.computeSignalOutcomes graded the SAME signal_outcomes key as
    // outcome_resolver.py (technical, h5/h15) with a peak-excursion rule and no costs -- 55.5%
    // h5 win rate vs the resolver's 6.2% -- and whichever job reached a row first owned it.
    // Only the stale repeatable is cleared here, so Redis stops firing it.
    signalOutcomesQueue = new Queue(QUEUE_SIGNAL_OUTCOMES, { connection });
    for (const r of await signalOutcomesQueue.getJobSchedulers()) {
      await signalOutcomesQueue.removeJobScheduler(r.key);
    }

    // ── News sentiment queue (every 30 seconds) ──────────────────────────────
    newsSentimentQueue = new Queue(QUEUE_NEWS_SENTIMENT, { connection });

    const newsRepeatables = await newsSentimentQueue.getJobSchedulers();
    for (const r of newsRepeatables) {
      await newsSentimentQueue.removeJobScheduler(r.key);
    }
    await Promise.all([
      addJobWithCatchup(newsSentimentQueue,
        'news-sentiment-refresh',
        {},
        {
          // 15 min: RSS feeds lag ~15-30 min, so a tighter cadence just re-fetches
          // identical articles across 23 sources (wasted requests + block risk).
          repeat: { every: 15 * 60 * 1000 },
          jobId: 'news-sentiment-repeatable',
          removeOnComplete: 5,
          removeOnFail: 3,
        },
      ),
      // Per-company Google News (free, per-stock density) — slower cadence, polite to Google.
      addJobWithCatchup(newsSentimentQueue,
        'company-news-refresh',
        {},
        {
          repeat: { every: 6 * 60 * 60 * 1000 }, // every 6 hours
          jobId: 'company-news-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // MoneyControl per-stock news (genuinely live, no metered quota -- mcFetchJson's own
      // Semaphore throttles concurrency) — denser cadence than Google News above since there's
      // no external rate budget to conserve.
      addJobWithCatchup(newsSentimentQueue,
        'mc-stock-news-refresh',
        {},
        {
          repeat: { every: 2 * 60 * 60 * 1000 }, // every 2 hours
          jobId: 'mc-stock-news-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // BSE corporate announcements (per-stock, high-signal events) — hourly captures
      // intraday + after-close filings without hammering the endpoint.
      addJobWithCatchup(newsSentimentQueue,
        'bse-announcements-refresh',
        {},
        {
          repeat: { every: 60 * 60 * 1000 }, // every hour
          jobId: 'bse-announcements-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // Results-season 2nd pass: board-meeting/results announcements are the most
      // price-sensitive BSE filings and an hourly-only poll can sit on one for up to 59 min.
      // Offset 30 min from the hourly job above (effective ~30-min cadence together) but a
      // pure no-op outside results season (isResultsSeasonActive() gate in the worker below) --
      // so this changes nothing on a quiet week and only adds load during the ~6 weeks/quarter
      // that actually need it.
      addJobWithCatchup(newsSentimentQueue,
        'bse-announcements-refresh-hot',
        {},
        {
          repeat: { every: 60 * 60 * 1000, offset: 30 * 60 * 1000 },
          jobId: 'bse-announcements-hot-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // GNews (gnews.io) — 3 differentiated cadences, not one flat job: market/stock news is
      // what actually feeds trading decisions and goes stale fast, global business context
      // moves slower. Gated on GNEWS_API_KEY (a no-op cycle otherwise). Combined budget
      // 24+24+4=52 req/day against the 100/day free-tier cap — see newsSentimentService.ts's
      // GNews section header for the full per-cycle breakdown.
      addJobWithCatchup(newsSentimentQueue,
        'gnews-market-refresh',
        {},
        {
          repeat: { every: 2 * 60 * 60 * 1000 }, // 2h -> 24 req/day (2 calls/cycle)
          jobId: 'gnews-market-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      addJobWithCatchup(newsSentimentQueue,
        'gnews-stocks-refresh',
        {},
        {
          repeat: { every: 60 * 60 * 1000 }, // 1h -> 24 req/day (1 call/cycle, rotating batch)
          jobId: 'gnews-stocks-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      addJobWithCatchup(newsSentimentQueue,
        'gnews-global-refresh',
        {},
        {
          repeat: { every: 6 * 60 * 60 * 1000 }, // 6h -> 4 req/day (1 call/cycle)
          jobId: 'gnews-global-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // Investing.com India (free, no key) — separate cadence from the flat 15-min
      // NEWS_SOURCES cycle above; see newsSentimentService.ts's INVESTING_SOURCES comment
      // for why (both feeds refresh far slower than 15 min, would just re-fetch stale items).
      addJobWithCatchup(newsSentimentQueue,
        'investing-ideas-refresh',
        {},
        {
          repeat: { every: 3 * 60 * 60 * 1000 }, // every 3h
          jobId: 'investing-ideas-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // NSE official RSS (2026-08-13) -- see newsSentimentService.ts's NSE_RSS_FEEDS comment
      // for the header-gate finding. Online_announcements is a high-volume general firehose,
      // same cadence class as the flat NEWS_SOURCES cycle above.
      addJobWithCatchup(newsSentimentQueue,
        'nse-announcements-refresh',
        {},
        {
          repeat: { every: 15 * 60 * 1000 }, // 15 min
          jobId: 'nse-announcements-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // NSE Financial_Results.xml RSS retired 2026-10-15: ~2.5 KB near-empty file, 3 rows ever;
      // results arrive via /api/integrated-filing-results -> nse_results_filings instead.
      // MC per-stock earnings news, targeted at technical_signals.days_to_next_results (2026-08-13)
      // -- hourly matches BSE announcements' cadence for the same "results are price-sensitive"
      // reasoning; the days_to_next_results window itself (not this cadence) is what keeps the
      // request volume small, not a coarse top-N-by-market-cap cut.
      addJobWithCatchup(newsSentimentQueue,
        'mc-earnings-news-refresh',
        {},
        {
          repeat: { every: 60 * 60 * 1000 }, // hourly
          jobId: 'mc-earnings-news-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // Same results-season 2nd pass, same reasoning.
      addJobWithCatchup(newsSentimentQueue,
        'mc-earnings-news-refresh-hot',
        {},
        {
          repeat: { every: 60 * 60 * 1000, offset: 30 * 60 * 1000 },
          jobId: 'mc-earnings-news-hot-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
      // MC deals/get-stock-news (2026-08-13) -- one cheap call, no per-stock loop, so this can
      // run as densely as the flat 15-min NEWS_SOURCES cycle without a rate-budget concern.
      addJobWithCatchup(newsSentimentQueue,
        'mc-deals-news-refresh',
        {},
        {
          repeat: { every: 15 * 60 * 1000 }, // 15 min
          jobId: 'mc-deals-news-repeatable',
          removeOnComplete: 3,
          removeOnFail: 3,
        },
      ),
    ]);

    newsSentimentWorker = new Worker(
      QUEUE_NEWS_SENTIMENT,
      async (job: Job) => {
        const svc = await import('./newsSentimentService');
        if (job.name === 'company-news-refresh') {
          await svc.runCompanyNewsCycle();
        } else if (job.name === 'mc-stock-news-refresh') {
          await svc.runMcStockNewsCycle();
        } else if (job.name === 'bse-announcements-refresh') {
          await svc.runBseAnnouncementsCycle();
        } else if (job.name === 'bse-announcements-refresh-hot') {
          if (!(await svc.isResultsSeasonActive())) {
            console.log('[QUEUE] bse-announcements-refresh-hot skipped — not results season');
            return { skipped: true };
          }
          await svc.runBseAnnouncementsCycle();
        } else if (job.name === 'gnews-market-refresh') {
          await svc.runGNewsMarketCycle();
        } else if (job.name === 'gnews-stocks-refresh') {
          await svc.runGNewsStocksCycle();
        } else if (job.name === 'gnews-global-refresh') {
          await svc.runGNewsGlobalCycle();
        } else if (job.name === 'investing-ideas-refresh') {
          await svc.runInvestingIdeasCycle();
        } else if (job.name === 'nse-announcements-refresh') {
          await svc.runNseAnnouncementsCycle();
        } else if (job.name === 'mc-earnings-news-refresh') {
          await svc.runMcEarningsNewsCycle();
        } else if (job.name === 'mc-earnings-news-refresh-hot') {
          if (!(await svc.isResultsSeasonActive())) {
            console.log('[QUEUE] mc-earnings-news-refresh-hot skipped — not results season');
            return { skipped: true };
          }
          await svc.runMcEarningsNewsCycle();
        } else if (job.name === 'mc-deals-news-refresh') {
          await svc.runMcDealsNewsCycle();
        } else {
          await svc.runNewsSentimentCycle();
          return { mainCycle: true };
        }
      },
      // Network-bound (Google News/BSE fetches over ~150 companies, batched); no per-fetch
      // timeout visible in fetchSource, so a slow upstream response can push this past the
      // previous 5-min lockDuration -- matches the 2026-07-06 "job stalled" failures.
      {
        connection,
        concurrency: 1,
        lockDuration: 10 * 60 * 1000,
        lockRenewTime: 2 * 60 * 1000,
      },
    );

    newsSentimentWorker.on('completed', (job, result) => {
      // The "-hot" results-season variants return { skipped: true } outside results season; they
      // share this one heartbeat with ~15 other cycles, so a skip stamped here hid a real failure
      // of any of them (AF-20261002-04).
      if ((result as { skipped?: boolean } | undefined)?.skipped) return;
      console.log(`[QUEUE] news-sentiment completed (${job.name})`);
      // Only the main cycle can tell an outage from a quiet feed (AF-20261228-02).
      if (!(result as { mainCycle?: boolean } | undefined)?.mainCycle) return;
      recordHeartbeat('news-sentiment', 'success', undefined, bullJobDurationMs(job));
    });
    newsSentimentWorker.on('failed', (job, err) => {
      console.error('[QUEUE] news-sentiment failed:', err.message);
      recordHeartbeat('news-sentiment', 'failed', err?.message, bullJobDurationMs(job));
    });
    newsSentimentWorker.on('error', (err) => {
      if ((err as any).code === -2 || err.message?.includes('Missing lock')) return;
      console.error('[QUEUE] news-sentiment error:', err.message);
    });

    // ── Trendlyne intraday queue (every 5 min) ───────────────────────────────
    trendlyneIntradayQueue = new Queue(QUEUE_TRENDLYNE_INTRADAY, { connection });

    const tlRepeatables = await trendlyneIntradayQueue.getJobSchedulers();
    for (const r of tlRepeatables) {
      await trendlyneIntradayQueue.removeJobScheduler(r.key);
    }
    await addJobWithCatchup(trendlyneIntradayQueue, 
      'trendlyne-intraday-scan',
      {},
      {
        repeat: { every: 15 * 60 * 1000 }, // 15 minutes
        jobId: 'trendlyne-intraday-repeatable',
        removeOnComplete: 5,
        removeOnFail: 3,
      },
    );

    trendlyneIntradayWorker = new Worker(
      QUEUE_TRENDLYNE_INTRADAY,
      async (_job: Job) => {
        if (!(await isMarketOpen())) {
          console.log('[QUEUE] intraday-scan skipped — outside NSE market hours');
          // Skipped is not a success -- same bug class fixed for technical-signals,
          // intraday-fetcher and live-screener-collect (2026-08-12): the completed
          // handler below used to stamp 'success' over this queue's real last outcome.
          return { skipped: true };
        }
        console.log('[QUEUE] Starting scheduled 15-min intraday screener scan...');
        const { runIntradayScreenerScan } = await import('./trendlyneScreener');
        await runIntradayScreenerScan();
        return { skipped: false };
      },
      {
        connection,
        concurrency: 1,
        lockDuration: 8 * 60 * 1000,
      },
    );

    trendlyneIntradayWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      console.log('[QUEUE] trendlyne-intraday completed');
      if (result?.skipped) return;
      recordHeartbeat('trendlyne-intraday', 'success', undefined, bullJobDurationMs(job));
    });
    trendlyneIntradayWorker.on('failed', (job, err) => {
      console.error('[QUEUE] trendlyne-intraday failed:', err.message);
      recordHeartbeat('trendlyne-intraday', 'failed', err.message, bullJobDurationMs(job));
    });
    trendlyneIntradayWorker.on('error', (err) => {
      if ((err as any).code === -2 || err.message?.includes('Missing lock')) return;
      console.error('[QUEUE] trendlyne-intraday error:', err.message);
    });

    const operationsJobs = await registerOperationsJobs(connection);
    ({ queue: outcomeResolverQueue, worker: outcomeResolverWorker } = operationsJobs.outcomeResolver);
    ({ queue: researchPremarketQueue, worker: researchPremarketWorker } = operationsJobs.researchPremarket);
    ({ queue: researchPostcloseQueue, worker: researchPostcloseWorker } = operationsJobs.researchPostclose);

    // ── ML daily ops queue (5:00 PM IST = 11:30 UTC, weekdays) ─────────────
    mlDailyOpsQueue = new Queue(QUEUE_ML_DAILY_OPS, { connection });

    const mlRepeatables = await mlDailyOpsQueue.getJobSchedulers();
    for (const r of mlRepeatables) {
      await mlDailyOpsQueue.removeJobScheduler(r.key);
    }
    // Schedule: 6:50 PM IST (13:20 UTC), Mon-Fri. Moved 40 min earlier 2026-08-13 — the NSE
    // bhavcopy and MTO files land ~18:00 IST, so 19:30 left most of the post-close window
    // unused while the chain ran to 22:36 and the evening tail to 23:35, i.e. 5 minutes PAST
    // the 23:30 target with no margin for a slow night (this job has failed 38 of 80 runs).
    //
    // NOT earlier than 13:20: etnow-screener-sync fires at 13:10 UTC and this chain's
    // screener_features_fetcher.py reads what it writes. An 18:30 start was tried and
    // correctly rejected by jobPipelineOrdering.test.ts ("expected 790 to be less than 780")
    // — that ordering contract is the binding constraint here, not the bhavcopy.
    //
    // Keep this comment OUTSIDE the options object: jobRegistryCronMirror.test.ts locates the
    // real pattern by character distance from the nearest 'ml-daily-ops' marker, so a long
    // comment wedged between the two makes a DIFFERENT queue's cron the closer match.
    await addJobWithCatchup(mlDailyOpsQueue,
      'ml-daily-ops',
      {},
      {
        repeat: { pattern: '20 13 * * 1-5' },
        jobId: 'ml-daily-ops',
        removeOnComplete: 3,
        removeOnFail: 3,
      },
    );

    mlDailyOpsWorker = new Worker(
      QUEUE_ML_DAILY_OPS,
      // 3.9h budget vs the 4h lock and the 270 min graceMinutes. Wall time was 174 min on 11-11,
      // then 213 min on 11-12 (first run with the final-bar scan, ~19 min, plus ~20 min of drift
      // across the chain): the old 3.5h guard failed the job at 210 min and the chain finished
      // 3 min later (also on 11-06). A guard fired on a healthy run is a false failure, and its
      // heartbeat released the 22:30 ranker's gate early. AF-20261112-10.
      (job) => withJobTimeout('ml-daily-ops', 3.9 * 60 * 60 * 1000, () => processMlDailyOps(job)),
      {
        connection,
        concurrency: 1,
        // Job runs 120+ scripts sequentially (~2-3h total). Lock must cover the full
        // run or BullMQ marks it stalled and requeues it, creating a loop that blocks
        // the next day's scheduled run. Scripts use ON CONFLICT so restart is safe.
        lockDuration: 4 * 60 * 60 * 1000,  // 4h — covers the full daily ops run
        lockRenewTime: 30 * 60 * 1000,
        stalledInterval: 15 * 60 * 1000,
        maxStalledCount: 3,
      },
    );

    mlDailyOpsWorker.on('completed', (_job) => {
      // Per-step + overall monitor states are written by StepTracker.finish() inside the
      // processor (reflecting real outcomes), so this handler no longer blanket-marks success.
      console.log('[QUEUE] ml-daily-ops completed');
    });
    mlDailyOpsWorker.on('failed', (job, err) => {
      // Processor threw before finish() ran (steps are best-effort, so this is a harness/uncaught
      // error, not a step failure) — mark the job failed so it isn't seen as healthy.
      console.error('[QUEUE] ml-daily-ops failed:', err.message);
      recordHeartbeat('ml-daily-ops', 'failed', err?.message, bullJobDurationMs(job));
    });

    // -- Nightly extras: queued by ml-daily-ops when it ends, so no schedule and no catch-up here.
    // The reclaim is what addJobWithCatchup does for scheduled queues: without it a restart mid-run
    // leaves the dead job active for the whole lock and blocks the next night.
    mlNightlyExtrasQueue = new Queue(QUEUE_ML_NIGHTLY_EXTRAS, { connection });
    await reclaimStaleActiveJobs(mlNightlyExtrasQueue);
    mlNightlyExtrasWorker = new Worker(
      QUEUE_ML_NIGHTLY_EXTRAS,
      // About 60 min at the median, 2.6 h if every step repeats its worst time on one night.
      () => withJobTimeout('ml-nightly-extras', 3 * 60 * 60 * 1000, () => processMlNightlyExtras()),
      { connection, concurrency: 1, lockDuration: 3.25 * 60 * 60 * 1000, lockRenewTime: 30 * 60 * 1000, maxStalledCount: 3 },
    );
    mlNightlyExtrasWorker.on('completed', () => console.log('[QUEUE] ml-nightly-extras completed'));
    mlNightlyExtrasWorker.on('failed', (job, err) => {
      console.error('[QUEUE] ml-nightly-extras failed:', err.message);
      recordHeartbeat('ml-nightly-extras', 'failed', err?.message, bullJobDurationMs(job));
    });

    // -- ML weekly DATA prep: fetch + labelling, FRIDAY 23:30 IST (18:00 UTC) --
    // Deliberately a WEEKDAY slot, and deliberately not adjacent to the Saturday training
    // window (AF-20260912-13). 18:00 UTC clears ml-daily-ops' worst case: that job is
    // '20 13 * * 1-5' with a 3.9h withJobTimeout, so it cannot run past 17:14 UTC.
    // Everything this job fetches is quarterly/monthly disclosure data or a symbol master;
    // none of it can change between Friday night and Saturday morning, which is precisely
    // why it no longer belongs in the Saturday chain.
    mlWeeklyDataQueue = new Queue(QUEUE_ML_WEEKLY_DATA, { connection });
    await addJobWithCatchup(mlWeeklyDataQueue, 'ml-weekly-data', {}, {
      repeat: { pattern: '0 18 * * 5' },
      jobId: 'ml-weekly-data',
      removeOnComplete: 2, removeOnFail: 3,
    });
    mlWeeklyDataWorker = new Worker(QUEUE_ML_WEEKLY_DATA, processMlWeeklyData, {
      connection,
      concurrency: 1,
      // Matches the fetch budgets this job inherited (~513 min of runPython ceilings) with
      // headroom, and mirrors ml-weekly-retrain's renew/stall settings.
      lockDuration: 10 * 60 * 60 * 1000,
      lockRenewTime: 30 * 60 * 1000,
      stalledInterval: 15 * 60 * 1000,
      maxStalledCount: 3,
    });
    mlWeeklyDataWorker.on('completed', () => {
      // Per-step + overall monitor states are written by StepTracker.finish() in the processor.
      console.log('[QUEUE] ml-weekly-data done');
    });
    mlWeeklyDataWorker.on('failed', (_, err) => {
      console.error('[QUEUE] ml-weekly-data failed:', err.message);
      updateMonitorState('ml-weekly-data', 'failed', err?.message);
    });
    // -- ML weekly retrain + optimize (Sunday 10:30 IST = 05:00 UTC, see the repeat pattern below) --
    mlWeeklyRetrainQueue = new Queue(QUEUE_ML_WEEKLY_RETRAIN, { connection });
    // addJobWithCatchup does its own remove-then-add internally (and needs the pre-removal
    // repeatable's `next` to detect a slot missed by a restart) — removing it here first would
    // erase that signal before the helper ever sees it.
    await addJobWithCatchup(mlWeeklyRetrainQueue, 'ml-weekly-retrain', {}, {
      repeat: { pattern: '0 5 * * 0' }, // Sunday 10:30 IST: Saturday belongs to the ~18h full DL retrain
      jobId: 'ml-weekly-retrain',
      removeOnComplete: 2, removeOnFail: 3,
    });
    mlWeeklyRetrainWorker = new Worker(QUEUE_ML_WEEKLY_RETRAIN, processMlWeeklyRetrain, {
      connection,
      concurrency: 1,
      lockDuration: 6 * 60 * 60 * 1000,
      lockRenewTime: 30 * 60 * 1000,
      stalledInterval: 15 * 60 * 1000,
      maxStalledCount: 3,
    });
    mlWeeklyRetrainWorker.on('completed', () => {
      // Per-step + overall monitor states are written by StepTracker.finish() in the processor.
      console.log('[QUEUE] ml-weekly-retrain done');
    });
    mlWeeklyRetrainWorker.on('failed', (_, err) => {
      // Processor threw before finish() ran — mark the job failed so it isn't seen as healthy.
      console.error('[QUEUE] ml-weekly-retrain failed:', err.message);
      updateMonitorState('ml-weekly-retrain', 'failed', err?.message);
    });

    // ── Intraday fetcher (every 15 min, 8:30 AM - 4:00 PM IST = 3:00-10:30 UTC, weekdays)
    // Was */30: TechCharts bars are resolution=15 (a new bar only forms every 15 min), so a
    // 30-min cadence needlessly doubled worst-case CMP staleness for no reason -- 15 min
    // matches the source data's own granularity, ~4min runtime leaves ample headroom.
    intradayFetcherQueue = new Queue(QUEUE_INTRADAY_FETCHER, { connection });
    // addJobWithCatchup, not a raw add (2026-09-08): the raw remove-all-then-add shape is how
    // this queue lost its next-run delayed job across the 2026-09-07 restarts — BullMQ only
    // creates the NEXT delayed occurrence when a worker processes the current one, so any boot
    // that tears the registration down without a worker ever processing leaves the queue dead
    // forever (observed live: repeat config present, delayed=0, no captures for 2 trading
    // days). addJobWithCatchup removes only STALE repeatables (next < now), reclaims orphaned
    // actives, and queues a catch-up when the schedule was missed — self-healing by design.
    await addJobWithCatchup(intradayFetcherQueue, 'intraday-fetcher', {}, {
      repeat: { pattern: '*/15 3-10 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'intraday-fetcher',
      removeOnComplete: 5,
      removeOnFail: 3,
    });
    intradayFetcherWorker = new Worker(
      QUEUE_INTRADAY_FETCHER,
      processIntradayFetcher,
      { connection, concurrency: 1, lockDuration: 10 * 60 * 1000, lockRenewTime: 2 * 60 * 1000 },
    );
    intradayFetcherWorker.on('completed', (job, result?: { skipped?: boolean; monitorAlreadyRecorded?: boolean }) => {
      console.log('[QUEUE] intraday-fetcher completed');
      if (result?.skipped) return;
      // processIntradayFetcher's StepTracker already wrote the verdict -- don't clobber it.
      if (result?.monitorAlreadyRecorded) return;
      recordHeartbeat('intraday-fetcher', 'success', undefined, bullJobDurationMs(job));
    });
    intradayFetcherWorker.on('failed', (job, err) => {
      console.error('[QUEUE] intraday-fetcher failed:', err.message);
      recordHeartbeat('intraday-fetcher', 'failed', err?.message, bullJobDurationMs(job));
    });

    // ── Mover screener capture (4:50 PM IST weekdays, after close + after OHLCV lands): persists Top
    // Gainers/Losers (1d+1w), MarketsMojo movers, NiftyTrader gaps, MC price-shockers
    // plus computed gap/open=high/open=low/volume-shocker/breakout classes for today
    // into mover_snapshots. Ground truth for reverse_engineering_study.py; lists scroll
    // away within a day, so the capture is the only durable record.
    moverQueue = new Queue(QUEUE_MOVER_CAPTURE, { connection });
    // addJobWithCatchup, not a raw add — same 2026-09-08 dead-repeatable failure as
    // intraday-fetcher (see the comment there for the mechanism).
    await addJobWithCatchup(moverQueue, 'mover-capture-daily', {}, {
      // 16:50 IST (was 16:05 IST): the capture labels everything resolve_trade_date() returns —
      // MAX(date) from stock_ohlcv — and at 16:05 the day's bars had not landed yet
      // (stock-refresh 16:00 IST, ohlcv gap-fill 16:20 IST), so the whole post-close capture
      // (live EOD screens + calc_* classes) was labeled with YESTERDAY's session and today's
      // calc classes were silently dropped (df filtered to a date that did not exist yet).
      // Found live 2026-09-09: trade_date 09-07 rows captured on 09-08 16:05, zero 09-08 rows.
      // 16:50 IST lands after both writers with margin; jobRegistryCronMirror does not track
      // this queue (not in JOB_REGISTRY — only its parent ml-daily-ops is).
      repeat: { pattern: '20 11 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'mover-capture-daily',
      removeOnComplete: 3,
      removeOnFail: 3,
    });
    moverWorker = new Worker(
      QUEUE_MOVER_CAPTURE,
      processMoverCapture,
      { connection, concurrency: 1, lockDuration: 10 * 60 * 1000, lockRenewTime: 2 * 60 * 1000 },
    );
    moverWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      console.log('[QUEUE] mover-screener-capture completed');
      if (result?.skipped) return;
      recordHeartbeat('mover-screener-capture', 'success', undefined, bullJobDurationMs(job));
    });
    moverWorker.on('failed', (job, err) => {
      console.error('[QUEUE] mover-screener-capture failed:', err.message);
      recordHeartbeat('mover-screener-capture', 'failed', err?.message, bullJobDurationMs(job));
    });

    // ── Mover INTRADAY slot capture (hourly 10:00-14:00 IST weekdays + holiday guard):
    // one NT live cross-section POST -> ntlive_<HHMM>_market + local screens per slot.
    // Slots are cohorts the study scores against same-day EOD outcomes ("what did the
    // 11:30 gain5 cohort look like by close?"). Hourly, not */15 -- each slot is a full
    // universe snapshot (~2.3k rows) and the study needs distinct times, not noise.
    moverIntradayQueue = new Queue(QUEUE_MOVER_INTRADAY, { connection });
    // addJobWithCatchup, not a raw add — same 2026-09-08 dead-repeatable failure as
    // intraday-fetcher (see the comment there for the mechanism).
    await addJobWithCatchup(moverIntradayQueue, 'mover-intraday-slot', {}, {
      repeat: { pattern: '0 4-8 * * 1-5', tz: 'Etc/UTC' },   // 09:30/10:30/11:30/12:30/13:30 IST
      jobId: 'mover-intraday-slot',
      removeOnComplete: 3,
      removeOnFail: 3,
    });
    moverIntradayWorker = new Worker(
      QUEUE_MOVER_INTRADAY,
      async () => {
        if (await shouldSkipOnTradingHoliday({ name: 'mover-intraday-slot' })) {
          return { skipped: true };
        }
        await runPython('mover_screener_fetcher.py', ['--intraday'], 240_000);
        return { skipped: false };
      },
      { connection, concurrency: 1, lockDuration: 6 * 60 * 1000, lockRenewTime: 2 * 60 * 1000 },
    );
    moverIntradayWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      console.log('[QUEUE] mover-intraday-capture completed');
      if (result?.skipped) return;   // skip must not stamp over a real failure's heartbeat
      recordHeartbeat('mover-intraday-capture', 'success', undefined, bullJobDurationMs(job));
    });
    moverIntradayWorker.on('failed', (job, err) => {
      console.error('[QUEUE] mover-intraday-capture failed:', err.message);
      recordHeartbeat('mover-intraday-capture', 'failed', err?.message, bullJobDurationMs(job));
    });

    // ── Mover STUDY (weekly, Sunday 14:00 IST = 08:30 UTC): rebuilds computed classes
    // over 250 sessions then runs reverse_engineering_study.py (rank-IC, cohort lift,
    // engine hit-rate -- now including the ntlive_<HHMM>_* slot cohorts vs EOD outcomes).
    // addJobWithCatchup: if the box is down Sunday, the study still runs once on
    // next startup instead of silently skipping a week.
    //
    // Back on Sunday since 2026-11-06: Saturday now belongs to the ~18h full DL retrain, and
    // reverse_engineering_study.py peaks at 3.8GB on top of its 9.4GB. 14:00 IST sits after
    // ml-weekly-retrain (Sunday 10:30, ~2h), so the Sunday lane stays serial.
    const QUEUE_MOVER_STUDY = 'mover-reverse-engineering-study';
    const moverStudyQueue = new Queue(QUEUE_MOVER_STUDY, { connection });
    await addJobWithCatchup(moverStudyQueue, 'mover-study-weekly', {}, {
      repeat: { pattern: '30 8 * * 0', tz: 'Etc/UTC' },   // Sunday 14:00 IST, market closed
      jobId: 'mover-study-weekly',
      removeOnComplete: 2,
      removeOnFail: 3,
    });
    const moverStudyWorker = new Worker(
      QUEUE_MOVER_STUDY,
      async () => {
        // Backfill first so calc_* classes cover everything the study window reads;
        // the study itself is read-only except its own results table.
        await runPython('mover_screener_fetcher.py', ['--backfill-days', '250'], 1_800_000);
        // The 250-session study reached the old 30-minute wall exactly on 2026-10-10 after
        // the event universe grew to 116k rows. Prior successful runs were already close to
        // that ceiling. Give the measured CPU-bound analysis 45 minutes; the combined 30m
        // backfill + 45m study still fits the worker's 75-minute renewable lock.
        await runPython('reverse_engineering_study.py', ['--days', '250'], 2_700_000);
        return { skipped: false };
      },
      { connection, concurrency: 1, lockDuration: 75 * 60 * 1000, lockRenewTime: 5 * 60 * 1000 },
    );
    moverStudyWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      console.log('[QUEUE] mover-study-weekly completed');
      if (result?.skipped) return;
      recordHeartbeat('mover-study-weekly', 'success', undefined, bullJobDurationMs(job));
    });
    moverStudyWorker.on('failed', (job, err) => {
      console.error('[QUEUE] mover-study-weekly failed:', err.message);
      recordHeartbeat('mover-study-weekly', 'failed', err?.message, bullJobDurationMs(job));
    });

    // ── GDELT sentiment — RETIRED 2026-09-11 (user decision: "if GDELT is not bringing add-on,
    // replace it with other news URLs"). api.gdeltproject.org throttles this host's IP (HTTP 429
    // "one every 5 seconds" on 2 of 3 requests spaced 8s apart), so the ~42-minute daily run
    // wrote tone for only 2-14 of 150 companies while reporting success; and over the last 10
    // trading dates it filled 0 technical_signals rows -- ml_ensemble reads it only as a
    // COALESCE fallback for a NULL news_sentiment_score, and every symbol it covered already had
    // one from the 21-source news pipeline (9,833 articles in 7 days). The schedule is removed
    // from Redis on boot so the old repeatable cannot fire into a queue with no worker.
    // gdeltService.ts + scripts/gdelt_backfill.ts remain for manual runs from another IP.
    gdeltSentimentQueue = new Queue(QUEUE_GDELT_SENTIMENT, { connection });
    for (const r of await gdeltSentimentQueue.getJobSchedulers()) {
      await gdeltSentimentQueue.removeJobScheduler(r.key);
    }

    // ── Live Screener paced collector (every 15 min, '*/15 3-10 * * 1-5' = 03:00-10:45 UTC =
    //    08:30-16:15 IST weekdays). NOTE the stated window is the CRON window, not the market
    //    window: NSE trades 09:15-15:30 IST, so ~3 cycles either side sit outside the session and
    //    are no-ops via the processor's own holiday/market guard (it returns { skipped: true }).
    //    Comment corrected 2026-08-30 -- it previously claimed '9:00-15:30 IST', which no cron
    //    field in this repeat has ever produced.
    liveScreenerCollectQueue = new Queue(QUEUE_LIVE_SCREENER_COLLECT, { connection });
    // addJobWithCatchup, not a raw add — same 2026-09-08 dead-repeatable failure as
    // intraday-fetcher (see the comment there for the mechanism); this queue was one of
    // the two the DQ freshness checks caught live (2 trading days of zero captures).
    await addJobWithCatchup(liveScreenerCollectQueue, 'live-screener-collect', {}, {
      repeat: { pattern: '*/15 3-10 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'live-screener-collect-repeatable',
      removeOnComplete: 5,
      removeOnFail: 3,
    });
    liveScreenerCollectWorker = new Worker(
      QUEUE_LIVE_SCREENER_COLLECT,
      processLiveScreenerCollect,
      { connection, concurrency: 1, lockDuration: 8 * 60 * 1000 }
    );
    liveScreenerCollectWorker.on('completed', (job, result?: { skipped?: boolean; monitorAlreadyRecorded?: boolean }) => {
      console.log('[QUEUE] live-screener-collect completed');
      if (result?.skipped) return;
      // processLiveScreenerCollect's StepTracker already wrote the verdict -- don't clobber it.
      if (result?.monitorAlreadyRecorded) return;
      recordHeartbeat('live-screener-collect', 'success', undefined, bullJobDurationMs(job));
    });
    liveScreenerCollectWorker.on('failed', (job, err) => {
      console.error('[QUEUE] live-screener-collect failed:', err.message);
      recordHeartbeat('live-screener-collect', 'failed', err.message, bullJobDurationMs(job));
    });


    const dlJobs = await registerDlJobs(connection);
    ({ queue: dlMacroFetchQueue, worker: dlMacroFetchWorker } = dlJobs.macroFetch);
    ({ queue: dlFeatureRefreshQueue, worker: dlFeatureRefreshWorker } = dlJobs.featureRefresh);
    ({ queue: dlRegimeUpdateQueue, worker: dlRegimeUpdateWorker } = dlJobs.regimeUpdate);

    // ── Pre-open snapshot (3:40 AM UTC = 9:10 AM IST, weekdays) ──────────────────────────
    // GIFT Nifty level + Asia sentiment + global risk score captured before Indian market opens.
    const QUEUE_PREOPEN = 'preopen-snapshot';
    const preopenQueue = new Queue(QUEUE_PREOPEN, { connection });
    // addJobWithCatchup, not a raw add — same 2026-09-08 dead-repeatable failure as
    // intraday-fetcher (see the comment there for the mechanism). A restart catch-up of this
    // job mid-session is safe: the processor's own 3-minute timeouts exist precisely because
    // NSE preopen endpoints misbehave outside 9:00-9:15 IST (T.runQuiet swallows the failure),
    // and the isCatchup guard means at most ONE catch-up ever queues regardless of restarts.
    await addJobWithCatchup(preopenQueue, 'preopen-daily', {}, {
      // tz is mandatory here: with no tz, BullMQ/cron-parser falls back to the Node process's
      // local timezone, which on this deployment is Asia/Kolkata -- so '40 3' was firing at
      // 3:40 AM IST (hours before NSE's 9:00-9:15 IST preopen session even opens) instead of
      // the intended 3:40 AM UTC = 9:10 AM IST. Confirmed live via Redis (`bull:preopen-snapshot:
      // repeat:*`): the stored repeat definition had no `tz` key and its computed next-fire
      // epoch was 22:10 UTC (= 03:40 IST), while every sibling cron job in this file resolves
      // to `tz: 'Etc/UTC'` either explicitly or via addJobWithCatchup()'s auto-injection --
      // this was the one holdout still using a raw, pre-registerJob.ts-extraction Queue.add().
      repeat: { pattern: '40 3 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'preopen-daily',
      removeOnComplete: 3, removeOnFail: 3,
    });
    new Worker(QUEUE_PREOPEN,
      async () => {
        // 3 min: NSE preopen endpoints respond slowly (or hang) when hit outside the
        // 9:00-9:15 IST window -- e.g. a restart catch-up job -- and 60s killed those runs.
        // Both steps report through one tracker named for this job's registered monitor id.
        // early_hours_predictor was a bare .catch(console.warn), so early_hours_predictions
        // could stop being written while 'preopen-snapshot' still read green off the fetcher
        // alone; T.finish() now writes that id from BOTH steps' outcomes.
        const T = new StepTracker('preopen-snapshot');
        await T.runQuiet('preopen_fetcher', () => runPython('preopen_fetcher.py', [], 3 * 60_000));

        console.log('[QUEUE] Running early_hours_predictor...');
        await T.runQuiet('early_hours_predictor', () => runPython('early_hours_predictor.py', [], 60_000));
        T.finish();
      },
      // No lockDuration previously -- fell back to BullMQ's 30s default while this worker
      // awaits up to 2 sequential 60s runPython calls (120s worst case), causing repeated
      // "job stalled more than allowable limit" failures.
      { connection, concurrency: 1, lockDuration: 3 * 60_000 });
    console.log('[QUEUE] Pre-open snapshot scheduled at 9:10 AM IST (weekdays)');

    // ── Pre-open intraday ranking (02:20 UTC = 07:50 IST, weekdays) ─────────────────────────────
    // The 15-min intraday chain below only runs inside 09:15-15:30 IST, so before this job existed
    // there was NO intraday ranking before the open and the 08:55 brief could only carry the prior
    // session's expired rows. This runs the same regime -> ranker chain once pre-open so the brief
    // has today's calls. preopen-snapshot stays at 09:10 IST: NSE's per-stock pre-open IEP only
    // exists 09:00-09:08, so it cannot move earlier, and the ranker does not consume it.
    // Inputs available pre-open: macro/VIX/PCR, prior-session screeners and breakout_probability,
    // daily-close CMP/ATR. The same-day components (15m reversal, live screeners) have no data yet
    // and the ranker's renormalisation over present components handles that.
    const QUEUE_INTRADAY_PREOPEN = 'intraday-preopen';
    const intradayPreopenQueue = new Queue(QUEUE_INTRADAY_PREOPEN, { connection });
    await addJobWithCatchup(intradayPreopenQueue, 'intraday-preopen-daily', {}, {
      repeat: { pattern: '20 2 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'intraday-preopen-daily',
      removeOnComplete: 3, removeOnFail: 3,
    });
    const intradayPreopenWorker = new Worker(QUEUE_INTRADAY_PREOPEN,
      async (job) => {
        if (await shouldSkipOnTradingHoliday(job)) return { skipped: true };
        // A restart catch-up after the open would stamp a pre-open ranking over live cycles'
        // numbers; the 15-min chain owns the session from 09:15 IST.
        const ist = new Date(Date.now() + 5.5 * 3600_000);
        if (ist.getUTCHours() * 60 + ist.getUTCMinutes() >= 9 * 60 + 15) return { skipped: true };
        const T = new StepTracker('intraday-preopen');
        await T.runQuiet('market_regime_fetcher', () => runPython('market_regime_fetcher.py', [], 60_000));
        await T.runQuiet('pcr_fetcher_preopen', () => runPython('pcr_fetcher.py', ['--gex'], 90_000));
        await T.runQuiet('intraday_regime', () => runPython('intraday_regime.py', [], 60_000));
        await T.runQuiet('intraday_ranker_preopen', () => runPython('intraday_ranker.py', [], 5 * 60_000));
        // NSE usually publishes the day's bhavcopy near 23:55 IST, after ml-daily-ops has fetched, so the closed-at-high
        // eligible list built there is most nights for an open already past (AF-20261217-12). Rebuild it before the open.
        await T.runQuiet('nse_bhavcopy_preopen', () => runPython('nse_bhavcopy_fetcher.py', [], 5 * 60_000));
        await T.runQuiet('intraday_day_check_preopen', () => runPython('intraday_day_check.py', [], 20 * 60_000));
        await T.runQuiet('closed_at_high_preopen', () => runPython('closed_at_high_shadow.py', ['--persist'], 5 * 60_000));
        const verdict = T.finish();
        return { skipped: false, success: verdict.ok, failedSteps: verdict.failedSteps, monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
      },
      { connection, concurrency: 1, lockDuration: 10 * 60_000 });
    intradayPreopenWorker.on('failed', (job, err) => {
      recordHeartbeat('intraday-preopen', 'failed', err?.message, bullJobDurationMs(job));
    });
    console.log('[QUEUE] Pre-open intraday ranking scheduled at 7:50 AM IST (weekdays)');

    // ── NSE bulk/block deal archive (14:40 UTC = 20:10 IST, weekdays; 14:30 collides with trendlyne-weekly on Tuesdays) ──────────────────────
    // AF-20261008-38. archives.nseindia.com's bulk.csv/block.csv hold ONLY the latest trading
    // day (09-Oct was published 19:07 IST) and are overwritten the next evening, so a missed day
    // is lost for good. Not folded into ml-daily-ops (18:50 IST): that fires before NSE publishes.
    // addJobWithCatchup's boot catch-up re-runs a missed slot; the file stays readable until the
    // next evening, so a morning restart still recovers it. A holiday run re-reads the last
    // trading day and upserts no-ops. The fetcher exits 2 on block/404/HTML, which rejects
    // runPython; the run is then thrown so BullMQ records it failed, not an empty success.
    const nseBulkBlockQueue = new Queue('nse-bulk-block', { connection });
    await addJobWithCatchup(nseBulkBlockQueue, 'nse-bulk-block-daily', {}, {
      repeat: { pattern: '40 14 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'nse-bulk-block-daily',
      removeOnComplete: 3, removeOnFail: 3,
    });
    const nseBulkBlockWorker = new Worker('nse-bulk-block',
      async () => {
        // One step, so no StepTracker: its finish() and the handlers below would both record the run.
        await runPython('nse_bulk_block_fetcher.py', [], 3 * 60_000);
        // Published about 10:00 IST the next session; dated files stay available, so a missed evening fills itself (AF-20261026-54).
        await runPython('nse_short_selling_fetcher.py', [], 3 * 60_000);
        return { success: true };
      },
      { connection, concurrency: 1, lockDuration: 8 * 60_000 });
    nseBulkBlockWorker.on('completed', (job) => {
      recordHeartbeat('nse-bulk-block', 'success', undefined, bullJobDurationMs(job));
    });
    nseBulkBlockWorker.on('failed', (job, err) => {
      recordHeartbeat('nse-bulk-block', 'failed', err?.message, bullJobDurationMs(job));
    });
    console.log('[QUEUE] NSE bulk/block deal archive scheduled at 8:00 PM IST (weekdays)');

    // ── F&O order-book depth (03:50, 05:50, 07:50 UTC = 09:20, 11:20, 13:20 IST, weekdays) ──────
    // AF-20261203-10: only the 09:08 pre-open snapshot was stored. One sweep of the F&O list takes
    // 5-6 min at 1.5 s per name; the fetcher takes nothing outside 09:15-15:15 IST.
    const orderbookDepthQueue = new Queue('nse-orderbook-depth', { connection });
    await addJobWithCatchup(orderbookDepthQueue, 'nse-orderbook-depth-intraday', {}, {
      repeat: { pattern: '50 3,5,7 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'nse-orderbook-depth-intraday',
      removeOnComplete: 3, removeOnFail: 3,
    });
    const orderbookDepthWorker = new Worker('nse-orderbook-depth',
      async (job) => {
        // A restart catch-up can fire at any hour; a run that captures nothing must not read as success.
        if (await shouldSkipOnTradingHoliday(job) || !(await isMarketOpen())) return { skipped: true };
        // One step, so no StepTracker: its finish() and the handlers below would both record the run.
        await runPython('nse_orderbook_depth_fetcher.py', [], 12 * 60_000);
        return { success: true };
      },
      { connection, concurrency: 1, lockDuration: 15 * 60_000 });
    orderbookDepthWorker.on('completed', (job) => {
      if (job.returnvalue?.skipped) return;
      recordHeartbeat('nse-orderbook-depth', 'success', undefined, bullJobDurationMs(job));
    });
    orderbookDepthWorker.on('failed', (job, err) => {
      recordHeartbeat('nse-orderbook-depth', 'failed', err?.message, bullJobDurationMs(job));
    });
    console.log('[QUEUE] F&O order-book depth scheduled at 9:20, 11:20, 1:20 PM IST (weekdays)');

    // ── Results filings -> XBRL financials -> Q2 drift shadow arm (16:05 UTC = 21:35 IST, weekdays) ──
    // AF-20261008-42 (measurement.md 2026-10-11 pre-registration + 2026-10-12 amendment). 16:00 UTC is
    // dl-infer-daily's minute (jobPipelineOrdering.test.ts forbids a shared start), so this takes 16:05. Year-round, not season-gated: off-season the
    // listing finds few filings, the XBRL step has nothing to fetch and the grader re-grades closing
    // cohorts. The XBRL step parses filings broadcast in the last 10 days (its default window) that are
    // not yet in nse_filing_financials, at 1.5 s spacing and at most 600 GETs a run (backlog resumes next
    // day). Steps are T.run: a nonzero exit fails the run after the remaining steps have still run, so
    // the grader re-grades on what landed. No skip path exists, so no skip can be stamped as success.
    const q2DriftQueue = new Queue('q2-drift-shadow-arm', { connection });
    await addJobWithCatchup(q2DriftQueue, 'q2-drift-shadow-arm-daily', {}, {
      repeat: { pattern: '5 16 * * 1-5', tz: 'Etc/UTC' },
      jobId: 'q2-drift-shadow-arm-daily',
      removeOnComplete: 3, removeOnFail: 3,
    });
    const q2DriftWorker = new Worker('q2-drift-shadow-arm',
      async () => {
        const T = new StepTracker('q2-drift-shadow-arm');
        await T.run('nse-results-filings', () => runPython('nse_results_filings_fetcher.py', ['--daily'], 10 * 60_000));
        await T.run('bse-results-filings', () => runPython('bse_results_filings_fetcher.py', [], 5 * 60_000));
        // Beat/miss for the names that just reported, the same evening (AF-20261119-22). The full
        // universe still refreshes weekly in ml-weekly-data; this keeps results season current.
        await runPython('earnings_surprise_fetcher.py', ['--filed-within-days', '3'], 10 * 60_000)
          .catch(e => T.fail('earnings_surprise_recent', e));
        await T.run('nse-xbrl-financials', () => runPython('nse_xbrl_fundamentals_fetcher.py',
          ['--only-latest-per-symbol-period', '--max-requests', '600', '--min-interval', '1.5'], 35 * 60_000));
        await T.run('q2-drift-grader', () => runPython('q2_drift_shadow_arm.py', ['--persist'], 10 * 60_000));
        // Second read of the files ml-daily-ops asks for at about 19:30 (AF-20261228-11): NSE published them between 18:37
        // and 19:52 IST over 8 sessions. Sessions already stored are skipped.
        await T.run('nse-fo-bhav-second-read', () => runPython('nse_fo_bhav_history_fetcher.py', ['--days-back', '10', '--max-requests', '30'], 15 * 60_000));
        await T.run('nse-fo-positioning-second-read', () => runPython('nse_fo_market_positioning_fetcher.py', ['--days-back', '10'], 5 * 60_000));
        // Two pre-registered forward tests (AF-20261228-10); the second reads the positioning file stored just above.
        await T.run('news-leads-shadow', () => runPython('news_leads_shadow.py', ['--persist'], 5 * 60_000));
        const verdict = T.finish();
        return { success: verdict.ok, monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
      },
      { connection, concurrency: 1, lockDuration: 60 * 60_000 });
    q2DriftWorker.on('completed', (job) => {
      if (job.returnvalue?.monitorAlreadyRecorded) return;
      recordHeartbeat('q2-drift-shadow-arm', 'success', undefined, bullJobDurationMs(job));
    });
    q2DriftWorker.on('failed', (job, err) => {
      recordHeartbeat('q2-drift-shadow-arm', 'failed', err?.message, bullJobDurationMs(job));
    });
    console.log('[QUEUE] Results filings + XBRL + Q2 drift shadow arm scheduled at 9:35 PM IST (weekdays)');

    // ── Intraday regime refresh: VIX + USDINR + Nifty basis, every 15 min ──
    // '*/15 3-10 * * 1-5' = 03:00-10:45 UTC = 08:30-16:15 IST weekdays. Corrected 2026-08-30:
    // the old comment said '3:45-10:00 UTC = 9:15-15:30 IST', which is the NSE session, not what
    // this pattern fires. Cycles outside 09:15-15:30 IST no-op on the chain's own guard.
    //
    // Keep this note ABOVE the addJobWithCatchup call, not inside its opts: everything between
    // this queue's own jobName marker and its lockDuration counts against
    // jobRegistryGraceMinutesConsistency.test.ts's 4000-char MAX_LOOKAHEAD. Placing these four
    // lines inside the opts object pushed that distance to 4189 and broke the market-regime-
    // refresh + intraday-ranker cases of that test (CI, 2026-08-31) -- the same proximity-parser
    // fragility recurring-bugs.md already records for the 'ml-daily-ops' marker in this file.
    // The intraday chain's steps 1-3 report through one StepTracker named for this job's own
    // registered monitor id. pcr_fetcher and intraday_regime were bare .catch(console.warn), so
    // the intraday PCR/GEX refresh and app_settings.intraday_regime could both stop updating for
    // a whole session while that id still read green off market_regime_fetcher alone. The ranker
    // step uses T.run (not runQuiet) because 'intraday-ranker' is its own registered monitor id
    // and keeps its per-step heartbeat. The breadth capture keeps its own heartbeat too -- its
    // closed-market semantics differ (see monitorScripts.ts's intraday-breadth-capture entry) --
    // and is deliberately untouched.
    //
    // This explanation lives ABOVE the queue declaration, not inside the worker body, because
    // jobRegistryGraceMinutesConsistency.test.ts locates this worker's lockDuration by scanning
    // forward at most 4000 chars from the job-name literal below; prose in between eats that
    // budget (recurring-bugs.md's marker-distance class -- third instance in this file).
    const QUEUE_REGIME = 'market-regime-refresh';
    const regimeQueue = new Queue(QUEUE_REGIME, { connection });
    const regimeRep = await regimeQueue.getJobSchedulers();
    for (const r of regimeRep) await regimeQueue.removeJobScheduler(r.key);
    await addJobWithCatchup(regimeQueue, 'regime-intraday', {}, {
      repeat: { pattern: '*/15 3-10 * * 1-5' },
      jobId: 'regime-intraday',
      removeOnComplete: 3, removeOnFail: 3,
    });
    new Worker(QUEUE_REGIME,
      async () => {
        // Ordered intraday chain — runs every 15 min while the tape is live. Guard on the
        // holiday-aware status so this cron (weekday+time only) no-ops on holidays.
        if (!(await isMarketOpen())) {
          console.log('[QUEUE] intraday pipeline skipped — outside NSE market hours (weekend/holiday)');
          recordHeartbeat('market-regime-refresh', 'success');
          recordHeartbeat('intraday-ranker', 'success');
          return;
        }
        // 0) capture intraday breadth BEFORE the regime label that consumes it.
        // Previously this only ran as a side effect of liveStockData.ts's quote refresh,
        // which is cache-driven -- so it fired only when a user request happened to miss the
        // cache during market hours. Result: 54 snapshot rows total, with multi-day gaps, and
        // intraday_regime.py's (correct) staleness guard therefore dropped breadth from the
        // regime fusion most cycles. On this chain it runs every 15 min like its consumer.
        const slotMs = cycleSlotMs(Date.now());
        const breadthStart = Date.now();
        try {
          const { getOrRefreshAllStocks } = await import('./liveStockData');
          const { persistIntradayBreadth } = await import('./intradayBreadth');
          const quotes = await getOrRefreshAllStocks();
          const breadth = await persistIntradayBreadth(quotes);
          recordHeartbeat('intraday-breadth-capture', 'success', undefined, Date.now() - breadthStart);
          if (breadth) console.log(`[QUEUE] intraday breadth captured (score ${breadth.breadthScore})`);
        } catch (e) {
          console.warn('[QUEUE] intraday breadth capture failed:', (e as Error).message);
          recordHeartbeat('intraday-breadth-capture', 'failed', (e as Error).message, Date.now() - breadthStart);
        }
        const T = new StepTracker('market-regime-refresh');
        // 1) fetch live macro (VIX/USDINR/basis) → macro_asset_prices
        await T.runQuiet('market_regime_fetcher', () => runPython('market_regime_fetcher.py', [], 60_000));
        // 1b) Nifty PCR + dealer GEX (index-level only, ~90s) → macro_asset_prices. Previously
        // only refreshed once/day inside ml-daily-ops/quant-eod-sync, so the intraday regime
        // nowcast below fused a stale EOD PCR all session. This is the lightweight index-only
        // call (NOT so_option_chain_fetcher.py/stock_option_chain_fetcher.py, the ~30min/3min
        // per-stock scrapes that stay EOD-only) -- cheap enough for a 15-min cadence.
        await runPython('pcr_fetcher.py', ['--gex'], 90_000)
          .catch(e => T.fail('pcr_fetcher_intraday', e));
        // 2) fuse VIX/basis/MMI/breadth/PCR → app_settings.intraday_regime (non-fatal: ranker
        //    defaults to NEUTRAL if this is missing)
        await runPython('intraday_regime.py', [], 60_000)
          .catch(e => T.fail('intraday_regime', e));
        // 3) the night's published plans against today's session: Telegram once per newly
        //    invalidated plan or post-plan bearish headline (AF-20261119-21). Report only.
        //    Before the ranker, so the wait below never delays an alert.
        await sendPlanGuardAlerts().catch(e => T.fail('plan_guard_alerts', e));
        // 4) rank stocks for intraday off the fresh regime and this cycle's bars → intraday_recommendations
        await waitForIntradayBars(slotMs);
        await T.run('intraday-ranker', () => runPython('intraday_ranker.py', [], 5 * 60_000));
        T.finish();
      },
      // Generous lockDuration: four sequential runPython calls (~8.5 min worst case) plus the
      // shared 5-concurrent-subprocess semaphore wait, so BullMQ doesn't consider it stalled.
      { connection, concurrency: 1, lockDuration: 10 * 60_000 });
    console.log('[QUEUE] Intraday pipeline (regime fetch → PCR/GEX → regime label → ranker) scheduled every 15 min during market hours');

    // ── Closed-day early batch ────────────────────────────────────────────────
    // On a TRADING HOLIDAY (weekday, exchange shut) there is no market close to wait for, so run
    // the daily learning/ranking pipeline in the morning instead of the usual evening slot.
    // Weekends are handled separately by the early-Sunday weekly jobs. No-ops on normal sessions.
    // 2026-08-06: the usual evening/night crons for outcome-resolver/ml-daily-ops/unified-ranker
    // (dispatched here) and for every routine screener-sync/OHLCV-refresh/re-scoring job (mc-sync,
    // etnow-sync, et-marketstats-sync, trendlyne-screener-sync, stock-refresh, ohlcv-gap-fill-
    // daily, dl-feature-refresh, quant-eod-sync, stock-scoring, quant-scoring, confluence-
    // outcomes, dl-inference) now SKIP themselves on a trading holiday instead of duplicating —
    // see marketStatusService.ts's shouldSkipOnTradingHoliday, wired into each of their
    // processors. Only the three dispatched below still run (a closed-day-early-batch dispatch
    // always passes job.name='closed-day-early', which shouldSkipOnTradingHoliday recognizes and
    // never skips); the rest were skipped outright with no morning replacement, since re-syncing/
    // re-scoring off a session that never opened would just reproduce yesterday's data.
    const QUEUE_CLOSED_DAY = 'closed-day-early-batch';
    const closedDayQueue = new Queue(QUEUE_CLOSED_DAY, { connection });
    const cdRep = await closedDayQueue.getJobSchedulers();
    for (const r of cdRep) await closedDayQueue.removeJobScheduler(r.key);
    await addJobWithCatchup(closedDayQueue, 'closed-day-early-batch', {}, {
      // 07:10 IST weekdays (pre-open). Moved off 07:30 IST 2026-07-31 — it started on the
      // same minute as unified-ranker, which it also dispatches (with a 20-min delay) on
      // closed days, so the two were contending at exactly the moment it fans work out.
      repeat: { pattern: '40 1 * * 1-5' },
      jobId: 'closed-day-early-batch',
      removeOnComplete: 3, removeOnFail: 3,
    });
    new Worker(QUEUE_CLOSED_DAY,
      async (job) => {
        const elapsed = () => (job.processedOn ? Date.now() - job.processedOn : undefined);
        if (!(await isTradingHolidayToday())) {
          recordHeartbeat('closed-day-early-batch', 'success', undefined, elapsed()); // normal session / weekend — nothing to early-run
          return;
        }
        console.log('[QUEUE] Trading holiday — running daily pipeline early (outcome-resolver → ml-daily-ops → unified-ranker)');
        const opt = { removeOnComplete: 3, removeOnFail: 3 };
        try {
          await outcomeResolverQueue?.add('closed-day-early', {}, opt);
          await mlDailyOpsQueue?.add('closed-day-early', {}, opt);
          // The ranker itself waits for this ml-daily-ops run; the delay only keeps the start quiet.
          await unifiedRankerQueue?.add('closed-day-early', {}, { ...opt, delay: 20 * 60_000 });
          recordHeartbeat('closed-day-early-batch', 'success', undefined, elapsed());
        } catch (e) {
          console.warn('[QUEUE] closed-day-early-batch failed:', (e as Error).message);
          recordHeartbeat('closed-day-early-batch', 'failed', (e as Error).message, elapsed());
        }
      },
      { connection, concurrency: 1, lockDuration: 5 * 60_000 });
    console.log('[QUEUE] Closed-day early batch scheduled (pre-open weekdays; runs the daily pipeline early on trading holidays)');

    // ── OHLCV Backfill ───────────────────────────────────────────────────────
    // Worker handles both one-time full backfill and recurring weekly gap-fill
    ohlcvBackfillQueue = new Queue(QUEUE_OHLCV_BACKFILL, { connection });
    ohlcvBackfillWorker = new Worker(QUEUE_OHLCV_BACKFILL,
      async (job: Job) => {
        // 2026-08-06: skip only the DAILY gap-fill (job.name === 'ohlcv-gap-fill-daily') on a
        // trading holiday -- there's no new session to gap-fill. Weekly/full/indices/startup
        // modes on this same queue are untouched (weekly fetches are fine; full/indices/startup
        // are one-off catch-up runs, not routine daily waste).
        if (job.name === 'ohlcv-gap-fill-daily' && await shouldSkipOnTradingHoliday(job)) {
          console.log('[QUEUE] ohlcv-gap-fill-daily skipped — trading holiday, no new session to gap-fill');
          return { success: true, skipped: true };
        }
        if (job.name === 'ohlcv-official-close') {
          if (await shouldSkipOnTradingHoliday(job)) return { success: true, skipped: true };
          return processDLPython('reconcile_stock_ohlcv_from_bhavcopy.py', ['--closing-file'], 20 * 60_000);
        }
        const mode = (job.data?.mode as string) || 'gap-fill';
        const lookback = (job.data?.lookback as number) || 30;
        return processDLPython('backfill_ohlcv.py', ['--mode', mode, '--lookback', String(lookback)]);
      },
      {
        connection,
        concurrency: 1,
        lockDuration: 3 * 60 * 60 * 1000,
        lockRenewTime: 15 * 60 * 1000,
        stalledInterval: 15 * 60 * 1000,
        maxStalledCount: 3,
      });
    ohlcvBackfillWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      if (result?.skipped) return;
      // Own heartbeat: sharing 'ohlcv-backfill' would let a 16:40 success hide a failed 16:20 gap-fill.
      if (job.name === 'ohlcv-official-close') {
        recordHeartbeat('ohlcv-official-close', 'success', undefined, bullJobDurationMs(job));
        return;
      }
      console.log(`[QUEUE] ohlcv-backfill (${job.data?.mode}) done`);
      updateMonitorState('ohlcv-backfill', 'success', undefined, bullJobDurationMs(job));
    });
    ohlcvBackfillWorker.on('failed', (job, err) => {
      if (job?.name === 'ohlcv-official-close') {
        console.error('[QUEUE] ohlcv-official-close failed:', err.message);
        recordHeartbeat('ohlcv-official-close', 'failed', err.message, bullJobDurationMs(job));
        return;
      }
      console.error('[QUEUE] ohlcv-backfill failed:', err.message);
      updateMonitorState('ohlcv-backfill', 'failed', err.message, bullJobDurationMs(job));
    });

    // Weekly gap-fill: Saturday 5:30 AM IST = Saturday 00:00 UTC.
    // Moved off Saturday 02:00 IST 2026-08-30. That slot is expressed in UTC as FRIDAY 20:30,
    // which put a 30-day full-universe backfill inside the tail of the Friday weekday chain
    // (live-measured: it ran 02:01 on Sat 2026-08-29 while trendlyne-daily-fetch was still
    // finishing at 00:14 and chatbot-reingest at 01:30). Saturday 00:00 UTC is the earliest
    // Saturday-ANCHORED slot available -- any IST Saturday time before 05:30 is still Friday in
    // UTC -- so this both clears the weekday tail and makes the cron string's day-of-week field
    // agree with the day the job actually runs on.
    // Daily gap-fill: weekdays 4:15 PM IST = 10:45 UTC (after market close, lookback 3 days)
    const ohlcvRep = await ohlcvBackfillQueue.getJobSchedulers();
    for (const r of ohlcvRep) await ohlcvBackfillQueue.removeJobScheduler(r.key);
    // THURSDAY 23:30 IST (18:00 UTC). Moved off Saturday 00:00 UTC 2026-09-12
    // (AF-20260912-13): NSE does not trade at the weekend, and stock_ohlcv holds ZERO
    // Saturday/Sunday bars (verified live), so a Saturday run cannot observe a single bar
    // that Friday's ohlcv-gap-fill-daily had not already seen. The only thing this 30-day
    // full-universe sweep can legitimately catch is a vendor RESTATING an older bar, which
    // is not weekend-sensitive and does not need to sit in the Saturday training window.
    // A weekday slot also keeps it clear of ml-daily-ops (13:20 UTC + 3.9h worst case) and
    // of ml-weekly-data (Friday 18:00 UTC). The 30-day lookback makes the exact weekday
    // irrelevant to coverage -- only the latency of repairing a restated bar changes.
    await addJobWithCatchup(ohlcvBackfillQueue, 'ohlcv-gap-fill-weekly', { mode: 'gap-fill', lookback: 30 }, {
      repeat: { pattern: '0 18 * * 4' },
      jobId: 'ohlcv-gap-fill-weekly',
      removeOnComplete: 2, removeOnFail: 3,
    });
    await addJobWithCatchup(ohlcvBackfillQueue, 'ohlcv-gap-fill-daily', { mode: 'gap-fill', lookback: 3 }, {
      // 04:20 PM IST (10:50 UTC). Moved off 4:15 PM 2026-07-31 — it started on the same
      // minute as research-postclose. Order that matters is unchanged and now explicit:
      // stock-refresh 4:00 PM writes the day's bar -> this gap-fills it 4:20 PM ->
      // dl-feature-refresh reads stock_ohlcv at 5:00 PM.
      repeat: { pattern: '50 10 * * 1-5' },
      jobId: 'ohlcv-gap-fill-daily',
      removeOnComplete: 3, removeOnFail: 3,
    });
    // 16:40 IST: NSE publishes its closing-price file at 16:33 (AF-20261228-09). The jobs that read the day's closes
    // (stuck-signal-resolver, mover-capture, dl-feature-refresh) start after it; closingPriceTimings.test.ts holds the order.
    await addJobWithCatchup(ohlcvBackfillQueue, 'ohlcv-official-close', {}, {
      repeat: { pattern: '10 11 * * 1-5' },
      jobId: 'ohlcv-official-close',
      removeOnComplete: 3, removeOnFail: 3,
    });

    // Startup check: if stock_ohlcv has fewer than 1000 rows trigger full backfill once
    // 2026-08-10: this was `SELECT COUNT(*) FROM stock_ohlcv` and it BLOCKED SERVER STARTUP.
    // stock_ohlcv is a compressed TimescaleDB hypertable (~2.6M rows, 24 chunks), so an
    // unbounded COUNT(*) must touch every chunk; measured >2 MINUTES under concurrent write
    // load. initializeQueues() is awaited BEFORE httpServer.listen(), so the symptom was not a
    // database error -- port 3000 simply never opened while pm2 reported the process "online"
    // and BullMQ jobs kept running normally. Spelled out because it is near-undiagnosable from
    // the outside.
    //
    // The question is "are there at least 1000 rows?", which never needed an exact count.
    // LIMIT 1 OFFSET 999 stops at the 1000th row: milliseconds, and O(1) in table size.
    const hasEnoughOhlcv = await dbGet<any>('SELECT 1 AS c FROM stock_ohlcv LIMIT 1 OFFSET 999');
    if (!hasEnoughOhlcv) {
      console.log('[QUEUE] stock_ohlcv sparse (<1000 rows) - queuing full backfill');
      await addJobWithCatchup(ohlcvBackfillQueue, 'ohlcv-full-backfill-startup', { mode: 'full' }, {
        jobId: 'ohlcv-full-backfill-startup',
        removeOnComplete: 1, removeOnFail: 3,
      });
    } else {
      // Always ensure NIFTY50 index history is present
      // Same reasoning: EXISTS, not COUNT(*). Only presence matters, and the symbol index
      // makes this a single index probe instead of a per-chunk scan.
      const hasNifty = await dbGet<any>("SELECT 1 AS c FROM stock_ohlcv WHERE symbol='NIFTY50' LIMIT 1");
      if (!hasNifty) {
        console.log('[QUEUE] NIFTY50 missing from stock_ohlcv — queuing index backfill');
        await addJobWithCatchup(ohlcvBackfillQueue, 'ohlcv-indices-startup', { mode: 'indices' }, {
          jobId: 'ohlcv-indices-startup',
          removeOnComplete: 1, removeOnFail: 3,
        });
      }
    }

    const confluenceJobs = await registerConfluenceJobs();
    ({ queue: confluenceComputeQueue, worker: confluenceComputeWorker } = confluenceJobs.compute);
    ({ queue: confluenceOutcomesQueue, worker: confluenceOutcomesWorker } = confluenceJobs.outcomes);

    const agentJobs = await registerAgentJobs(connection);
    ({ queue: agentDataScientistQueue, worker: agentDataScientistWorker } = agentJobs.dataScientist);
    ({ queue: agentStrategistQueue, worker: agentStrategistWorker } = agentJobs.strategist);
    ({ queue: agentAuditorQueue, worker: agentAuditorWorker } = agentJobs.auditor);
    ({ queue: agentOptimizerQueue, worker: agentOptimizerWorker } = agentJobs.optimizer);
    ({ queue: agentMorningAlphaQueue, worker: agentMorningAlphaWorker } = agentJobs.morningAlpha);

    const syncJobs = await registerSyncJobs(connection);
    ({ queue: screenerPerfQueue, worker: screenerPerfWorker } = syncJobs.screenerPerf);
    ({ queue: companyProfilesSyncQueue, worker: companyProfilesSyncWorker } = syncJobs.companyProfilesSync);
    ({ queue: tickertapeScorecardQueue, worker: tickertapeScorecardWorker } = syncJobs.tickertapeScorecard);
    ({ queue: nseScreenerSyncQueue, worker: nseScreenerSyncWorker } = syncJobs.nseSync);

    // End Of Day Quant Sync queue (Daily 12:30 UTC / 18:00 IST)
    // ----------------------------------------------------
    quantEodSyncQueue = new Queue(QUEUE_QUANT_EOD_SYNC, { connection });

    const qeRepeatables = await quantEodSyncQueue.getJobSchedulers();
    for (const r of qeRepeatables) {
      await quantEodSyncQueue.removeJobScheduler(r.key);
    }
    await addJobWithCatchup(quantEodSyncQueue, 
      'sync-quant-eod',
      {},
      {
        repeat: { pattern: '30 16 * * 1-5' }, // 10:00 PM IST (16:30 UTC), Mon-Fri after daily ops
        jobId: 'quant-eod-sync-daily',
        removeOnComplete: 3,
        removeOnFail: 3,
      },
    );

    quantEodSyncWorker = new Worker(
      QUEUE_QUANT_EOD_SYNC,
      // 5.5h backstop. NOT sized off lockDuration: the last three runs took 153/157/239 min and
      // all completed fine — lockRenewTime keeps renewing while the worker lives, so the 120min
      // lock bounds silence, not runtime. Anything under ~4h would kill healthy nightly runs.
      // The per-step budgets are the real defense and must stay the binding constraint, so this
      // sits above their ~207min worst-case (phases count only their slowest member); it only
      // catches a hang in an unwrapped gap.
      (job) => withJobTimeout('quant-eod-sync', 5.5 * 60 * 60_000, () => processQuantEodSync(job)),
      {
        connection,
        concurrency: 1,
        lockDuration: 120 * 60_000,
        lockRenewTime: 15 * 60_000,
        stalledInterval: 15 * 60 * 1000,
        maxStalledCount: 3,
      }
    );
    quantEodSyncWorker.on('completed', () => console.log('[QUEUE] quant-eod-sync done'));
    quantEodSyncWorker.on('failed', (job, e) => {
      // The processor's own catch can't see a timeout — it rejects outside the processor —
      // so mark the state here too, otherwise a timed-out run leaves the last success showing.
      updateMonitorState('quant-eod-sync', 'failed', e.message, bullJobDurationMs(job));
      console.error('[QUEUE] quant-eod-sync failed:', e.message);
    });

    trendlyneDailyFetchQueue = new Queue(QUEUE_TRENDLYNE_DAILY_FETCH, { connection });

    const dailyFetchRepeatables = await trendlyneDailyFetchQueue.getJobSchedulers();
    for (const r of dailyFetchRepeatables) {
      await trendlyneDailyFetchQueue.removeJobScheduler(r.key);
    }
    await addJobWithCatchup(trendlyneDailyFetchQueue,
      'trendlyne-daily-fetch',
      {},
      {
        // 19:15 IST (was 10:00, AF-20261119-22): most of these columns are price-derived (MCAP_Q,
        // PE_TTM, PBV_A, relative performance vs NIFTY/sector), so a 10:00 read stored a
        // 45-minute-old session price as the day's value. After the close every row is the
        // session's close-based value; withTrendlyneSlot serializes it behind the 18:10 screener sync.
        repeat: { pattern: '45 13 * * 1-5' },
        jobId: 'trendlyne-daily-fetch-daily',
        removeOnComplete: 5,
        removeOnFail: 3,
      },
    );

    trendlyneDailyFetchWorker = new Worker(
      QUEUE_TRENDLYNE_DAILY_FETCH,
      async (job: Job) => {
        if (job.data?.symbol) {
          // A per-symbol child left by the pre-2026-11-19 fan-out: the bulk sweep covers it.
          console.log(`[QUEUE] trendlyne-daily-fetch legacy child ${job.data.symbol} ignored (bulk sweep)`);
          return { skipped: true };
        }
        // No session, no new close: a holiday run would stamp the holiday with the last session's values.
        if (await shouldSkipOnTradingHoliday(job)) {
          console.log('[QUEUE] trendlyne-daily-fetch skipped — trading holiday');
          return { skipped: true };
        }
        const { pages, persisted } = await withTrendlyneSlot(() => runTrendlyneMetricsBulkFetch());
        console.log(`[QUEUE] trendlyne-daily-fetch bulk sweep: ${persisted} symbols over ${pages} pages`);
        return { skipped: false };
      },
      { connection, concurrency: 1, lockDuration: 30 * 60_000 }
    );

    trendlyneDailyFetchWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      if (result?.skipped) return;
      recordHeartbeat('trendlyne-daily-fetch', 'success', undefined, bullJobDurationMs(job));
    });
    trendlyneDailyFetchWorker.on('failed', (job, e) => {
      console.error('[QUEUE] trendlyne-daily-fetch failed:', e.message);
      if (job?.data?.symbol) return;
      recordTrendlyneDailyFailure(e?.message, bullJobDurationMs(job));
    });

    const trendlyneWeeklyJobs = await registerTrendlyneWeeklyJobs(connection);
    ({ queue: trendlyneMidweekQueue, worker: trendlyneMidweekWorker } = trendlyneWeeklyJobs.midweek);
    ({ queue: trendlyneRatiosMonthlyQueue, worker: trendlyneRatiosMonthlyWorker } = trendlyneWeeklyJobs.ratiosMonthly);
    // trendlyne-catchup owns its own Queue/Worker; nothing outside this module reads them, so
    // unlike its siblings there is no module-level binding to assign here.

    // ── Unified Ranker — daily at 22:30 IST (17:00 UTC) ─────────────────
    // Before ranking, the processor waits (bounded, 40 min) for every job in RANKER_UPSTREAM to
    // finish today's run: the cron offset alone let 2026-10-28 rank before ml-daily-ops finished
    // (AF-20261112-07). The lock renews while waiting; 40 min + a ~15 min run stays inside the
    // registry's 95-min grace.
    unifiedRankerQueue = new Queue(QUEUE_UNIFIED_RANKER, { connection });
    const unifiedRankerWorkerInstance = new Worker(
      QUEUE_UNIFIED_RANKER,
      async (job) => {
        // 2026-08-06: skip the standalone 07:30 IST trigger on a trading holiday --
        // closed-day-early-batch already dispatches a 'closed-day-early'-named run (with a
        // 20-min delay after ml-daily-ops) that same morning.
        if (await shouldSkipOnTradingHoliday(job)) {
          console.log('[QUEUE] unified-ranker skipped — trading holiday (closed-day-early-batch already ran this morning)');
          return { skipped: true };
        }
        console.log('[QUEUE] unified-ranker starting...');
        await waitForRankerInputsLogged(job);
        // 45 min (AF-20260917-20): the previous 30-min budget — itself a raise from 5 min,
        // which had timeout-killed 19 of its last 24 runs — timeout-killed AGAIN on
        // 2026-09-16 AND 2026-09-17 at exactly 17:30:08 UTC, leaving unified_recommendations
        // with ZERO rows for 09-17 (the 09-16 slot was saved only by a 17:42 catch-up).
        // Healthy runs measure 7-12 min (job_run_history duration_ms 418-708s), so the two
        // failures were HANGS under concurrent evening load (confluence-compute's own 30-min
        // cadence + the 17:10 digest reads + dq pollers), not legitimately longer work —
        // this budget is headroom against DB-contention tail latency, not a growing workload.
        // The run itself scans 2,352 candidates through a 90d recommendation_log RL-gate
        // map plus 700k-row confluence window scans (its own stderr).
        //
        // 45min -> 75min (2026-09-29, AF-20260929-04): this block's own protocol says raise
        // only when successful runs actually moved -- they have: 436s (09-23) -> 37min (09-24)
        // measured success, and BOTH 09-28 failures died at exactly 2,700,000ms (cut at the
        // cap, not hung). 37min vs a 45min cap = the 1.2x-headroom class, during the
        // post-close cluster + nightly memory squeeze (AF-20260928-03). 75min ~ 2x worst success.
        await runPython('unified_ranker.py', [], UNIFIED_RANKER_TIMEOUT_MS);

        // Immutable input archive; never fails the run (alarm: ranker-input-snapshot-freshness DQ).
        // 118s measured; 75+5 min stays inside the 85-min lock.
        await new StepTracker('unified-ranker').runQuiet('ranker_input_snapshot',
          () => runPython('ranker_input_snapshot.py', ['--persist'], 5 * 60_000));

        // Push today's highest-conviction canonical picks over WebSocket (2026-08-05 fix --
        // see unifiedSignalBroadcast.ts's header for the gap this closes). Best-effort: the
        // ranker's own DB write already succeeded above, so a broadcast failure here must
        // never fail the job.
        try {
          const { broadcastCanonicalPicks } = await import('./unifiedSignalBroadcast');
          const { wsSignalService } = await import('./websocketService');
          const sent = await broadcastCanonicalPicks(wsSignalService);
          console.log(`[QUEUE] unified-ranker broadcast ${sent} canonical pick(s) over WebSocket`);
        } catch (e) {
          console.warn('[QUEUE] unified-ranker WS broadcast failed:', (e as Error).message);
        }
      },
      // No lockDuration previously -- fell back to BullMQ's 30s default while awaiting a
      // runPython call allowed up to 5 minutes, causing repeated "job stalled" failures
      // (confirmed in job_heartbeat: 3 stalls on 2026-07-09 alone). 35 -> 55 min
      // (AF-20260917-20): the lock must cover the runPython budget, now 45 min; a lock
      // shorter than the budget is the exact lock-vs-budget undercount recurring-bugs.md
      // records (AF-20260912-16's nse-sync lesson).
      // 55 -> 85 min (2026-09-29, AF-20260929-04): runPython is now 75 min; a 55-min lock
      // would stall-redeliver a legitimate 56-75 min run. Same +10 buffer as the bump above.
      { connection, concurrency: 1, lockDuration: 85 * 60_000 },
    );
    unifiedRankerWorker = unifiedRankerWorkerInstance;

    const staleUR = await unifiedRankerQueue.getJobSchedulers();
    for (const r of staleUR) await unifiedRankerQueue.removeJobScheduler(r.key);
    await addJobWithCatchup(unifiedRankerQueue, 
      'unified-ranker-daily',
      {},
      {
        // 22:30 IST (17:00 UTC), post-close. Was 07:30 IST (02:00 UTC) — pre-open next day.
        // Moved to 22:30 IST so all daily recommendations, digests, and ranker updates complete before 23:30 IST.
        repeat:  { pattern: '0 17 * * 1-5' },
        jobId:   'unified-ranker-daily-repeatable',
        attempts: 2,
        backoff:  { type: 'fixed', delay: 60_000 },
        // Every other of the 38 other job registrations in this file sets this; this one was
        // the sole holdout (found in the 2026-08-20 performance audit's bracket-matched sweep
        // of every addJobWithCatchup/*.add() call). No Worker in this file sets a
        // defaultJobOptions fallback either, so BullMQ's real default -- keep job data in
        // Redis forever -- applied here alone. Runs 5x/week; unbounded over the process's life.
        removeOnComplete: { age: 86400 * 3 },
        removeOnFail: { age: 86400 * 3, count: 20 },
      },
    );
    unifiedRankerWorkerInstance.on('completed', (job, result) => {
      // A holiday skip is not a success (jobHeartbeat.ts: "a skip is deliberately NOT stamped as a
      // success"; the lateness math forgives the idle slot). Stamping it overwrote the morning
      // closed-day run's real verdict with a 0 s success every holiday evening (AF-20261002-04).
      if ((result as { skipped?: boolean } | undefined)?.skipped) return;
      console.log('[QUEUE] unified-ranker done');
      recordHeartbeat('unified-ranker', 'success', undefined, bullJobDurationMs(job));
    });
    unifiedRankerWorkerInstance.on('failed', async (job, err) => {
      console.error('[QUEUE] unified-ranker failed:', err.message);
      recordHeartbeat('unified-ranker', 'failed', err.message, bullJobDurationMs(job));
      // AF-20260917-20: a timeout-failed scheduled run used to leave unified_recommendations
      // stale until the NEXT day's cron — addJobWithCatchup's miss detector takes the most
      // recent completed OR failed BullMQ job as "schedule covered" (its 2026-08-29
      // anti-storm rule), and the attempts:2 retry proved unreliable live: the 2026-09-17
      // 17:30 UTC failure produced no second run. Queue ONE bounded make-up, 15 min later,
      // when nothing is already pending. The name check makes this non-recursive: only a
      // failed SCHEDULED run queues a make-up, and a failed make-up queues nothing.
      try {
        if (!job || job.name !== 'unified-ranker-daily') return;
        const counts = await Promise.all([
          unifiedRankerQueue!.getActiveCount(),
          unifiedRankerQueue!.getWaitingCount(),
          unifiedRankerQueue!.getDelayedCount(),
        ]);
        if (counts.some(c => c > 0)) return; // a retry or make-up is already in flight
        await unifiedRankerQueue!.add('unified-ranker-makeup', {}, {
          delay: 15 * 60_000,
          removeOnComplete: { age: 86400 * 3 },
          removeOnFail: { age: 86400 * 3, count: 20 },
        });
        console.warn('[QUEUE] unified-ranker failed — queued one bounded make-up run in 15 min (AF-20260917-20)');
      } catch (e) {
        console.warn('[QUEUE] unified-ranker make-up scheduling failed:', (e as Error).message);
      }
    });

    await registerDigestJobs(connection);

    // ── Daily data-integrity report — 3:00 AM IST (21:30 UTC), every day (moved out of the post-close peak, AF-20260917-24) ──────────
    // Formal cron wrapper around dataQualityChecks.ts's ~25-check suite (2026-08-01 audit).
    // The 15-min setInterval poll in jobWatchdog.ts already runs these checks continuously
    // and pages on critical failures -- this does NOT replace that, it exists because the
    // poll itself was never a monitored JOB_REGISTRY job (an unregistered setInterval has no
    // lateness detection: a dead process silently takes monitoring down with it, same class
    // of gap job-digest had before it was registered). Sends a pass/warn/fail summary
    // regardless of outcome, so a quiet day is confirmed rather than assumed. Moved from
    // 8:40 AM IST to 11 PM IST by 37c0fec (2026-08-27, "optimize Indian market timelines") to
    // run after that day's post-market chain -- unified-ranker (22:30 IST), job-digest
    // (22:50 IST) and recommendations-digest (22:40 IST weekdays) -- so the report reflects
    // that day's freshly-built state instead of the previous evening's. This paragraph was
    // left describing the old morning slot for a day; the pattern below was already correct.
    const QUEUE_DATA_QUALITY_DAILY = 'data-quality-daily';
    const dataQualityDailyQueue = new Queue(QUEUE_DATA_QUALITY_DAILY, { connection });
    const dataQualityDailyWorker = new Worker(
      QUEUE_DATA_QUALITY_DAILY,
      async () => {
        const { runDataQualityChecks } = await import('./dataQualityChecks');
        const results = await runDataQualityChecks();
        const passed = results.filter(r => r.status === 'pass').length;
        const warned = results.filter(r => r.status === 'warn');
        const failed = results.filter(r => r.status === 'fail' || r.status === 'error');
        const criticalFailed = failed.filter(r => r.critical);

        // scripts/daily_failure_triage.py (2026-08-15): ~125 of ~148 queues.ts steps are bare
        // `.catch(e => console.warn(...))`, so their failures are logged and never surface --
        // job_heartbeat stays 'success', this very check suite has no coverage for them, and
        // the only way they were previously found was an occasional manual weekly log review.
        // Wrapping all 125 call sites in StepTracker is the fuller fix and a large, risky edit
        // to a file several sessions touch concurrently; this reuses the digest that already
        // exists and is already read daily, at zero risk to the job chain itself.
        let untrackedFailures: { key: string; n: number; days: number; sample: string }[] = [];
        try {
          // runPython resolves relative to src/server/*.py; the triage script lives in
          // scripts/, one level up, so it's invoked via its relative path from there.
          const { stdout } = await runPython('../../scripts/daily_failure_triage.py', ['--days', '1', '--json'], 30_000);
          untrackedFailures = JSON.parse(stdout);
        } catch (e) {
          console.warn('[QUEUE] daily_failure_triage step failed (non-fatal, digest continues):', (e as Error).message);
        }

        // r.detail routinely embeds raw snake_case table names (e.g. "mf_sector_allocation is
        // empty") -- unbalanced underscores kill this whole single-message digest in Telegram's
        // legacy Markdown parser (confirmed live 2026-08-04, 08:40 IST, matching this job's cron).
        const lines = [`📊 *Daily Data-Integrity Report*`, `${passed}/${results.length} checks passed.`];
        if (failed.length) {
          lines.push('', '*Failures:*');
          for (const r of failed) lines.push(`${r.critical ? '🚨' : '⚠️'} \`${sanitizeMarkdown(r.label)}\` — ${sanitizeMarkdownWithCode(r.detail)}`);
        }
        if (warned.length) {
          lines.push('', '*Warnings:*');
          for (const r of warned) lines.push(`⚠️ \`${sanitizeMarkdown(r.label)}\` — ${sanitizeMarkdownWithCode(r.detail)}`);
        }
        if (untrackedFailures.length) {
          // Deliberately a WARNING section, never a throw source: unlike the DQ checks above
          // (which only fire on a known, named condition someone chose to watch), this is raw
          // log triage and its first-ever run already surfaced 15 pre-existing signatures with
          // no muting review done yet. Throwing on all of them immediately would be exactly the
          // alert-fatigue failure dq-new-failures (added the same day) exists to prevent -- this
          // needs a triage pass to populate daily_failure_triage.py's MUTED set for known-benign
          // upstream conditions before graduating any of it to critical.
          lines.push('', '*Untracked step failures (not in job_heartbeat):*');
          for (const f of untrackedFailures.slice(0, 10)) {
            lines.push(`⚠️ \`${sanitizeMarkdown(f.key)}\` — ${f.n}x/${f.days}d — ${sanitizeMarkdown(f.sample)}`);
          }
          if (untrackedFailures.length > 10) lines.push(`… and ${untrackedFailures.length - 10} more (run scripts/daily_failure_triage.py for the full list)`);
        }
        await telegramService.sendMarkdownMessage(lines.join('\n'));

        if (criticalFailed.length) {
          // The 15-min poll already alerted on these individually; failing this job too
          // means a stuck critical failure shows up as "late" in the digest, not just as a
          // once-a-day Telegram message that's easy to miss among the rest of the channel.
          throw new Error(`${criticalFailed.length} critical data-quality check(s) failing: ${criticalFailed.map(r => r.id).join(', ')}`);
        }
      },
      { connection, concurrency: 1, lockDuration: 5 * 60_000 },
    );
    dataQualityDailyWorker.on('completed', (job) => {
      console.log('[QUEUE] data-quality-daily sent');
      recordHeartbeat('data-quality-daily', 'success', undefined, bullJobDurationMs(job));
    });
    dataQualityDailyWorker.on('failed', (job, err) => {
      console.error('[QUEUE] data-quality-daily failed:', err.message);
      recordHeartbeat('data-quality-daily', 'failed', err.message, bullJobDurationMs(job));
    });

    const dataQualityRepeatables = await dataQualityDailyQueue.getJobSchedulers();
    for (const r of dataQualityRepeatables) await dataQualityDailyQueue.removeJobScheduler(r.key);
    // 17:30 → 21:30 UTC (AF-20260917-24): 23:00 IST sat inside the post-close cluster, where
    // this job's own ~40-min run of unindexed max(date) scans over the 17M-row giants both
    // suffered and amplified the connection-pool collapse that killed the 09-17 evening chain
    // (545 connect-timeouts in the 23:00 IST hour). 03:00 IST is after the cluster's observed
    // end (~01:35 IST) and before the 04:00 IST logical-session cutoff, so the report still
    // labels the same trading day — and unified-ranker + digests still precede it.
    await addJobWithCatchup(dataQualityDailyQueue, 'data-quality-daily-run', {}, {
      repeat: { pattern: '30 21 * * *' }, // 3:00 AM IST (21:30 UTC), daily after unified-ranker & digests
      jobId: 'data-quality-daily-repeatable',
      removeOnComplete: 3,
      removeOnFail: 3,
    });

    // ── Trendlyne Checklist Cycle (self-rescheduling, random interval) ──────────
    trendlyneChecklistCycleQueue = new Queue(QUEUE_TRENDLYNE_CHECKLIST_CYCLE, { connection });
    trendlyneChecklistCycleWorker = new Worker(
      QUEUE_TRENDLYNE_CHECKLIST_CYCLE,
      processTrendlyneChecklistCycle,
      { connection, concurrency: 1, lockDuration: 20 * 60 * 1000, lockRenewTime: 3 * 60 * 1000 },
    );
    trendlyneChecklistCycleWorker.on('completed', (job, result?: { skipped?: boolean }) => {
      if (result?.skipped) return;
      recordHeartbeat('trendlyne-checklist-cycle', 'success', undefined, bullJobDurationMs(job));
    });
    trendlyneChecklistCycleWorker.on('failed', (job, err) => {
      console.error('[QUEUE] trendlyne-checklist-cycle failed:', err.message);
      recordHeartbeat('trendlyne-checklist-cycle', 'failed', err.message, bullJobDurationMs(job));
    });

    // Only kick off the self-rescheduling chain if one isn't already pending —
    // otherwise every dev restart (tsx watch) spawns a duplicate chain.
    const pendingChecklistJobs =
      (await trendlyneChecklistCycleQueue.getWaitingCount()) +
      (await trendlyneChecklistCycleQueue.getDelayedCount()) +
      (await trendlyneChecklistCycleQueue.getActiveCount());
    if (pendingChecklistJobs === 0) {
      await trendlyneChecklistCycleQueue.add('checklist-cycle-tick', {}, { delay: 60_000, removeOnComplete: 3, removeOnFail: 3 });
    }
    console.log('[QUEUE] Trendlyne checklist cycle scheduled (random 15-45 min intervals)');

    console.warn = _origWarn;
    startHeartbeatMonitor();
    startJobWatchdog();
    console.log('[QUEUE] BullMQ initialised (stock-refresh + ai-signals)');

    return true;
  } catch (err: any) {
    console.warn = _origWarn;
    console.warn('[QUEUE] BullMQ unavailable (Redis down?) — falling back to setInterval:', err.message);
    stockRefreshQueue = null;
    aiSignalsQueue    = null;
    stockScoringQueue = null;
    trendlyneIntradayQueue = null;

    // Confluence compute fallback: run every 30 min when Redis is unavailable
    if (!confluenceFallbackTimer) {
      const runConfluenceFallback = async () => {
        try {
          const { computeConfluenceSignals } = await import('./confluenceEngine');
          await computeConfluenceSignals();
          console.log('[QUEUE-FALLBACK] confluence-compute completed');
        } catch (e: any) {
          console.warn('[QUEUE-FALLBACK] confluence-compute failed:', e.message);
        }
      };
      runConfluenceFallback(); // run immediately on startup
      confluenceFallbackTimer = setInterval(runConfluenceFallback, 30 * 60 * 1000);
      console.log('[QUEUE-FALLBACK] confluence-compute setInterval started (every 30 min)');
    }

    if (!liveScreenerFallbackTimer) {
      const runLiveScreenerFallback = async () => {
        try {
          if (!(await isMarketOpen())) return;
          const { runLiveScreenerCollection } = await import('./liveScreenerCollector');
          await runLiveScreenerCollection();
          console.log('[QUEUE-FALLBACK] live-screener-collect completed');
        } catch (e: any) {
          console.warn('[QUEUE-FALLBACK] live-screener-collect failed:', e.message);
        }
      };
      runLiveScreenerFallback(); // run immediately on startup if appropriate
      liveScreenerFallbackTimer = setInterval(runLiveScreenerFallback, 15 * 60 * 1000);
      console.log('[QUEUE-FALLBACK] live-screener-collect setInterval started (every 15 min)');
    }

    return false;
  }
}

// ─── Graceful shutdown ────────────────────────────────────────────────────────

export async function shutdownQueues(): Promise<void> {
  await Promise.allSettled([
    stockWorker?.close(),
    signalWorker?.close(),
    scoringWorker?.close(),
    mcScreenerSyncWorker?.close(),
    etnowScreenerSyncWorker?.close(),
    etMarketstatsSyncWorker?.close(),
    trendlyneScreenerSyncWorker?.close(),
    fundamentalsSyncWorker?.close(),
    quantScoringWorker?.close(),
    walkForwardOptimizeWorker?.close(),
    factorBacktestWorker?.close(),
    stockRefreshQueue?.close(),
    aiSignalsQueue?.close(),
    stockScoringQueue?.close(),
    mcScreenerSyncQueue?.close(),
    etnowScreenerSyncQueue?.close(),
    etMarketstatsSyncQueue?.close(),
    trendlyneScreenerSyncQueue?.close(),
    fundamentalsSyncQueue?.close(),
    quantScoringQueue?.close(),
    walkForwardOptimizeQueue?.close(),
    factorBacktestQueue?.close(),
    technicalSignalsWorker?.close(),
    technicalSignalsQueue?.close(),
    signalOutcomesQueue?.close(),
    newsSentimentWorker?.close(),
    newsSentimentQueue?.close(),
    trendlyneIntradayWorker?.close(),
    trendlyneIntradayQueue?.close(),
    trendlyneDailyFetchWorker?.close(),
    trendlyneDailyFetchQueue?.close(),
    outcomeResolverWorker?.close(),
    outcomeResolverQueue?.close(),
    mlDailyOpsWorker?.close(),
    mlDailyOpsQueue?.close(),
    mlNightlyExtrasWorker?.close(),
    mlNightlyExtrasQueue?.close(),
    researchPremarketWorker?.close(),
    researchPremarketQueue?.close(),
    researchPostcloseWorker?.close(),
    researchPostcloseQueue?.close(),
    dlMacroFetchWorker?.close(),
    dlMacroFetchQueue?.close(),
    dlFeatureRefreshWorker?.close(),
    dlFeatureRefreshQueue?.close(),
    dlRegimeUpdateWorker?.close(),
    dlRegimeUpdateQueue?.close(),
    ohlcvBackfillWorker?.close(),
    ohlcvBackfillQueue?.close(),
    confluenceComputeWorker?.close(),
    confluenceOutcomesWorker?.close(),
    confluenceComputeQueue?.close(),
    confluenceOutcomesQueue?.close(),
    Promise.resolve(confluenceFallbackTimer ? clearInterval(confluenceFallbackTimer) : undefined),
    agentDataScientistWorker?.close(),
    agentStrategistWorker?.close(),
    agentAuditorWorker?.close(),
    agentOptimizerWorker?.close(),
    agentMorningAlphaWorker?.close(),
    agentDataScientistQueue?.close(),
    agentStrategistQueue?.close(),
    agentAuditorQueue?.close(),
    agentOptimizerQueue?.close(),
    agentMorningAlphaQueue?.close(),
    unifiedRankerWorker?.close(),
    unifiedRankerQueue?.close(),
    liveScreenerCollectWorker?.close(),
    liveScreenerCollectQueue?.close(),
    trendlyneChecklistCycleWorker?.close(),
    trendlyneChecklistCycleQueue?.close(),
    Promise.resolve(liveScreenerFallbackTimer ? clearInterval(liveScreenerFallbackTimer) : undefined),
  ]);
}

// ─── Enqueue AI-signals for an array of stocks ───────────────────────────────

export interface EnqueueResult {
  queued: number;
  skipped: number;
  queueAvailable: boolean;
}

export async function enqueueAISignals(
  stocks: { symbol: string; stockData: Record<string, unknown> }[],
): Promise<EnqueueResult> {
  if (!aiSignalsQueue) {
    return { queued: 0, skipped: stocks.length, queueAvailable: false };
  }

  // Deduplicate: skip symbols that already have an active/waiting job today
  const waiting  = await aiSignalsQueue.getWaiting();
  const active   = await aiSignalsQueue.getActive();
  const existing = new Set([...waiting, ...active].map(j => j.data?.symbol as string));

  const toAdd = stocks.filter(s => !existing.has(s.symbol));

  if (toAdd.length > 0) {
    await aiSignalsQueue.addBulk(
      toAdd.map(s => ({
        name: 'analyze-stock',
        data: s,
        opts: {
          jobId: `signal-${s.symbol}-${new Date().toDateString()}`,
          removeOnComplete: 100,
          removeOnFail: 20,
          attempts: 2,
          backoff: { type: 'exponential' as const, delay: 5_000 },
        },
      })),
    );
  }

  return {
    queued:         toAdd.length,
    skipped:        stocks.length - toAdd.length,
    queueAvailable: true,
  };
}

export interface WalkForwardOptimizeParams {
  start: string; end: string; mode?: 'rolling' | 'anchored';
  n_folds?: number; is_days?: number; oos_days?: number; step_days?: number;
  optimize?: boolean; objective?: 'sharpe' | 'sortino';
  min_score?: number; horizon?: number; max_pos?: number; capital?: number; name?: string;
}

export async function enqueueWalkForwardOptimize(
  params: WalkForwardOptimizeParams,
): Promise<{ jobId: string }> {
  if (!walkForwardOptimizeQueue) {
    throw new Error('Walk-forward-optimize queue unavailable (Redis not connected)');
  }
  const job = await walkForwardOptimizeQueue.add('walk-forward-optimize', params, {
    removeOnComplete: 10,
    removeOnFail: 10,
  });
  return { jobId: job.id! };
}

export async function getWalkForwardOptimizeJobStatus(jobId: string): Promise<{
  state: string;
  result: any | null;
  failedReason: string | null;
}> {
  if (!walkForwardOptimizeQueue) {
    throw new Error('Walk-forward-optimize queue unavailable (Redis not connected)');
  }
  const job = await walkForwardOptimizeQueue.getJob(jobId);
  if (!job) {
    return { state: 'not_found', result: null, failedReason: null };
  }
  const state = await job.getState();
  return {
    state,
    result: state === 'completed' ? job.returnvalue : null,
    failedReason: job.failedReason ?? null,
  };
}

export async function enqueueFactorBacktest(
  params: FactorBacktestParams,
): Promise<{ jobId: string }> {
  if (!factorBacktestQueue) {
    throw new Error('Factor-backtest queue unavailable (Redis not connected)');
  }
  const counts = await factorBacktestQueue.getJobCounts('waiting', 'active', 'delayed');
  if ((counts.waiting ?? 0) + (counts.active ?? 0) + (counts.delayed ?? 0) > 0) {
    throw new Error('A factor backtest is already queued or running; wait for it to finish.');
  }

  const job = await factorBacktestQueue.add('factor-backtest', params, {
    removeOnComplete: 10,
    removeOnFail: 10,
  });
  if (!job.id) throw new Error('BullMQ did not assign a factor-backtest job ID');
  return { jobId: job.id };
}

export async function getFactorBacktestJobStatus(jobId: string): Promise<{
  state: string;
  factor: FactorBacktestFactor | null;
  result: FactorBacktestRunResult | null;
  failedReason: string | null;
}> {
  if (!factorBacktestQueue) {
    throw new Error('Factor-backtest queue unavailable (Redis not connected)');
  }
  const job = await factorBacktestQueue.getJob(jobId);
  if (!job) return { state: 'not_found', factor: null, result: null, failedReason: null };
  const state = await job.getState();
  return {
    state,
    factor: job.data.factor,
    result: state === 'completed' ? job.returnvalue : null,
    failedReason: job.failedReason ?? null,
  };
}

// ─── Queue stats ──────────────────────────────────────────────────────────────

export interface QueueStats {
  waiting:  number;
  active:   number;
  completed: number;
  failed:   number;
  total:    number;
  available: boolean;
}

export async function getAIQueueStats(): Promise<QueueStats> {
  if (!aiSignalsQueue) {
    return { waiting: 0, active: 0, completed: 0, failed: 0, total: 0, available: false };
  }
  const counts = await aiSignalsQueue.getJobCounts(
    'waiting', 'active', 'completed', 'failed',
  );
  const waiting   = counts.waiting   ?? 0;
  const active    = counts.active    ?? 0;
  const completed = counts.completed ?? 0;
  const failed    = counts.failed    ?? 0;
  return {
    waiting,
    active,
    completed,
    failed,
    total:    waiting + active + completed + failed,
    available: true,
  };
}
