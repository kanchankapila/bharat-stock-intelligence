/**
 * Research-report and outcome-resolution jobs, migrated out of queues.ts's initQueues() as
 * the third slice of the queues.ts decomposition (see CLAUDE.md architecture review, Phase 3
 * — earlier slices: screeners.jobs.ts, agents.jobs.ts).
 *
 * resolveOutcomesResilient() lives here (not duplicated) even though queues.ts's own
 * processMlDailyOps() also calls it — that function stays in queues.ts (its StepTracker-driven
 * ~500-line body is out of scope for this slice), so queues.ts imports this helper back from
 * here rather than the reverse, keeping the dependency graph one-directional
 * (queues.ts -> jobs/*.jobs.ts, never back).
 *
 * Queue/worker instances are still exported from queues.ts under their original names
 * (researchPremarketQueue, outcomeResolverQueue, ...) — research.router.ts imports
 * researchPremarketQueue/researchPostcloseQueue directly (statically), and
 * monitor.router.ts's queue-health dashboard reaches into all three — so this module only
 * owns the *registration logic*.
 */
import { Job } from 'bullmq';
import { runPython } from '../pythonRunner';
import { pythonApi } from '../pythonApi';
import { updateMonitorState } from '../monitoringService';
import { registerRepeatableJob } from './registerJob';
import { retryOnConnectionError } from '../localServiceRetry';
import log from '../logger';
import { shouldSkipOnTradingHoliday } from '../marketStatusService';
import { StepTracker } from '../jobSteps';
import { withTrendlyneSlot } from '../trendlyneGate';
import { CRON } from '../jobSchedules';

export const QUEUE_RESEARCH_PREMARKET = 'research-premarket';
export const QUEUE_RESEARCH_POSTCLOSE = 'research-postclose';
export const QUEUE_OUTCOME_RESOLVER   = 'outcome-resolver';
export const QUEUE_ONTOLOGY_REFRESH   = 'ontology-refresh';
export const QUEUE_STUCK_SIGNAL_RESOLVER = 'stuck-signal-resolver';
export const QUEUE_EQUISENSE_SYNC = 'equisense-sync';
export const QUEUE_TL_SECTOR_MAP = 'tl-sector-map';
export const QUEUE_NSE_SHAREHOLDING = 'nse-shareholding-master';
export const QUEUE_CMOTS_QUARTERLY = 'cmots-quarterly';

/**
 * Resolve outcomes at the given horizon. Prefer the in-process ml-api HTTP call (:8000),
 * but if it is unreachable fall back to spawning outcome_resolver.py directly — the
 * resolver is self-contained (connects straight to Postgres via db_compat), so resolution
 * must NOT silently no-op just because ml-api happens to be down.
 *
 * THROWS when the fallback fails too (2026-09-04). It used to .catch(console.error) there, which
 * meant "ml-api is down AND the fallback is broken" — i.e. nothing resolved this horizon at all —
 * returned normally and left every caller reporting success. Both callers already handle a throw:
 * queues.ts's processMlDailyOps wraps these in T.run/T.fail, and processOutcomeResolver below now
 * does too, so raising here surfaces the failure without aborting the sibling horizons.
 */
export async function resolveOutcomesResilient(horizon: number): Promise<void> {
  try {
    await pythonApi.resolveOutcomes(horizon);
  } catch (e) {
    // A client timeout leaves the server-side run going; a fallback would be a second resolver
    // on the same rows (AF-20260930-29). Only an unreachable/erroring ml-api gets the fallback.
    if ((e as { code?: string }).code === 'ECONNABORTED') {
      throw new Error(`resolve-outcomes(${horizon}) timed out client-side; still running in ml-api, not duplicated`);
    }
    console.warn(`[API] resolve-outcomes(${horizon}) failed, falling back to runPython:`, (e as Error).message);
    await runPython('outcome_resolver.py', ['--horizon', String(horizon)], 180_000);
  }
}

async function processResearchPremarket(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  const { generateDailyReport } = await import('../researchEngine');
  const today = new Date().toISOString().split('T')[0];
  await generateDailyReport(today, 'PRE_MARKET');
  return { success: true };
}

async function processResearchPostclose(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  const { generateDailyReport } = await import('../researchEngine');
  const today = new Date().toISOString().split('T')[0];
  await generateDailyReport(today, 'POST_CLOSE');
  return { success: true };
}

async function processOutcomeResolver(job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[]; monitorAlreadyRecorded?: boolean }> {
  // 2026-08-06: skip the standalone 07:30 IST trigger on a trading holiday -- closed-day-early-
  // batch already dispatches a 'closed-day-early'-named run at ~07:10 IST that morning.
  if (await shouldSkipOnTradingHoliday(job)) {
    console.log('[QUEUE] outcome-resolver skipped — trading holiday (closed-day-early-batch already ran this morning)');
    return { success: true, skipped: true };
  }
  // Every step below is best-effort but no longer silent: two of them used to end in
  // .catch(console.warn/error), and the three resolveOutcomesResilient() calls swallowed their
  // own fallback failure internally, so this job reported success even when nothing resolved.
  const T = new StepTracker('outcome-resolver');
  // Flag bad-print OHLCV bars first so outcome labels skip them (ohlcv_quality.is_suspect).
  await runPython('ohlcv_quality.py', ['--no-ingest'], 180_000)
    .catch(e => T.fail('ohlcv_quality', e));

  // 5d/15d are real registered monitor ids (jobRegistry.ts, monitorScripts.ts) fed by BOTH this
  // job and ml-daily-ops, so T.run writes their true per-horizon state -- exactly as
  // queues.ts's processMlDailyOps already does. 1d has no monitor id of its own, so it stays
  // quiet and surfaces only through this job's verdict (same as queues.ts:1111).
  await T.runQuiet('outcome-resolver-1d', () => resolveOutcomesResilient(1));
  await T.run('outcome-resolver-5d', () => resolveOutcomesResilient(5));
  await T.run('outcome-resolver-15d', () => resolveOutcomesResilient(15));

  // Now a windowed batch-resolve (was per-row N+1, routinely blew the old 180s
  // timeout on any real backlog) — give it real headroom.
  await runPython('live_screener_resolver.py', [], 20 * 60_000)
    .catch(err => T.fail('live_screener_resolver', err));

  // Grades market_decision_event (the ranker's decision contracts) into market_decision_outcome.
  // Had no caller until 2026-09-30. ~2k decisions/day x 3 horizons; a first live run took <1 min.
  await runPython('decision_outcome_resolver.py', [], 10 * 60_000)
    .catch(err => T.fail('decision_outcome_resolver', err));

  const verdict = T.finish();
  return { success: verdict.ok, failedSteps: verdict.failedSteps,
    monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
}

export const QUEUE_CHATBOT_REINGEST = 'chatbot-reingest';

/**
 * Re-embeds the chatbot's ChromaDB index from Postgres.
 *
 * app.py's POST /ingest has carried the docstring "called by nightly BullMQ job" since it was
 * written, and NO SUCH JOB EXISTED -- grepping every .ts in src/server for the endpoint, the
 * word ingest, or port 8001 found only the frontend's StockChatbot.tsx talking to the service
 * directly. app.py's startup path only ingests when the chroma_store directory is EMPTY, so
 * the index was written exactly once and then frozen.
 *
 * Measured 2026-08-16, every embedding in the store was created 2026-06-20 -- ~8 weeks stale:
 *
 *   collection               indexed   live table rows   newest embedding
 *   news_articles              1,000            55,230   2026-06-20
 *   screener_descriptions      1,521             2,539   2026-06-20
 *   stock_profiles             2,366             2,366   2026-06-20
 *
 * The news collection is the worst of the three: a RAG index whose entire value is recency,
 * holding 1.8% of the articles and nothing newer than June. Nothing was broken in a way any
 * monitor could see -- the store is populated, the service answers, the tests pass.
 *
 * run_full_ingest upserts per collection (see ingest.py's news_articles note), so this is an
 * incremental refresh, not a full re-embed every night.
 */
const CHATBOT_BASE =
  process.env.CHATBOT_URL ?? `http://127.0.0.1:${process.env.CHATBOT_PORT ?? 8001}`;

/** pm2's status for the chatbot app, or null when pm2 cannot be read. */
async function chatbotPm2Status(): Promise<string | null> {
  try {
    const pm2 = (await import('pm2')).default;
    return await new Promise<string | null>((resolve) => {
      pm2.connect((err) => {
        if (err) return resolve(null);
        pm2.describe('chatbot', (e, list) => {
          pm2.disconnect();
          resolve(e ? null : (list?.[0]?.pm2_env?.status ?? null));
        });
      });
    });
  } catch {
    return null;
  }
}

export async function processChatbotReingest(_job: Job) {
  // `pm2 stop chatbot` (to free memory) is a decision, not an outage: skip rather than fail every
  // night. Only the explicit 'stopped' status skips; crashed/errored/unreadable still throws below.
  if (await chatbotPm2Status() === 'stopped') {
    log.info('[QUEUE] chatbot-reingest skipped — chatbot is stopped in pm2');
    return { skipped: true, reason: 'chatbot stopped in pm2' };
  }
  const res = await retryOnConnectionError(
    () => fetch(`${CHATBOT_BASE}/ingest`, { method: 'POST' }), { label: 'chatbot /ingest' });
  if (!res.ok) {
    // Thrown, not logged-and-swallowed: a chatbot that is down must surface as a failed job
    // rather than a silent success, which is how this went unnoticed for eight weeks.
    throw new Error(`chatbot /ingest returned ${res.status}: ${await res.text()}`);
  }
  const body = await res.json();
  console.log('[QUEUE] chatbot-reingest done', body);
  return body;
}

export async function registerOperationsJobs(connection: any) {
  const chatbotReingest = await registerRepeatableJob({
    connection,
    queueName: QUEUE_CHATBOT_REINGEST,
    jobName: 'chatbot-reingest-daily',
    // 20:00 UTC / 01:30 IST — after stock-scoring (17:00 UTC) and ml-daily-ops have written the
    // day's scores, so the embedded stock profiles carry that day's numbers rather than
    // yesterday's. Every day, not 1-5: news_articles accrues on weekends too.
    repeat: { pattern: CRON['chatbot-reingest'] },
    jobId: 'chatbot-reingest-repeatable',
    removeOnComplete: { age: 86400 },
    removeOnFail: { age: 604800 },
    attempts: 2,
    backoff: { type: 'exponential', delay: 30_000 },
    processor: processChatbotReingest,
    monitorName: 'chatbot-reingest',
    concurrency: 1,
    // Embedding thousands of documents on CPU is slow; well above the observed full-ingest time.
    lockDuration: 30 * 60 * 1000,
  });

  const researchPremarket = await registerRepeatableJob({
    connection,
    queueName: QUEUE_RESEARCH_PREMARKET,
    jobName: 'research-premarket-daily',
    repeat: { pattern: CRON['research-premarket'] },
    jobId: 'research-premarket-repeatable',
    removeOnComplete: { age: 86400 },
    removeOnFail: { age: 604800 },
    attempts: 2,
    backoff: { type: 'exponential', delay: 5000 },
    processor: processResearchPremarket,
    monitorName: 'research-premarket',
    concurrency: 1,
    lockDuration: 15 * 60 * 1000,
    // Preserves the original '[QUEUE] research-premarket done' text (the standard helper logs
    // '... completed' instead) as an additional line rather than changing established log text.
    onCompleted: () => console.log('[QUEUE] research-premarket done'),
  });

  const researchPostclose = await registerRepeatableJob({
    connection,
    queueName: QUEUE_RESEARCH_POSTCLOSE,
    jobName: 'research-postclose-daily',
    repeat: { pattern: CRON['research-postclose'] },
    jobId: 'research-postclose-repeatable',
    removeOnComplete: { age: 86400 },
    removeOnFail: { age: 604800 },
    attempts: 2,
    backoff: { type: 'exponential', delay: 5000 },
    processor: processResearchPostclose,
    monitorName: 'research-postclose',
    concurrency: 1,
    lockDuration: 15 * 60 * 1000,
    onCompleted: () => console.log('[QUEUE] research-postclose done'),
  });

  const outcomeResolver = await registerRepeatableJob({
    connection,
    queueName: QUEUE_OUTCOME_RESOLVER,
    jobName: 'outcome-resolver-daily',
    // 07:30 IST (was 09:30, AF-20261119-18): pre-market. At 09:30 its ~30 min of resolvers held
    // slots in the 5-process Python pool through the opening range, when the 15-min intraday
    // pipeline needs them, and the session's first 15m bars were already in intraday_ohlcv.
    // Every input it grades (yesterday's EOD bars) has landed by the night before, and 07:30
    // puts fresh outcomes in front of the 08:20 morning brief.
    repeat: { pattern: CRON['outcome-resolver'] },
    jobId: 'outcome-resolver-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processOutcomeResolver,
    monitorName: 'outcome-resolver',
    concurrency: 1,
    // processOutcomeResolver's worst case: 180s (ohlcv_quality) + 3x resolveOutcomesResilient
    // (each up to 180s fallback, on top of its own pythonApi call) + 1200s
    // (live_screener_resolver) -- comfortably over 30 min, well past the previous 10-min
    // lockDuration that caused "job stalled" failures (2026-07-04).
    lockDuration: 45 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
    // outcome-resolver-5d/-15d are written by processOutcomeResolver's own StepTracker now, per
    // horizon and per outcome (2026-09-04). They used to be stamped HERE, blanket 'success' on
    // any completion -- so a run where resolveOutcomesResilient(5) failed outright still marked
    // outcome-resolver-5d green, the same false-healthy shape as the skip-as-success class.
    //
    // 'performance-tracker' was stamped here too and is now dropped entirely: this job never
    // runs performance_tracker.py (only ml-daily-ops does, queues.ts:1130), so both the success
    // AND failure stamps were reporting on work that happens in a different job. The test suite
    // already encodes that -- monitorScriptsGraceMinutesConsistency's `driving` map lists
    // ml-daily-ops as performance-tracker's sole source.
    onFailed: (err: any) => {
      updateMonitorState('outcome-resolver-5d', 'failed', err.message);
      updateMonitorState('outcome-resolver-15d', 'failed', err.message);
    },
  });

  // The semantic identity/contract layer (market_issuer .. market_graph_edge, kg_*,
  // market_data_contract, semantic_feature_definition) had writers but no schedule, so its nine
  // freshness checks sat on "not materialized yet" every day since 2026-09-25. ~2 min, DB only.
  const ontologyRefresh = await registerRepeatableJob({
    connection,
    queueName: QUEUE_ONTOLOGY_REFRESH,
    jobName: 'ontology-refresh-daily',
    // 21:50 UTC / 03:20 IST — nse_stocks (the identity master) has settled; 21:30 is data-quality-daily.
    repeat: { pattern: CRON['ontology-refresh'] },
    jobId: 'ontology-refresh-repeatable',
    removeOnComplete: { age: 86400 },
    removeOnFail: { age: 604800 },
    attempts: 2,
    backoff: { type: 'exponential', delay: 60_000 },
    processor: async () => {
      await runPython('ontology_refresh.py', [], 20 * 60_000);
      return { success: true };
    },
    monitorName: 'ontology-refresh',
    concurrency: 1,
    lockDuration: 25 * 60 * 1000,
  });

  // Close published unified_signals by first target/stop touch or the source's expiry window
  // (AF-20261001-37). The job keeps its original identity for schedule/heartbeat continuity;
  // signal_lifecycle.py handles both path-based exits and time-based expiry. The older
  // resolve_stuck_unified_signals.py repair script is a one-off backfill, not the live lifecycle.
  //
  // 11:25 UTC = 16:55 IST on the same trading day: intraday signals must be squared off after
  // the 15:30 close, not left ACTIVE until 02:00 the next morning, and at the official closes that
  // ohlcv-official-close stores at 16:40 (AF-20261228-09; it ran at 16:30). This is before ml-daily-ops
  // (13:20 UTC) and confluence-outcomes (15:40 UTC), so it still does not compete with their
  // outcome grading work on the same tables.
  // --max-age-days 90 (the script's own default) keeps the LATERAL scan off the ~26k historical
  // rows that are legitimately still open; the pre-existing backlog was cleared once by hand.
  const stuckSignalResolver = await registerRepeatableJob({
    connection,
    queueName: QUEUE_STUCK_SIGNAL_RESOLVER,
    jobName: 'stuck-signal-resolver',
    repeat: { pattern: CRON['stuck-signal-resolver'] },
    jobId: 'stuck-signal-resolver',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: async () => {
      await runPython('signal_lifecycle.py', [], 30 * 60_000);
      return { success: true };
    },
    monitorName: 'stuck-signal-resolver',
    concurrency: 1,
    lockDuration: 45 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
  });

  // Equisense results / filings / concall readings (equisense_fetcher.py, owner-approved 2026-12-12; the
  // routes are outside the vendor's robots.txt allow-list, so the fetcher is single-threaded and paced).
  // 12:45 UTC = 18:15 IST daily including weekends (filings and results land on Saturdays): after the
  // exchange filings of the day and before ml-daily-ops (13:20 UTC). Incremental runs stop at the first
  // page already stored (~15 requests); the 20 min budget covers a results-season day at the page caps.
  const equisenseSync = await registerRepeatableJob({
    connection,
    queueName: QUEUE_EQUISENSE_SYNC,
    jobName: 'equisense-sync',
    repeat: { pattern: CRON['equisense-sync'] },
    jobId: 'equisense-sync',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: async () => {
      await runPython('equisense_fetcher.py', [], 20 * 60_000);
      return { success: true };
    },
    monitorName: 'equisense-sync',
    concurrency: 1,
    lockDuration: 30 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
  });

  // NSE shareholding master (AF-20261211-06). SEBI LODR Reg. 31 gives a listed company 21 days after
  // quarter end to file, so the full refresh belongs right after 21 Jan/Apr/Jul/Oct, not every week.
  // 19:30 UTC on the 21st = 01:00 IST on the 22nd: the deadline day is over, NSE is closed, and the
  // 00:18 screener-performance tail has finished. It repeats daily through the 28th (IST) because
  // `--if-due` only asks symbols not fetched since the deadline: day 1 does the ~33 min full crawl
  // (1,541 symbols at 1.5 s spacing), a budget-cut or host-down run resumes the next night, and
  // every later night is a no-op of a few seconds. Ceiling: a company that files after its first
  // fetch is picked up at the next quarter's refresh, or by hand with `--refresh --symbol X`.
  const nseShareholding = await registerRepeatableJob({
    connection,
    queueName: QUEUE_NSE_SHAREHOLDING,
    jobName: 'nse-shareholding-master',
    repeat: { pattern: CRON['nse-shareholding-master'] },
    jobId: 'nse-shareholding-master',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: async () => {
      await runPython('nse_shareholding_master_fetcher.py', ['--if-due', '--max-requests', '2500'], 75 * 60_000);
      return { success: true };
    },
    monitorName: 'nse-shareholding-master',
    concurrency: 1,
    lockDuration: 90 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
  });

  // Trendlyne sector / industry / index map (tl_sector_map_fetcher.py, AF-20261212-10). 11:45 UTC = 17:15 IST on
  // trading days: Trendlyne's end-of-day figures (vendor timestamp 15:31 IST) are final, and it is clear of the
  // 18:50 IST ml-daily-ops chain. Anonymous, sequential, 3 s apart: 5 overall calls plus a stalest-first slice of at
  // most 25 member lists (the WAF allowance is a request COUNT shared with the other Trendlyne jobs), so 156 lists
  // converge within a week. snapshot_date comes from the vendor's own timestamp, so a holiday run rewrites the last
  // session's row instead of adding a day.
  const tlSectorMap = await registerRepeatableJob({
    connection,
    queueName: QUEUE_TL_SECTOR_MAP,
    jobName: 'tl-sector-map',
    repeat: { pattern: CRON['tl-sector-map'] },
    jobId: 'tl-sector-map',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: async () => {
      await withTrendlyneSlot(() => runPython('tl_sector_map_fetcher.py', [], 15 * 60_000));
      return { success: true };
    },
    monitorName: 'tl-sector-map',
    concurrency: 1,
    lockDuration: 20 * 60 * 1000,
    lockRenewTime: 5 * 60 * 1000,
  });

  // CMOTS / EquityPandit quarterly results (cmots_quarterly_fetcher.py, owner approved 2026-12-22). Wednesday
  // 12:00 UTC = 17:30 IST: after the session and the heavy morning work, finished before ml-daily-ops (18:50 IST).
  // Weekly is enough: a company reports once a quarter and a restatement shows up in the 8 refreshed quarters.
  // The script is resumable and stalest-first (cmots_fetch_state), single-threaded at 1.5 s, and stops itself after
  // its own 70 min budget, so a budget stop resumes next week instead of failing. Measured 2026-12-22: ~950 core
  // names x one request each = about 30 min once the first 44-quarter pass is done; the 80 min runPython budget is
  // headroom over the script's own 70 min stop.
  const cmotsQuarterly = await registerRepeatableJob({
    connection,
    queueName: QUEUE_CMOTS_QUARTERLY,
    jobName: 'cmots-quarterly',
    repeat: { pattern: CRON['cmots-quarterly'] },
    jobId: 'cmots-quarterly',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: async () => {
      await runPython('cmots_quarterly_fetcher.py', [], 80 * 60_000);
      return { success: true };
    },
    monitorName: 'cmots-quarterly',
    concurrency: 1,
    lockDuration: 90 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
  });

  return { researchPremarket, researchPostclose, outcomeResolver, chatbotReingest, ontologyRefresh, stuckSignalResolver, equisenseSync, nseShareholding, tlSectorMap, cmotsQuarterly };
}
