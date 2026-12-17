/**
 * Miscellaneous sync jobs (screener-performance, company-profiles-sync, tickertape-scorecard,
 * nse-sync), migrated out of queues.ts's initQueues() across the fourth and fifth slices of the
 * queues.ts decomposition (see CLAUDE.md architecture review, Phase 3 — earlier slices:
 * screeners.jobs.ts, agents.jobs.ts, operations.jobs.ts).
 *
 * screener-performance/company-profiles-sync/tickertape-scorecard use updateMonitorState()
 * (monitoringService.ts, MONITOR_SCRIPTS-driven DB-freshness checks) rather than
 * recordHeartbeat() (jobHeartbeat.ts, JOB_REGISTRY-driven lateness checks) — a genuinely
 * different mechanism, which is what motivated adding registerRepeatableJob()'s configurable
 * monitorFn rather than hardcoding recordHeartbeat. nse-sync uses the default recordHeartbeat.
 *
 * Queue/worker instances are still exported from queues.ts under their original names
 * (screenerPerfQueue, companyProfilesSyncQueue, tickertapeScorecardQueue,
 * nseScreenerSyncQueue) — this module only owns the registration logic.
 */
import { Job } from 'bullmq';
import { runPython } from '../pythonRunner';
import { withTrendlyneSlot } from '../trendlyneGate';
import { updateMonitorState } from '../monitoringService';
import { registerRepeatableJob } from './registerJob';
import { shouldSkipOnTradingHoliday } from '../marketStatusService';
import { StepTracker } from '../jobSteps';

export const QUEUE_SCREENER_PERFORMANCE = 'screener-performance';
export const QUEUE_COMPANY_PROFILES_SYNC = 'company-profiles-sync';
export const QUEUE_TICKERTAPE_SCORECARD = 'tickertape-scorecard';
export const QUEUE_NSE_SYNC = 'nse-sync';
export const QUEUE_CORPORATE_ACTIONS_INGEST = 'corporate-actions-ingest';
export const QUEUE_INDEX_MEMBERSHIP = 'index-membership';
export const QUEUE_ANALYST_ESTIMATES_SYNC = 'analyst-estimates-sync';

async function processAnalystEstimatesSync(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  // Upgraded to high-speed hybrid engine (~2.5 min across whole 2,300+ universe)
  // No .catch here on purpose: this job IS this one step, so swallowing the failure and
  // returning success:true made a dead fetcher indistinguishable from a healthy one. Letting it
  // throw marks the BullMQ job failed and stamps the heartbeat 'failed' via registerJob.ts's
  // 'failed' handler. (Multi-step jobs use StepTracker instead — one bad step must not abort
  // the siblings there; here there are no siblings to protect.)
  await runPython('analyst_estimates_snapshot.py', [], 8 * 60_000);
  return { success: true };
}


async function processCorporateActionsIngest(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  // corporate_actions.ratio fix (2026-08-07, dead-column sweep): ohlcv_quality.py's
  // ingest_corporate_actions() genuinely writes real split ratios from yfinance's own
  // .splits data (live-verified: HDFCBANK 2025 1:2, WIPRO 2024 1:2, RELIANCE 2024 1:2 --
  // all real, publicly known splits), but BOTH existing scheduled calls to ohlcv_quality.py
  // (queues.ts, operations.jobs.ts) pass --no-ingest, correctly, since ingest_corporate_actions
  // does a per-symbol yfinance network call and would make the daily bad-bar-flagging run far
  // too slow. Nobody had ever scheduled a SEPARATE run WITH ingest enabled, so
  // corporate_actions.ratio was 0/389 rows populated (confirmed live) despite the writer
  // being real and correct. Measured 1.76s/symbol on a live 10-symbol sample (17.6s total) --
  // extrapolated ~70min for the ~2,366-symbol universe; budget below is a generous multiple
  // of that estimate (not yet confirmed against a real full-universe run), matching this
  // codebase's convention of erring wide rather than under-budgeting an unmeasured full run.
  // Single-step job: a .catch here reported success:true while the only thing this job does
  // had failed. Let it throw so BullMQ marks the run failed and the heartbeat says so.
  await runPython('ohlcv_quality.py', [], 150 * 60_000);
  return { success: true };
}

// AF-20261121-02: the intraday live-screener model has shown no live edge (deployed AUC 0.378) and
// the pre-registered 2026-12-17 study found no holdout directional value in its filters, while the
// nightly retrain cost up to 30 min and timed out twice in ten days. Train on the Friday chain only
// (a run past midnight reads Saturday IST); --score keeps running every 15 minutes.
export function isLiveScreenerTrainDay(now: Date = new Date()): boolean {
  const day = now.toLocaleDateString('en-US', { timeZone: 'Asia/Kolkata', weekday: 'short' });
  return day === 'Fri' || day === 'Sat';
}

async function processScreenerPerf(job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[]; monitorAlreadyRecorded?: boolean } | void> {
  // 2026-08-07: skip entirely on a trading holiday -- every phase here (discovery/enrichment,
  // Bayesian tier scoring, PIT snapshot, live-screener train/backtest) re-derives from
  // screener_appearances/signal_outcomes/stock_ohlcv, none of which gained a new row on a day
  // the exchange never opened. Same reasoning as processStockScoring/processQuantScoring.
  if (await shouldSkipOnTradingHoliday(job)) {
    console.log('[QUEUE] screener-performance skipped — trading holiday, nothing new to re-derive');
    return { success: true, skipped: true };
  }
  // Every step below reports through T (2026-09-04). It used to wrap only step 8b
  // (ml-promotion-gate-review, 2026-08-19) while the other ten ended in a bare
  // .catch(console.warn) -- so this whole function never threw and never reported a failure,
  // and a step that stopped writing entirely still left the job green. Named to match this
  // job's own monitorName ('screener-performance') so finish()'s job-level write agrees with
  // (not duplicates) the one registerJob.ts's completed handler writes from the returned verdict.
  //
  // T.fail() (not T.run) for the .catch sites so the surrounding await/void shape is untouched;
  // both are quiet — see jobSteps.ts's runQuiet docstring for why per-step heartbeats are wrong
  // here. Step 3 gets T.run because it had NO .catch at all: a failure there aborted the seven
  // steps after it, which is the opposite failure mode but the same silent outcome.
  const T = new StepTracker('screener-performance');
  // 1. Sync newly discovered Trendlyne screener PKs. "known" mode only re-fetches PKs
  // missing from the DB, but with ~612 known PKs and a 0.4s rate limit that can still
  // run 20+ minutes in practice — the old 10-min timeout routinely SIGTERM'd it mid-run
  // (execFile kills before any stderr flushes, logged as an opaque "Command failed").
  await withTrendlyneSlot(() => runPython('trendlyne_screener_discovery.py', [], 30 * 60_000))
    .catch(e => T.fail('trendlyne_screener_discovery', e));

  // 2. Bulk-enrich signal_keywords + screener_url; INSERT 858 missing catalog entries; fix sector_theme bias
  await runPython('screener_catalog_enricher.py', [], 5 * 60_000)
    .catch(e => T.fail('screener_catalog_enricher', e));

  // 2b. Backfill OHLCV for any symbols that appeared in screeners but are missing from stock_ohlcv
  await runPython('screener_ohlcv_backfill.py', [], 20 * 60_000)
    .catch(e => T.fail('screener_ohlcv_backfill', e));

  // 3. Compute performance metrics for all screeners (K_PRIOR adaptive; phase_e updates confidence)
  // 45 min: this routinely outlives the old 15-min budget now that screener_appearances has
  // months of history (12 of its last 14 runs were timeout-killed with an empty "Command failed").
  await T.run('screener-performance-compute', () => runPython('screener_performance.py', [], 45 * 60_000));

  // 4. Stamp per-stock screener ML features into technical_signals
  // 45 min (was 30, 2026-10-01). The 30-min budget was itself a measured raise (AF-20260917-21,
  // off a 15-16 min measurement) and has since been outgrown the same way: the 09-30 run was
  // killed at EXACTLY 1,800,000 ms -- its own cap, not a hang, since a sibling invocation of the
  // same script completed 73 min earlier in that same window (22:41 IST vs the 23:54 kill) on an
  // identical 3,556-symbol input. The per-symbol feature loop also grows with the appearance
  // table, which is now ~12M rows, so this is recurring-bugs.md's "budget sized once against the
  // work as it was, never revisited as the work grew" rather than a one-off. 45 min is the
  // measured 15-16 min baseline plus the 30-min contention headroom the killed run proves it
  // needs on a loaded evening. NOT taken from the kill itself: the cap is a lower bound on the
  // real runtime, so the raise is deliberately larger than "just above 30".
  // Chain sum 258 -> 273 min, so the Worker lockDuration below moves 270 -> 290 to keep the
  // lock-exceeds-the-sum-of-step-budgets invariant (AF-20260912-16) intact.
  await runPython('screener_features_fetcher.py', [], 45 * 60_000)
    .catch(e => T.fail('screener_features_fetcher', e));

  // 5. Aggregate sector screener rotation signals
  // 10 min (AF-20260917-21, measured): the 120s budget killed the run at exactly 2:00 with
  // "execution completed" racing the timeout in the same second (09-16 22:44:34 IST,
  // 09-17 22:50:01 IST) — the work needs just over 2 min and any heavy evening pushes it
  // past the line. 10 min matches the headroom the neighbouring steps carry.
  await runPython('screener_sector_rotation.py', [], 10 * 60_000)
    .catch(e => T.fail('screener_sector_rotation', e));

  // 6. (screener_signal_generator.py intentionally not run - AF-20261001-18; see queues.ts)

  // 7. Resolve live screener outcomes (needs ohlcv data to be fresh first)
  await runPython('live_screener_resolver.py', [], 20 * 60_000)
    .catch(e => T.fail('live_screener_resolver', e));

  // 8. Recompute optimal filter combinations using the latest resolved outcomes. Trains both
  // the swing-horizon model and an isolated same-day intraday model in one run (see
  // live_screener_optimizer.py's optimize_combinations()).
  // 25 min (AF-20260917-21, measured): the 5-min budget killed this on 09-16 AND 09-17 at
  // exactly 300000ms right after "[LiveScreenerOptimizer] Starting optimization" -- peak
  // 8.5GB on its last completed pass (09-16 22:50 IST), so this is the heaviest step in the
  // chain and 5 min was never a real ceiling for it.
  await runPython('live_screener_optimizer.py', [], 25 * 60_000)
    .catch(e => T.fail('live_screener_optimizer', e));

  // 8b. Retrain the ML win-probability classifier on the same freshly-resolved outcomes.
  // Gated behind a held-out-AUC promotion check inside the script itself, so a worse
  // retrain never silently replaces a better live model.
  // AF-20260911-16. Budget raised 10 -> 30min from MEASURED runtimes, not a guess: the training
  // set grows daily and the last five runs read 3.0, 3.3, 7.9, 5.1 and 10.0min, the last of
  // which is the 10min cap itself (2026-09-10, "Timed out after 600000ms"). p95 was 9.6min --
  // i.e. the budget had no headroom left at all, which recurring-bugs.md records as the
  // repeated defect: a budget sized against the work as it was when the budget was set, then
  // never revisited as the work grew. A timeout here throws away work already done.
  // Weekly since 2026-12-17 (AF-20261121-02): see isLiveScreenerTrainDay. No row is stamped on the
  // other nights; the step is parent-managed in jobHeartbeat.ts, so the skip is not a false success.
  if (isLiveScreenerTrainDay()) {
    await T.run('live-screener-ml-train', () => runPython('live_screener_ml_ranker.py', ['--train'], 30 * 60_000));
  } else {
    console.log('[QUEUE] live-screener-ml-train skipped: weekly (Friday chain) since AF-20261121-02');
  }

  // 9. Auto-backtest top combinations so frontend cockpit always has fresh performance data
  // 10 -> 35 min (2026-10-02, measured). Its intraday sibling directly below was ALREADY raised
  // 10 -> 30 min on 2026-09-17 (AF-20260917-21) for precisely this reason, and this leg was left
  // behind on the old 10-min figure -- so the pair now disagreed by 3x with no measured basis.
  // Measured 2026-10-02 standalone on an otherwise-idle box: **1345.1s = 22.4 min** to complete
  // ("[AutoBacktest] Completed. Results available in backtesting_runs"), i.e. the 600000ms budget
  // killed it at **45% of its real runtime**, discarding a finished backtest. Live proof it is not
  // a slow outlier: the 10-01/10-02 chain logged "Timed out after 600000ms" on this leg and then
  // "execution completed" ~21 min later on the retry. The input grows daily (live_screener_
  // appearances/outcomes), so this is recurring-bugs.md's budget-sized-once-never-revisited class
  // for the THIRD time on this same chain. 35 min = the measured 22.4 min plus contention headroom
  // for an evening run; NOT sized to "just above 22", since a completed measurement is a floor
  // for a workload that only grows.
  await runPython('backtest_live_screener.py', ['--auto-backtest-top', '5'], 35 * 60_000)
    .catch(e => T.fail('backtest_live_screener', e));
  // 30 min (AF-20260917-21, measured): the 10-min budget killed this on 2026-09-17 at
  // exactly 600000ms; its swing sibling above kept passing, so only the intraday leg was
  // under-ceiling. Same measured-not-guessed rule as live_screener_ml_ranker's 10->30min
  // bump two steps above (AF-20260911-16).
  await runPython('backtest_live_screener.py', ['--auto-backtest-top', '5', '--intraday'], 30 * 60_000)
    .catch(e => T.fail('backtest_live_screener_intraday', e));

  await T.runQuiet('screener-classification', async () => {
    const { classifyAllScreeners } = await import('../screenerClassifier');
    await classifyAllScreeners();
  });

  const verdict = T.finish();
  return { success: verdict.ok, failedSteps: verdict.failedSteps,
    monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
}

async function processCompanyProfilesSync(_job: Job): Promise<{ success: boolean; skipped?: boolean; failedSteps?: string[] }> {
  const { syncAndAnalyzeCompanyProfiles } = await import('../companyProfileSyncService');
  // Was Promise<void>, which discarded the verdict entirely -- so even after
  // syncAndAnalyzeCompanyProfiles stopped hardcoding success:true, the job would still have
  // reported success on a total failure. Both halves are needed for the failure to surface.
  const verdict = await syncAndAnalyzeCompanyProfiles();
  // verdict.processed/failed were computed and logged to console but never left the process --
  // a real success:false run (e.g. 2026-09-09T15:30) landed in job_run_history with error=''.
  // registerRepeatableJob's completed handler builds its message from failedSteps, so surface
  // the counts there instead of just the boolean.
  return {
    success: verdict.success,
    failedSteps: verdict.success ? undefined : [`0/${verdict.processed + verdict.failed} profiles synced (${verdict.failed} failed)`],
  };
}

async function processTickertapeScorecard(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  // Single-step job: a .catch here reported success:true while the only thing this job does
  // had failed. Let it throw so BullMQ marks the run failed and the heartbeat says so.
  await runPython('tickertape_scorecard_fetcher.py', [], 60 * 60_000);
  return { success: true };
}

async function processIndexMembership(_job: Job): Promise<{ success: boolean; skipped?: boolean }> {
  // AF-20260828-21: index_membership_fetcher.py was only invoked from nse-sync-weekly
  // (Saturday), so its own date-guarded write (`date >= logical_write_floor()`, added
  // 2026-07-19 specifically to stop overwriting HISTORICAL rows with today's membership --
  // see that fetcher's own comment) only ever blessed the single trading day the job
  // happened to run on. Every technical_signals row created on the other 4-5 trading days
  // of the week defaulted is_nifty50/is_nifty100/is_nifty200/is_midcap150/is_smallcap250/
  // nifty_tier to the column's raw schema DEFAULT (0) -- indistinguishable from "confirmed
  // not a member" -- until the following Saturday. Root-caused this, not just re-scheduled
  // around it: NSE's own index-constituent CSVs (nsearchives.nseindia.com) are cheap (5
  // small static-file requests, no per-symbol iteration, no documented WAF/rate-limit
  // history unlike Trendlyne) and already 0/15 failures in job_heartbeat, so there was no
  // reliability reason to look for an alternate provider -- the fix is cadence, not source.
  // Kept as its own job (not folded into nse-sync-weekly, which stays weekly for its other,
  // genuinely-weekly-cadence steps) so this doesn't risk that job's existing budget/timeout.
  // Single-step job: a .catch here reported success:true while the only thing this job does
  // had failed. Let it throw so BullMQ marks the run failed and the heartbeat says so.
  // Budget raised 60s -> 180s (2026-09-05). Measured the SAME script twice on the same day:
  // 28.2s standalone (writing 108,109 rows) via the job sweep, but it blew the 60s budget and
  // was killed when run inside ml-daily-ops alongside other steps -- and had already been
  // killed identically in production on 2026-09-04. A budget calibrated against an idle box
  // has no headroom under the contention the job actually runs in. 180s is ~6x the measured
  // standalone cost, matching this file's sibling budgets.
  await runPython('index_membership_fetcher.py', [], 180_000);
  return { success: true };
}

async function processNSESync(_job: Job): Promise<{ success: boolean; stockCount: number; failedSteps?: string[]; monitorAlreadyRecorded?: boolean }> {
  console.log('[QUEUE] Starting NSE master data sync...');
  // Five backfill sub-steps below were each `(non-blocking)` .catch/try-catch handlers, so the
  // job returned success:true with every one of them dead. Non-blocking is right -- one bad
  // backfill must not abort the others -- but silent is not, so they report through T and
  // degrade the job verdict via registerJob.ts's success===false branch.
  const T = new StepTracker('nse-sync');
  try {
    const { syncNSEStocksToDatabase } = await import('../nseService');
    const result = await syncNSEStocksToDatabase();
    const stockCount = result.written;
    console.log(`[QUEUE] NSE sync completed, ${stockCount} stocks updated`);
    // The static seed supplies mappings/classifications; the exchange masters decide which
    // instruments are active equities. Run this before downstream universe consumers.
    await T.run('nse-equity-master', () => runPython('nse_equity_master_fetcher.py', [], 120_000));
    // AF-20261212-07: a name admitted ACTIVE here has no bar for the session the evening reconcile already
    // ran for, so the critical ohlcv-bhavcopy-coverage check read warn until the next evening (8 names on
    // 2026-12-12). Fill-only for the latest bhavcopy date: never corrects an existing row, no-op when the
    // file is not there.
    await T.run('reconcile-newly-admitted', () => runPython('reconcile_stock_ohlcv_from_bhavcopy.py', ['--overwrite=false'], 300_000));
    // Real sector/industry source (2026-08-05): backfill_sectors.py alone was a structural
    // no-op for ~95% of the universe -- its only source, confluence_signals.sector, is itself
    // populated from nse_stocks.sector (see confluenceEngine.ts's nseMap), so it can never
    // create a classification that didn't already exist in nse_stocks. Live production showed
    // 2,216/2,366 ACTIVE symbols stuck at sector='Unknown' despite this step running weekly for
    // as long as nse-sync-weekly has existed. backfill_sector_mc.py hits MoneyControl's
    // pricefeed (an independent, non-circular source, ~98% coverage) and is the one that
    // actually creates new classifications; measured ~9-10 min live against the full universe
    // (2328 mcsymbol-bearing stocks @ ~0.25s/req), hence the generous 900s budget below and the
    // lockDuration bump on this job. Runs BEFORE backfill_sectors.py so that step's propagation
    // into recommendation_log/unified_signals/signals picks up the freshest sector data, not a
    // stale/absent one. --enumerate re-fetches every mcsymbol-bearing stock each run (no
    // incremental mode in the script) -- acceptable at this job's weekly cadence, since sector
    // classification changes rarely and a full weekly refresh also self-heals any transient
    // per-symbol MC miss from the prior run.
    // Split into two steps 2026-09-12 (AF-20260912-16). Both phases used to share one 900s
    // budget, and the enumerate alone measures ~895s -- so when it ran long the kill landed on
    // the WRITE, which is the phase that actually lands data. Measured on the 09-12 07:45
    // failure: the cache file was complete (2,340 symbols, 2,174 with a sector) at 07:44:56 and
    // the process died at 07:45:00, four seconds later, having written nothing to the DB. The
    // whole 15 minutes of MoneyControl traffic was discarded for want of ten seconds.
    // enumerate_sectors() flushes mc_sector_cache.json every 200 symbols and again at the end,
    // and --write reads only that cache, so the write step now lands whatever the enumerate
    // managed even when the enumerate times out -- "parse what landed", not "parse nothing"
    // (recurring-bugs.md). Budgets are measured, not guessed: enumerate 1200s (~34% over the
    // 895s observed), write 120s (12x the 10s measured live on the full 2,340-symbol cache).
    await runPython('backfill_sector_mc.py', ['--enumerate'], 1_200_000)
      .catch(err => T.fail('backfill_sector_mc_enumerate', err));
    await runPython('backfill_sector_mc.py', ['--write', '--report-unmapped'], 120_000)
      .catch(err => T.fail('backfill_sector_mc_write', err));
    // Independent gap fallback: MC classified 2,313/2,353 active symbols on the 2026-10-10
    // audit; Yahoo classified 38 of the 41 rows that were still Unknown/missing in 25 seconds.
    // Run gap-only after MC, not --all, so normal weekly cost stays proportional to uncovered
    // symbols. backfill_sector_industry.py rejects a broad zero-result response rather than
    // silently treating a provider outage as a successful no-op.
    await runPython('backfill_sector_industry.py', [], 300_000)
      .catch(err => T.fail('backfill_sector_industry', err));
    // Backfill canonical nse_stocks.sector from already-resolved confluence data, then
    // propagate to historical signal tables. Keeps sector segmentation healthy over time.
    // Budget 120s -> 600s (2026-09-05). Killed at 120s inside nse-sync on 2026-09-05 (that
    // run reported '2 ok, 2 failed'), and this step is not a handful of API calls -- it
    // backfills nse_stocks.sector and then PROPAGATES it across historical signal tables,
    // i.e. bulk SQL over multi-million-row tables, several of which are compressed
    // hypertables where a wide UPDATE has to decompress. Its own sibling two lines above
    // (backfill_sector_mc.py, a ~9-10 min measured enumerate) already carries 900s; 120s
    // here was the outlier, not the norm.
    await runPython('backfill_sectors.py', [], 600_000)
      .catch(err => T.fail('backfill_sectors', err));
    // Provider-mapping backfill (2026-08-05): mcsymbol/tlid resolution -- npm run sync:mappings
    // was manual-only (a package.json script, never scheduled), so newly-added nse_stocks rows
    // (this same job's syncNSEStocksToDatabase() call, above, can insert brand-new symbols)
    // silently accumulated with no provider mapping forever. Live production had 544/2366
    // ACTIVE symbols missing mcsymbol or tlid before this was first run by hand. Imported
    // rather than shelled out to, matching how syncNSEStocksToDatabase itself is called above.
    await T.runQuiet('stock-mapping-sync', async () => {
      const { syncMappings } = await import('../../../scripts/syncAllStockMappings');
      const mapResult = await syncMappings();
      console.log(`[QUEUE] stock-mapping sync completed (updated ${mapResult.updatedCount}, `
        + `skipped ${mapResult.skippedCount}, failed ${mapResult.failedCount})`);
    });
    // Newly admitted listings have no MoneyControl code. After the stock-list sync, which writes
    // NULL over a code the static list leaves empty; only price-feed-confirmed codes are written.
    await T.run('mc-code-backfill', () => runPython('../../scripts/sync_mc_scid_map.py', ['--nse-only'], 180_000));
    // Reconcile every canonical/static source ticker against NSE's current equity master and
    // symbol-change archive only after both the NSE master and provider-ID sync have settled.
    // This is report-only: provider IDs are never inferred from a new NSE ticker.
    await T.run('ticker-mapping-audit', () => runPython('nse_symbol_mapping_audit.py', [], 180_000));
    // Index membership flags (Nifty50/100/200/Midcap150/Smallcap250) — passive ETF flow signal.
    await runPython('index_membership_fetcher.py', [], 180_000)
      .catch(err => T.fail('index_membership_fetcher', err));
    // nse_stocks.market_cap/pe_ratio/dividend_yield fallback backfill (2026-08-07, dead-column
    // sweep) — see backfillNseStocksFundamentalsFallback()'s own doc comment in nseService.ts.
    // Pure DB-to-DB copy, no external call, so it costs nothing to run every week alongside the
    // sector backfills above.
    await T.runQuiet('nse-stocks-fundamentals-fallback', async () => {
      const { backfillNseStocksFundamentalsFallback } = await import('../nseService');
      const { updated } = await backfillNseStocksFundamentalsFallback();
      console.log(`[QUEUE] nse_stocks fundamentals-fallback backfill: ${updated} rows updated`);
    });
    const verdict = T.finish();
    return { success: verdict.ok, stockCount, failedSteps: verdict.failedSteps,
      monitorAlreadyRecorded: verdict.monitorAlreadyRecorded };
  } catch (err: any) {
    console.error('[QUEUE] NSE sync failed:', err.message);
    throw err;
  }
}

export async function registerSyncJobs(connection: any) {
  const screenerPerf = await registerRepeatableJob({
    connection,
    queueName: QUEUE_SCREENER_PERFORMANCE,
    jobName: 'screener-performance-daily',
    // 10:10 PM IST (16:40 UTC), Mon-Fri (the `40 16 * * 1-5` repeat below is the operative
    // schedule). The old comment ("2:00 AM IST, Tue-Sat") described a slot the code had
    // already moved away from — MONITOR_SCRIPTS' own entry was corrected to 40 16 * * 1-5
    // on 2026-07-31; this comment was not, until now. This job runs 12 sequential Python
    // steps (~258 min of budget after AF-20260917-21's measured raises), so it needs the
    // long lockDuration below.
    //
    // Was `every: 24h`, which is NOT a wall-clock schedule -- it fires 24h after the last
    // run, so the time DRIFTS on every restart. Deliberately NOT moved ahead of
    // ml-daily-ops: it writes screener_performance_history, which
    // screener_features_fetcher.py reads AS-OF -- a lagged snapshot is the correct
    // point-in-time input there, and making it same-day would reintroduce look-ahead.
    //
    // 21:00 UTC (not 20:30) so it clears ohlcv-gap-fill-weekly, which fires Fri 20:30 UTC
    // = Sat 2:00 AM IST -- the one day-of-week where these two would otherwise collide.
    repeat: { pattern: '40 16 * * 1-5' }, // 10:10 PM IST (16:40 UTC)
    jobId: 'screener-performance-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processScreenerPerf,
    monitorName: 'screener-performance',
    concurrency: 1,
    // processScreenerPerf runs 12 sequential runPython steps (30+5+20+45+30+10+3+20+25+30+
    // 10+30 = 258 min of individual timeouts) plus an in-process classifyAllScreeners() --
    // the previous 20-min lockDuration was only enough for step 1 alone, so BullMQ correctly
    // considered the worker dead partway through step 3-4 on every run, moving the job
    // back to "wait" and eventually failing it with "stalled more than allowable limit"
    // regardless of whether the Python side would have actually succeeded.
    // 180 -> 270 min (AF-20260917-21): the lock must exceed the SUM of the step budgets
    // (AF-20260912-16's rule), and the old comment's 145-min sum both undercounted (it
    // omitted live_screener_ml_ranker's 30 min and one backtest 10) and was invalidated by
    // this pass's measured budget raises (features 5->30, rotation 2->10, optimizer 5->25,
    // backtest-intraday 10->30). 270 covered the then-258-min sum.
    // 270 -> 290 min (2026-10-01): screener_features_fetcher 30 -> 45 (measured: killed at
    // exactly its own 30-min cap on 09-30 while a sibling run of the same script completed 73
    // min earlier on identical input), so the sum is now 273 and the lock must still exceed
    // it. Left at 270 the lock would expire INSIDE the final step on a legitimately long run and
    // BullMQ would re-deliver a healthy job into a concurrent double execution -- the exact
    // failure this number exists to prevent. +17 over the sum, matching the prior 270-over-258
    // margin convention.
    // 290 -> 320 min (2026-10-02): the backtest_live_screener swing leg 10 -> 35 (measured 22.4
    // min standalone), taking the step sum 273 -> 298. The lock MUST move again here: at 290 it
    // would now expire INSIDE that leg, which is the same double-execution failure described
    // above, just moved rather than fixed. +22 over the new sum, keeping the ~17-22 min margin
    // convention of the two previous raises. MONITOR_SCRIPTS' screener-performance graceMinutes
    // moved 300 -> 360 in the same pass, since a grace BELOW the lock would let the watchdog call
    // a healthy long-running chain "late" -- reintroducing exactly the digest red these raises
    // are meant to remove. Ordering is enforced by monitorScriptsGraceMinutesConsistency.test.ts.
    lockDuration: 320 * 60_000,
    lockRenewTime: 20 * 60_000,
    monitorFn: updateMonitorState,
    suppressLockErrors: true,
  });

  const companyProfilesSync = await registerRepeatableJob({
    connection,
    queueName: QUEUE_COMPANY_PROFILES_SYNC,
    jobName: 'sync-company-profiles',
    // Was weekly (single run covering the full NSE-master-list universe) -- but the underlying
    // scrape takes ~3.6h while runPython caps it at 70 min, so the weekly run NEVER completed
    // (7/7 failures, last_success_at always null). syncAndAnalyzeCompanyProfiles() shards
    // the universe into 1/7ths; weekly runs rotate through each shard, covering the full initial
    // backfill every 7 weeks while keeping the local AI workload to its weekend window.
    //
    // Weekly, Saturday 19:15 UTC = Sunday 00:45 IST (AF-20261202-04; moved off 06:00 IST
    // 2026-12-17): the local LM Studio model runs after 00:30 IST when host load is lowest, before
    // the other Sunday jobs (10:30, 14:00 IST). Consecutive runs rotate all 7 scrape shards by week.
    repeat: { pattern: '15 19 * * 6' },
    // Requires an AI backend; re-enabled by GEMINI_API_KEY or LM_STUDIO_BASE_URL + restart.
    unscheduledReason: (process.env.GEMINI_API_KEY || process.env.LM_STUDIO_BASE_URL) ? undefined : 'GEMINI_API_KEY and LM_STUDIO_BASE_URL not set (AF-20261017-08)',
    jobId: 'company-profiles-sync-weekly',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processCompanyProfilesSync,
    monitorName: 'company-profiles-sync',
    concurrency: 1,
    // Scrape takes up to 70 min; leave room for the larger local-model Sunday batch.
    lockDuration: 240 * 60 * 1000, // 70-min scrape plus local-model batch
    lockRenewTime: 15 * 60 * 1000,
    stalledInterval: 15 * 60 * 1000,
    maxStalledCount: 3,
    monitorFn: updateMonitorState,
  });

  const tickertapeScorecard = await registerRepeatableJob({
    connection,
    queueName: QUEUE_TICKERTAPE_SCORECARD,
    jobName: 'tickertape-scorecard-weekly',
    repeat: { pattern: '0 13 * * 6' }, // Saturday 1:00 PM UTC
    jobId: 'tickertape-scorecard-weekly',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processTickertapeScorecard,
    monitorName: 'tickertape-scorecard',
    concurrency: 1,
    lockDuration: 90 * 60 * 1000,
    lockRenewTime: 10 * 60 * 1000,
    monitorFn: updateMonitorState,
  });

  const nseSync = await registerRepeatableJob({
    connection,
    queueName: QUEUE_NSE_SYNC,
    jobName: 'nse-sync-weekly',
    // Weekly on Saturday at 2 AM UTC (7:30 AM IST) for low load time.
    repeat: { pattern: '0 2 * * 6' },
    jobId: 'nse-sync-weekly-repeatable',
    removeOnComplete: { age: 86400 },   // Keep for 1 day
    removeOnFail: { age: 604800 },      // Keep failures for 7 days
    attempts: 2,
    backoff: { type: 'exponential', delay: 5000 },
    processor: processNSESync,
    monitorName: 'nse-sync',
    concurrency: 1,
    // Was 180000 (3 min, NSE API calls only) -- bumped 2026-08-05 to cover the new
    // backfill_sector_mc.py step, then 20 -> 60 min on 2026-09-12 (AF-20260912-16).
    // The 20-min value had silently stopped covering the sum: its own comment budgeted
    // "backfill_sectors.py (120s) and index_membership_fetcher.py (60s)", but backfill_sectors
    // was raised to 600s on 2026-09-05 and index_membership to 180s, and neither bump revisited
    // this lock. Current step budgets sum to ~40 min (sector_mc enumerate 20 + write 2 +
    // Yahoo gap fallback 5 + backfill_sectors 10 + index_membership 3) against the old 20-min
    // lock, so BullMQ would consider
    // the worker dead partway through and reclaim a job that was running fine -- the exact
    // failure processScreenerPerf's lockDuration comment above records. 60 min is real margin
    // over the sum, not over the largest single step.
    // Raising ANY runPython budget in processNSESync means re-checking this number
    // (recurring-bugs.md: a budget is calibrated against what the step did when it was set).
    lockDuration: 60 * 60_000,
    lockRenewTime: 5 * 60_000,
    // Preserves the original handler's extra `(${stockCount} stocks)` detail in the completed
    // log line (the standard helper logs a plain '... completed' line above it).
    onCompleted: (result: any) => console.log(`[QUEUE] nse-sync completed (${result?.stockCount || 0} stocks)`),
  });

  const corporateActionsIngest = await registerRepeatableJob({
    connection,
    queueName: QUEUE_CORPORATE_ACTIONS_INGEST,
    jobName: 'corporate-actions-ingest-weekly',
    // Saturday 14:00 UTC (7:30 PM IST) -- after tickertape-scorecard-weekly (13:00 UTC
    // Saturday) clears, ahead of the Sunday 2:00 AM UTC nse-sync-weekly cluster. Splits/
    // bonuses/dividends change slowly (weekly is ample, matches financial_ratios_fetcher.py's
    // own weekly-not-daily reasoning for similarly slow-moving data).
    repeat: { pattern: '0 14 * * 6' },
    jobId: 'corporate-actions-ingest-weekly',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processCorporateActionsIngest,
    monitorName: 'corporate-actions-ingest',
    concurrency: 1,
    lockDuration: 170 * 60_000,
    lockRenewTime: 15 * 60_000,
    monitorFn: updateMonitorState,
  });

  const indexMembership = await registerRepeatableJob({
    connection,
    queueName: QUEUE_INDEX_MEMBERSHIP,
    jobName: 'index-membership-daily',
    // AF-20260828-21: daily, weekdays only -- nse-sync-weekly's own Saturday run stays as a
    // redundant safety net (the fetcher is idempotent), this is what actually closes the
    // Mon-Thu coverage gap. 15:35 UTC = 21:05 IST -- same off-hours slot family as
    // company-profiles-sync-daily (15:30 UTC), just after that day's 15:30 IST close and
    // clear of the 22:00-23:35 IST EOD job cluster; offset by 5 min to avoid an exact
    // simultaneous start with company-profiles-sync-daily. Needs logical_write_floor() to
    // resolve to TODAY's date (i.e. today's stock_ohlcv/technical_signals rows must already
    // exist), which they do well before this slot -- EOD OHLCV ingestion runs earlier in the
    // evening cluster.
    repeat: { pattern: '35 15 * * 1-5' },
    jobId: 'index-membership-daily',
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processIndexMembership,
    monitorName: 'index-membership',
    concurrency: 1,
    lockDuration: 10 * 60_000,
    lockRenewTime: 2 * 60_000,
  });
  const analystEstimatesSync = await registerRepeatableJob({
    connection,
    queueName: QUEUE_ANALYST_ESTIMATES_SYNC,
    jobName: 'analyst-estimates-sync-daily',
    jobId: 'analyst-estimates-sync-daily',
    // Daily Mon-Fri at 14:15 UTC (7:45 PM IST) after market close
    repeat: { pattern: '15 14 * * 1-5' },
    removeOnComplete: 3,
    removeOnFail: 3,
    processor: processAnalystEstimatesSync,
    monitorName: 'analyst-estimates-sync',
    concurrency: 1,
    lockDuration: 10 * 60_000,
    lockRenewTime: 2 * 60_000,
  });


  return {
    screenerPerf, companyProfilesSync, tickertapeScorecard, nseSync, corporateActionsIngest,
    indexMembership, analystEstimatesSync,
  };
}
