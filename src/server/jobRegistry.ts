/**
 * Schedule metadata for the pure-BullMQ queues NOT already covered by
 * MONITOR_SCRIPTS (monitor.router.ts) — that registry's queueName field
 * covers ohlcv-backfill, screener-performance, company-profiles-sync
 * already, with real DB-freshness checks. Do not duplicate those here.
 *
 * outcome-resolver, ml-daily-ops, ml-weekly-retrain and trendlyne-ratios-monthly
 * are NOT themselves MONITOR_SCRIPTS ids (only their downstream effects —
 * outcome-resolver-5d/15d, ml-ensemble-score, ml-ensemble-train,
 * strategy-optimizer, financial-ratios, working-capital, etc. — are), so
 * without an entry here they fell through to getStaleJobs()'s flat 26h
 * threshold, which doesn't know some are Mon-Fri-only and others are weekly —
 * false-alarming every weekend (or every day of the week, for weekly jobs).
 * Listed here instead so lateness is judged against their real cron schedule
 * (see queues.ts's `repeat: { pattern }` for each).
 *
 * cronPattern values are copied verbatim from queues.ts `repeat: { pattern }`
 * configs and MUST be evaluated with `{ tz: 'Etc/UTC' }` (see Global Constraints
 * in the implementation plan) — addJobWithCatchup already forces that tz when
 * registering the repeatable job, so this must match to compute the same
 * "expected fire time".
 */
export interface JobScheduleEntry {
  jobName: string;
  label: string;
  cronPattern?: string;   // undefined + everyMs undefined = event-driven, no lateness check
  everyMs?: number;
  graceMinutes: number;
  critical: boolean;
  /**
   * Overrides cronPattern for getLateJobs()'s deadline math ONLY -- cronPattern itself is left
   * untouched so it keeps mirroring the real `repeat: { pattern }` registration byte-for-byte
   * (jobRegistryCronMirror.test.ts pins that). For a market-hours job whose cron includes a
   * generous post-close tail (every 15 minutes across hours 3 through 10 UTC, which fires
   * through 10:45 UTC as a safety margin even though the runtime isMarketOpen() gate correctly
   * closes it at 10:00 UTC and no-ops the rest), the literal LAST cron slot is not when the job
   * was actually last expected to do real work -- so a deadline computed from it is guaranteed
   * to have passed by the time the 18:45 UTC digest runs, every single trading day, regardless
   * of whether the job ran fine. Mirrors MONITOR_SCRIPTS' `technical-signals` entry
   * (monitorScripts.ts), which already solves the identical problem via computeCronLateness()'s
   * multi-pattern support.
   */
  lateDeadlineCronPatterns?: string[];
}

/**
 * Jobs whose weekday cron DELIBERATELY RUNS on NSE trading holidays — the opposite polarity
 * of the skip family — so the holiday lateness forgiveness in jobHeartbeat.ts
 * (isDeliberatelyIdleOccurrence) must never apply to them: on a closed day they are NOT idle,
 * and a genuine failure that day would otherwise be pardoned as planned idle. The one such
 * job on a weekday-only cron is closed-day-early-batch, which IS the holiday dispatcher (on
 * normal days it stamps a success and no-ops, so it is never late anyway); 24/7 cadences
 * (confluence-compute, trendlyne-catchup, the two digests, data-quality-daily) are already
 * excluded from forgiveness by the weekday-only pattern gate.
 */
export const HOLIDAY_ACTIVE_JOB_NAMES: ReadonlySet<string> = new Set(['closed-day-early-batch']);

// ── Market-hours policy (IST 09:15–15:30 = UTC 03:45–10:00, Mon–Fri, minus holidays) ──
// INTRADAY jobs run ONLY during market hours and no-op on holidays via an isMarketOpen() guard
// (holiday-aware, see marketStatusService): stock-refresh (live prices), intraday-fetcher,
// market-regime-refresh + intraday-ranker (the intraday pipeline), live-screener-collect.
// POSITIONAL/heavy jobs run OFF-HOURS (22:30 IST+ / weekends): stock-scoring, quant-scoring,
// mc/etnow screener syncs, fundamentals-sync, nse-sync, ml-daily-ops, outcome-resolver, unified-ranker.
// confluence-compute is positional but 24/7 by cadence — it SKIPS market hours (see queues.ts) so it
// doesn't compete with intraday work. news-sentiment stays 24/7 on purpose: breaking news is
// intraday-relevant, so pausing it would degrade intraday awareness.
export const JOB_REGISTRY: JobScheduleEntry[] = [
  { jobName: 'stock-refresh', label: 'Stock Price Refresh', cronPattern: '30 10 * * 1-5', graceMinutes: 30, critical: true },
  { jobName: 'ai-signals', label: 'AI Signal Analyzer', graceMinutes: 0, critical: false },
  { jobName: 'stock-scoring', label: 'Stock Scoring Sync', cronPattern: '0 15 * * 1-5', graceMinutes: 60, critical: true },
  // Screener syncs moved 2026-07-31 from the 11:00-11:35 PM IST block to 6:00-6:40 PM IST so
  // they run AHEAD of every consumer (ml-daily-ops 7:30 PM, stock-scoring 10:30 PM) instead of
  // hours behind them. Keep these three in lockstep with queues.ts — a stale cronPattern here
  // produces phantom "late" alerts against a deadline the job never had.
  // graceMinutes 60 -> 105: the queue's own Worker lockDuration is 90min (screeners.jobs.ts's
  // 'mc-sync' registration) -- 60min grace flagged 'late' (critical: true, real Telegram
  // alert) on any run that took longer than an hour, which its own declared 90min budget
  // says is normal. Found 2026-08-03 while building the graceMinutes mirror-consistency test.
  { jobName: 'mc-screener-sync', label: 'MoneyControl Screener Sync', cronPattern: '50 12 * * 1-5', graceMinutes: 105, critical: true },
  { jobName: 'etnow-screener-sync', label: 'ETNow Screener Sync', cronPattern: '10 13 * * 1-5', graceMinutes: 90, critical: true },
  { jobName: 'et-marketstats-sync', label: 'ET Marketstats Screener Sync', cronPattern: '30 12 * * 1-5', graceMinutes: 90, critical: false },
  // New 2026-08-04 (job-timing audit): Trendlyne screener-stock membership previously had NO
  // dedicated schedule of its own — it only synced as a side effect of quant-eod-sync (10:00 PM
  // IST) and stock-scoring's syncAndScore() (10:30 PM IST), both of which ALSO redundantly
  // re-synced MC/ETnow a 2nd/3rd time that same evening. Given its own slot alongside its
  // mc/etnow/et-marketstats siblings instead; graceMinutes matches mc-screener-sync's corrected
  // value (90min lockDuration + headroom), critical:true since it feeds
  // screener_features_fetcher.py's screener_momentum_score same as MC/ETnow.
  { jobName: 'trendlyne-screener-sync', label: 'Trendlyne Screener Sync', cronPattern: '40 12 * * 1-5', graceMinutes: 105, critical: true },
  { jobName: 'nse-sync', label: 'NSE Master List Sync', cronPattern: '0 2 * * 6', graceMinutes: 120, critical: false },
  // AF-20260828-21: closes the Mon-Thu is_nifty50/.../nifty_tier coverage gap left by
  // nse-sync's own weekly (Saturday-only) run of the same fetcher -- see sync.jobs.ts's
  // processIndexMembership() comment for the full root-cause. critical:false, same as
  // nse-sync: a supplementary ML feature, not a live-blended score input.
  { jobName: 'index-membership', label: 'Index Membership Daily', cronPattern: '35 15 * * 1-5', graceMinutes: 45, critical: false },
  { jobName: 'analyst-estimates-sync', label: 'Analyst Estimates Sync', cronPattern: '15 14 * * 1-5', graceMinutes: 45, critical: false },

  { jobName: 'fundamentals-sync', label: 'Fundamentals Sync', cronPattern: '0 3 * * 6', graceMinutes: 120, critical: false },
  { jobName: 'quant-scoring', label: 'Quant Score Engine', cronPattern: '20 15 * * 1-5', graceMinutes: 45, critical: true },
  { jobName: 'news-sentiment', label: 'News Sentiment Refresh', everyMs: 15 * 60 * 1000, graceMinutes: 45, critical: true },
  // Registered with `every: 15min` (24/7) but gated to market hours at runtime, where it returns
  // { skipped: true } — same shape as its intraday-fetcher / market-regime-refresh /
  // live-screener-collect siblings below, so it takes the identical deadline patterns. Needed as
  // of the everyMs fix in jobHeartbeat.ts: until then this entry could never report late at all,
  // so the absence of deadlines here was invisible rather than correct.
  { jobName: 'trendlyne-intraday', label: 'Trendlyne Intraday Scan', everyMs: 15 * 60 * 1000, graceMinutes: 45, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
  { jobName: 'intraday-fetcher', label: 'Intraday Bar Fetcher', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 45, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
  { jobName: 'research-premarket', label: 'Premarket Research', cronPattern: '0 3 * * 1-5', graceMinutes: 60, critical: false },
  { jobName: 'research-postclose', label: 'Postclose Research', cronPattern: '45 10 * * 1-5', graceMinutes: 60, critical: false },
  { jobName: 'dl-macro-fetch', label: 'DL Macro Fetcher', cronPattern: '30 2 * * 1-5', graceMinutes: 60, critical: false },
  // 07:50 IST, ahead of the 08:20 morning-brief that carries its ranking; no-ops on holidays and
  // after the open (queues.ts, 'intraday-preopen-daily').
  { jobName: 'intraday-preopen', label: 'Pre-Open Intraday Ranking', cronPattern: '20 2 * * 1-5', graceMinutes: 45, critical: false },
  { jobName: 'preopen-snapshot', label: 'Preopen Snapshot', cronPattern: '40 3 * * 1-5', graceMinutes: 45, critical: false },
  { jobName: 'nse-bulk-block', label: 'NSE Bulk/Block Deal Archive', cronPattern: '40 14 * * 1-5', graceMinutes: 45, critical: false },
  { jobName: 'nse-orderbook-depth', label: 'NSE F&O Order-Book Depth', cronPattern: '50 3,5,7 * * 1-5', graceMinutes: 45, critical: false },
  { jobName: 'q2-drift-shadow-arm', label: 'Results Filings + XBRL + Q2 Drift Shadow Arm', cronPattern: '5 16 * * 1-5', graceMinutes: 90, critical: false },
  { jobName: 'market-regime-refresh', label: 'Market Regime Refresh (intraday)', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 45, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
  { jobName: 'intraday-ranker', label: 'Intraday Ranker (regime + ranking)', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 45, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
  { jobName: 'closed-day-early-batch', label: 'Closed-Day Early Batch (holiday pipeline)', cronPattern: '40 1 * * 1-5', graceMinutes: 60, critical: false },
  // everyMs is its real cadence (30 min, 24/7) and stays the mirror of the registration, but the
  // job only does WORK inside isConfluenceComputeWindow() -- IST hours 6-7 and 17-23 -- and now
  // returns { skipped: true } outside it rather than faking a success. Without these deadlines the
  // raw 30-min cadence would flag this critical job 'late' through every skip window (~9h a day),
  // which is the phantom-alert failure mode the mc-screener-sync/quant-eod-sync grace bumps above
  // were written for. Patterns are the window's real 30-min slots in UTC (IST minus 5:30):
  // IST 06:00-07:30 -> UTC 00:30-02:00, IST 17:00-23:30 -> UTC 11:30-18:00.
  { jobName: 'confluence-compute', label: 'Confluence Engine', everyMs: 30 * 60 * 1000, graceMinutes: 45, critical: true,
    lateDeadlineCronPatterns: ['30 0 * * *', '0,30 1 * * *', '0 2 * * *', '30 11 * * *', '*/30 12-17 * * *', '0 18 * * *'] },
  // graceMinutes 60 -> 90 (2026-10-02): the two steps now sum to 55 min (tracker 40, measured at
  // 19.1 min and previously killed at its own 20-min cap; trainer 15) and the Worker lockDuration
  // moved 25 -> 70 to match. The grace MUST stay above the lock or the watchdog calls a healthy
  // long chain "late" — the exact phantom-alert this class exists to prevent, and what a 60-min
  // grace against a 70-min lock would guarantee on every contended evening. Enforced by
  // jobRegistryGraceMinutesConsistency.test.ts, which is what caught this (it failed on the
  // intermediate state: "expected 60 to be greater").
  { jobName: 'confluence-outcomes', label: 'Confluence Outcomes', cronPattern: '40 15 * * 1-5', graceMinutes: 90, critical: false },
  // Takes one bounded slice of one trendlyne.com fetcher per run (see trendlyneWeekly.jobs.ts).
  // critical:false — a single missed slice is made up by the next one; only a sustained outage
  // matters, which the 60min grace against a 20min cadence is what catches.
  { jobName: 'trendlyne-catchup', label: 'Trendlyne Catch-up Slice', cronPattern: '*/15 0-15,20-23 * * *', graceMinutes: 60, critical: false }, // 21:30-01:29 IST excluded: post-close peak (AF-20260917-24)
  { jobName: 'agent-data-scientist', label: 'Agent: Data Scientist', cronPattern: '30 1 * * 1-5', graceMinutes: 60, critical: false },
  { jobName: 'agent-strategist', label: 'Agent: Strategist', cronPattern: '20 3 * * 1-5', graceMinutes: 60, critical: false },
  { jobName: 'agent-auditor', label: 'Agent: Auditor', cronPattern: '10 11 * * 1-5', graceMinutes: 60, critical: false },
  { jobName: 'agent-optimizer', label: 'Agent: Optimizer', cronPattern: '0 12 * * 1-5', graceMinutes: 60, critical: false },
  // graceMinutes 45 -> 75 (AF-20260917-20): the Worker's lockDuration is now 55 min
  // (covering the raised 45-min runPython budget), and jobRegistryGraceMinutesConsistency
  // asserts grace >= lock — 45 vs 55 would fail it. Real runs measure 7-12 min; the grace
  // is judged against a hung-under-load run, not a typical one.
  // graceMinutes 75 -> 95 (2026-09-29, AF-20260929-04): runPython 45 -> 75 and
  // lockDuration 55 -> 85 (both queues.ts, same finding — post-close-cluster runs were
  // being cut at exactly the 45-min cap); the grace >= lock assertion needs 95.
  { jobName: 'unified-ranker', label: 'Unified Daily Ranker', cronPattern: '0 17 * * 1-5', graceMinutes: 95, critical: true },
  { jobName: 'live-screener-collect', label: 'Live Screener Poller', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 30, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
  // graceMinutes 45 -> 360: the processor's own comment says "5.5h backstop... the last
  // three runs took 153/157/239 min" (queues.ts's withJobTimeout('quant-eod-sync', 5.5h,...)),
  // and the Worker's own lockDuration is 120min -- 45min grace flagged 'late' on every run
  // that took over 45 minutes, which per the job's own documented real runs is EVERY run.
  // Found 2026-08-03 while building the graceMinutes mirror-consistency test.
  { jobName: 'quant-eod-sync', label: 'Quant EOD Sync', cronPattern: '30 16 * * 1-5', graceMinutes: 360, critical: false },
  { jobName: 'outcome-resolver', label: 'Outcome Resolver', cronPattern: '0 2 * * 1-5', graceMinutes: 45, critical: true },
  // Listed here from the day the job was created (2026-08-16), deliberately: the ChromaDB index
  // this refreshes sat frozen at its 2026-06-20 initial ingest for ~8 weeks precisely because
  // nothing watched it. graceMinutes 90 covers a slow CPU embedding pass (lockDuration is 30min
  // per run, x2 attempts, plus catch-up stagger). Keep cronPattern identical to
  // operations.jobs.ts's `repeat: { pattern }` — a drifted mirror is its own recurring bug.
  { jobName: 'chatbot-reingest', label: 'Chatbot RAG Re-ingest', cronPattern: '0 20 * * *', graceMinutes: 90, critical: false },
  // Mirror of operations.jobs.ts's ontology-refresh-daily (added 2026-09-30).
  { jobName: 'ontology-refresh', label: 'Semantic Ontology/Identity Refresh', cronPattern: '50 21 * * *', graceMinutes: 60, critical: false },
  // AF-20261001-03: the path-based resolver for unified_signals rows that can never leave ACTIVE
  // (106,980 measured). 11:00 UTC = 16:30 IST on the same session: after the market close and
  // before ml-daily-ops/confluence-outcomes, so intraday status is honest without competing with
  // grading for the same tables.
  // critical:true — without it signals accumulate in ACTIVE forever, which is exactly the
  // failure that left 106,980 of them, and nothing noticed because no monitor tracked this job.
  { jobName: 'stuck-signal-resolver', label: 'Stuck Signal Resolver (path-based)', cronPattern: '0 11 * * 1-5', graceMinutes: 90, critical: true },
  { jobName: 'equisense-sync', label: 'Equisense results/filings/concalls', cronPattern: '45 12 * * *', graceMinutes: 60, critical: false },
  { jobName: 'tl-sector-map', label: 'Trendlyne sector/industry/index map', cronPattern: '45 11 * * 1-5', graceMinutes: 90, critical: false },
  // Quarterly (AF-20261211-06): 01:00 IST on the 22nd..28th of Jan/Apr/Jul/Oct, after the SEBI 21-day filing
  // deadline. Day 1 is the ~33 min full crawl, later nights resume or no-op. graceMinutes 120 > the 75 min budget.
  { jobName: 'nse-shareholding-master', label: 'NSE shareholding master (quarterly)', cronPattern: '30 19 21-27 1,4,7,10 *', graceMinutes: 120, critical: false },
  // graceMinutes 60 -> 270: the Worker's own lockDuration is 4h (240min, "covers the full
  // daily ops run" per queues.ts's own comment) and processMlDailyOps is wrapped in
  // withJobTimeout(..., 3.5h then, 3.9h since 2026-11-13) -- 60min grace flagged 'late' (critical: true, real Telegram
  // alert) on every run past an hour, which is the norm for an ~11-15-step chain the source
  // itself budgets up to 4h for. CLAUDE.md's own job-schedule-review note independently
  // measured this job's real runtime at ~4.4h (and a separate note recorded a run completing
  // at 01:23 IST off a 19:30 IST start, ~5h53m) -- both exceed even the corrected 270min here,
  // so this may need revisiting once the pipeline-growth concern those notes already flag is
  // addressed; 270min is the source-DECLARED ceiling (240min) plus a modest margin, not a
  // number stretched to match those anecdotal figures. Found 2026-08-03 while building the
  // graceMinutes mirror-consistency test.
  { jobName: 'ml-daily-ops', label: 'ML Daily Ops', cronPattern: '20 13 * * 1-5', graceMinutes: 270, critical: true },
  // One bulk sweep since 2026-11-19 (AF-20261119-03), a few minutes; grace covers the 30-min lock.
  { jobName: 'trendlyne-daily-fetch', label: 'Trendlyne Daily Metrics Fetch', cronPattern: '45 13 * * 1-5', graceMinutes: 60, critical: false },
  // graceMinutes 180 -> 390: the Worker's own lockDuration is 6h (360min) -- 180min grace
  // flagged 'late' on any run past 3 hours, well inside what the job's own declared budget
  // (which includes a 90min ml_ensemble.py --train --tune --score step alone) allows.
  // Found 2026-08-03 while building the graceMinutes mirror-consistency test.
  // ml-weekly-data carries the fetch + labelling prologue split out of ml-weekly-retrain on
  // 2026-09-12 (AF-20260912-13). Friday 18:00 UTC. graceMinutes 600 covers the ~513 min of
  // runPython budget it inherited plus margin -- deliberately generous: this job is allowed
  // to be slow on a Friday night, it just must not still be running on Saturday.
  { jobName: 'ml-weekly-data', label: 'ML Weekly Data Prep', cronPattern: '0 18 * * 5', graceMinutes: 600, critical: false },
  // graceMinutes still 390 after the 2026-09-12 split. It is now TRAIN-ONLY and should finish
  // well inside that, but the value was not tightened: the train-only runtime has not been
  // measured yet, and guessing a tighter bound risks a phantom 'late' alert. Re-measure from
  // job_run_history after a few weekends, then tighten. Sunday since 2026-11-06: Saturday is the full DL retrain's.
  { jobName: 'ml-weekly-retrain', label: 'ML Weekly Retrain', cronPattern: '0 5 * * 0', graceMinutes: 390, critical: false },
  // Queue id kept as '-monthly' deliberately: renaming a BullMQ queue would orphan its
  // repeatable-job key and monitor state. As of 2026-07-31 the ratios step is WEEKLY (every
  // Saturday); only working_capital + mf_stock_holdings remain first-Saturday-only.
  // graceMinutes 60 -> 150: the weekly ratios leg alone is budgeted 60 min, and on a first
  // Saturday it is followed by working_capital (60) + mf_stock_holdings (30).
  // graceMinutes 150 -> 210: a first-Saturday run now chains 4 steps (financial_ratios 60min +
  // working_capital 60min + mf_stock_holdings 30min + mc_stockvitals_history 60min = up to
  // 210min worst case), not 3 -- same reasoning as the prior 150min bump when mf_stock_holdings
  // was added (see CLAUDE.md's session notes on this job's timeout history).
  // graceMinutes 210 -> 270: 2026-08-07 added 3 more WEEKLY (every-Saturday, not just first-
  // Saturday) steps -- mc_corporate_actions_fetcher.py (30min budget) + ohlcv_adjust.py --persist
  // (20min budget, measured ~3.3min real) + ohlcv_adjust.py --cross-validate --persist (10min
  // budget, measured ~9s real) = 60min more worst-case, same additive convention as every prior
  // bump on this entry.
  // graceMinutes 270 -> 290: 2026-12-12 added mc_quarterly_estimates_fetcher.py (10min budget, measured 2m26s)
  // and the 10min moneycontrol_fetcher --seasonality step was never counted: +20min worst case.
  // cronPattern 30 12 * * 0 -> 30 0 * * 6 (2026-08-09): moved to 06:00 IST Saturday (early morning, ahead of the 07:30-11:30+ IST Saturday cluster)
  { jobName: 'trendlyne-ratios-monthly', label: 'ET Ratios (weekly) + Corporate Actions/OHLCV Adjust (weekly) + Working Capital/MF Holdings/MC StockVitals History (monthly)', cronPattern: '30 0 * * 6', graceMinutes: 290, critical: false },
  { jobName: 'dl-feature-refresh', label: 'DL Feature Refresh', cronPattern: '30 11 * * 1-5', graceMinutes: 90, critical: false },

  // ml-daily-ops (cron '20 13 * * 1-5', see queues.ts processMlDailyOps) writes each of its
  // StepTracker sub-steps as its OWN job_heartbeat row (see jobSteps.ts), so without entries
  // here they fell through to the flat 26h threshold too — same false-alarm-every-weekend bug
  // as the parent job had before this file existed (found 2026-07-19: dl-feature-refresh,
  // drift-detector, ml-ensemble-incremental were spamming STALE every Sat/Sun despite running
  // fine on their last scheduled weekday). Grace is wider than the parent's 60min since these
  // run partway through an ~11-step chain that can itself run late via addJobWithCatchup.
  { jobName: 'fii-dii-fetcher', label: 'ML Daily Ops: FII/DII Fetcher', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'fii-dii-history', label: 'ML Daily Ops: FII/DII Deep History', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'tickertape-deals', label: 'ML Daily Ops: Bulk/Block Deals (% of float)', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'finbert-scorer', label: 'ML Daily Ops: FinBERT Scorer', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'outcome-resolver-5d', label: 'ML Daily Ops: Outcome Resolver 5d', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'outcome-resolver-15d', label: 'ML Daily Ops: Outcome Resolver 15d', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'performance-tracker', label: 'ML Daily Ops: Performance Tracker', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  // critical: if this silently stops running, the enrichment half of the feature matrix goes
  // sparse again and every model trains on technicals alone without anything erroring.
  { jobName: 'densify-feature-matrix', label: 'ML Daily Ops: Densify Feature Matrix', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: true },
  // critical: this is the only survivorship-free record of the traded universe. Every day it
  // misses is a day whose delisted names are gone for good from nse_universe_history.
  { jobName: 'nse-bhavcopy-fetcher', label: 'ML Daily Ops: NSE Bhavcopy (PIT universe)', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: true },
  // critical: false -- dual-write validation phase (AF-20260903-01): Yahoo's own stock-refresh
  // write is still the authoritative EOD source, this only reconciles gaps/drift against it.
  // Not yet load-bearing enough to redden ml-daily-ops on its own if it fails.
  { jobName: 'reconcile-stock-ohlcv', label: 'ML Daily Ops: Reconcile stock_ohlcv vs bhavcopy', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'ml-ensemble-incremental', label: 'ML Daily Ops: Ensemble Incremental', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'ml-ensemble-score', label: 'ML Daily Ops: Ensemble Score', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'drift-detector', label: 'ML Daily Ops: Drift Detector', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'reward-engine', label: 'ML Daily Ops: Reward Engine', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  // rl-agent-update removed 2026-08-31 with rl_agent.py (no demonstrated edge; tables dropped).
  { jobName: 'signal-type-stats', label: 'ML Daily Ops: Signal Type Stats', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'news-symbol-link', label: 'ML Daily Ops: News Symbol Link', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'event-triggers', label: 'ML Daily Ops: Event Triggers', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },
  { jobName: 'breakout-classifier-train', label: 'ML Daily Ops: Breakout Classifier Train', cronPattern: '20 13 * * 1-5', graceMinutes: 280, critical: false },

  // Same story for ml-weekly-retrain's (cron '0 5 * * 0') StepTracker sub-steps.
  { jobName: 'ml-ensemble-train', label: 'ML Weekly Retrain: Ensemble Train', cronPattern: '0 5 * * 0', graceMinutes: 400, critical: false },
  { jobName: 'strategy-optimizer', label: 'ML Weekly Retrain: Strategy Optimizer', cronPattern: '0 5 * * 0', graceMinutes: 400, critical: false },
  // These three T.run() siblings (queues.ts) were missing from this list entirely, so they fell
  // through to getStaleJobs()'s flat 26h legacy threshold instead of this file's cron-aware
  // getLateJobs() -- false-positiving "STALE" every week between Saturday runs (found live
  // 2026-08-21: backtest-optimizer logged STALE at ~77-83h while job_heartbeat showed
  // last_status='success' from the prior Saturday, no real failure).
  { jobName: 'exit-policy-train', label: 'ML Weekly Retrain: Exit Policy Train', cronPattern: '0 5 * * 0', graceMinutes: 400, critical: false },
  // cs-ranker-train removed 2026-08-31: model deactivated (live CV AUC 0.176, worse than
  // random) and its blend weight zeroed — see unified_ranker.py's REGIME_WEIGHTS note.
  { jobName: 'backtest-optimizer', label: 'ML Weekly Retrain: Backtest Optimizer', cronPattern: '0 5 * * 0', graceMinutes: 400, critical: false },
  { jobName: 'mover-study-weekly', label: 'Mover Reverse Engineering Study', cronPattern: '30 8 * * 0', graceMinutes: 180, critical: false },
  // Registered 2026-09-04 alongside the job itself. Without an entry here the name still gets a
  // job_heartbeat row (its worker calls recordHeartbeat directly), and getStaleJobs() applies a
  // generic 26h staleness warning to any heartbeat whose name is in NEITHER JOB_REGISTRY,
  // MONITOR_SCRIPTS nor DATA_QUALITY_CHECKS -- so an unregistered live job emits a permanent
  // false STALE alert every day. graceMinutes 180 because the capture legitimately stops at the
  // 15:30 IST close while the coarse '*/15 3-10' cron keeps firing until 16:15 IST.
  // lateDeadlineCronPatterns (2026-09-22, same fix as live-screener-collect above): without
  // them the deadline was judged against the raw cron's 10:45 UTC tail while the last real
  // capture lands at 10:00:29 UTC (verified live), so grace could never rescue it -- 10:45 +
  // 180min grace = 13:45 UTC, still hours before the evening digest that reported this job
  // "~6.6h late" every day. Pinning the deadline to the last slot that does real work (10:00)
  // makes last_success_at >= expectedAt, i.e. never late after a normal close.
  { jobName: 'nt-live-filter-capture', label: 'NiftyTrader Live Filter Capture', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 180, critical: false,
    lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },

  // job-digest (queues.ts '20 17 * * *', runs all 7 days)
  { jobName: 'job-digest', label: 'Daily Job Digest (Telegram)', cronPattern: '20 17 * * *', graceMinutes: 60, critical: false },


  // Second daily job-digest send (digests.jobs.ts '45 2 * * *' = 08:15 IST, added 2026-09-02):
  // pre-open morning digest under its own heartbeat so lateness is judged per schedule.
  { jobName: 'job-digest-morning', label: 'Morning Job Digest (Telegram)', cronPattern: '45 2 * * *', graceMinutes: 60, critical: false },

  // Stock-recommendation digest. Runs after unified-ranker ('0 17 * * 1-5' = 22:30 IST) so it
  // reads the freshly-built ranking. Critical: this is the user-facing output of the whole
  // pipeline, and its predecessor (the websocketService confidence>=85 alert) went silent for
  // ~2 weeks without anything noticing, which is exactly what a heartbeat entry prevents.
  // graceMinutes 90 (2026-09-22): the processor now POLL-WAITS up to 75min for the ranker's
  // freshness gate instead of racing its 17:10 fire (measured ranker completions 17:11-17:42
  // plus a 15-min make-up leg after a failed attempt -> ~18:18 worst case, all inside 17:10
  // + 90 = 18:40). The cron itself is deliberately unchanged -- a later fixed slot would just
  // re-create the race whenever the ranker runs long or the host wakes late.
  { jobName: 'recommendations-digest', label: 'Daily Stock Recommendations (Telegram)', cronPattern: '10 17 * * 1-5', graceMinutes: 90, critical: true },

  // Pre-open brief (digests.jobs.ts '50 2 * * 1-5' = 08:20 IST): last night's ranking plus the
  // end-of-day accuracy scorecard and the frozen forward test's verdict. Critical for the same
  // reason as the evening digest — it is the user-facing output, and its predecessor channel
  // went silent for two weeks unnoticed. Own heartbeat so lateness is judged per schedule.
  // grace 45: the processor does no poll-waiting (its input is last night's ranking, already
  // committed), so a send that has not happened 45 min after the slot is a real failure.
  { jobName: 'morning-brief', label: 'Pre-Open Stock Brief (Telegram)', cronPattern: '50 2 * * 1-5', graceMinutes: 45, critical: true },

  // Formal daily wrapper around dataQualityChecks.ts's 25-check suite (2026-08-01).
  { jobName: 'data-quality-daily', label: 'Daily Data-Integrity Report (Telegram)', cronPattern: '30 21 * * *', graceMinutes: 90, critical: true }, // 03:00 IST — moved out of the post-close peak (AF-20260917-24)
];
