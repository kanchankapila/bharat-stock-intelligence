/**
 * Shared BullMQ registration primitives, extracted out of queues.ts.
 *
 * queues.ts's initQueues() wires ~35 Queue/Worker pairs by hand, each repeating the same
 * ~15-line shape (create Queue -> clear stale repeatables -> addJobWithCatchup -> create
 * Worker -> wire completed/failed to recordHeartbeat) with only the schedule, processor, and
 * worker options actually varying. registerRepeatableJob() is that shape, parameterized, so
 * new call sites stop hand-copying it — see src/server/jobs/screeners.jobs.ts for the first
 * jobs migrated onto it. This is a mechanical extraction: same Queue name, same cron pattern,
 * same worker options, same jobId as the code it replaces — not a behavior change.
 *
 * addJobWithCatchup lives here too (moved verbatim from queues.ts) since every job registered
 * through this module needs it, and it has no dependency on anything else in queues.ts.
 */
import { Queue, Worker, Job } from 'bullmq';
import { CronExpressionParser } from 'cron-parser';
import { recordHeartbeat } from '../jobHeartbeat';

/** Standard "ignore benign lock-contention noise" filter shared by several jobs' error
 *  handlers — a stalled-lock race (-2) or "Missing lock" message isn't a real error. */
function isBenignLockError(err: any): boolean {
  return err?.code === -2 || (typeof err?.message === 'string' && err.message.includes('Missing lock'));
}

// Staggers catch-up job delays globally across every addJobWithCatchup call site (not just
// the ones going through registerRepeatableJob) so a restart doesn't fire every missed job's
// catch-up in the same instant.
const CATCHUP_STAGGER_MS = 5 * 60_000;

/** Jobs whose make-up run must NOT start while NSE is open.
 *
 *  Measured 2026-09-17 across 30 days of job_run_history: these are the only jobs on the
 *  platform whose p95 runtime exceeds an hour (ml-weekly-retrain 92min/199max, dl-trainer
 *  195min, exit-policy-train 74min) and they are the memory-heaviest (strategy-optimizer hit
 *  its 20GB per-tree ceiling on 2026-09-14). All of them are scheduled onto a closed day or
 *  the post-close window ON PURPOSE -- so a make-up that ignores that placement is not
 *  restoring the schedule, it is violating it.
 *
 *  What it cost: ml-weekly-retrain make-ups ran mid-session on 2026-09-10 and 09-11, and every
 *  overlap with an intraday capture job in those windows involved a failure (intraday-fetcher
 *  15/15, live-screener-collect 14/14, trendlyne-intraday 13/13, news-sentiment 14/14).
 *
 *  Deliberately a NAMED SET, not a runtime heuristic: at requeue time the only runtime signal
 *  available is how long the orphan had been active before its worker died, which is near-zero
 *  for the common case (a pm2 restart moments after it started) -- exactly the case that must
 *  be deferred. */
export const HEAVY_MAKEUP_JOBS = new Set<string>([
  'ml-weekly-retrain', 'ml-weekly-data', 'dl-retrain-weekly', 'dl-trainer',
  'exit-policy-train', 'mover-study-weekly',
  // AF-20261217-13: the 18:50 IST post-close batch (3-4.5 h). Its make-up ran 08:47-12:41 IST on
  // 2026-12-17: six fetchers starved for Python slots held by the intraday jobs, nse_fo_activity refused
  // a mid-session snapshot, and the run hit its budget guard.
  'ml-daily-ops',
  // Its second half, split off 2026-12-24: same slots, same mid-session snapshots.
  'ml-nightly-extras',
]);

const MARKET_OPEN_MIN_IST = 9 * 60 + 15;    // 09:15 IST
const MARKET_CLOSE_MIN_IST = 15 * 60 + 30;  // 15:30 IST
const POST_CLOSE_BUFFER_MS = 15 * 60_000;
/** A heavy run started this long before the open still runs into it. 270 min is the longest measured:
 *  ml-daily-ops took 271 min on 2026-12-17 (jobRegistry graceMinutes 270). AF-20261217-13: its make-up was
 *  requeued at 07:57 IST, before the open, so an "is the market open" test said no deferral; it started
 *  08:47 and ran 4 h through the session. */
const HEAVY_RUN_MAX_MIN = 270;

/** ms from `now` until NSE's close (plus a buffer) when a heavy run started now would touch the session
 *  (from HEAVY_RUN_MAX_MIN before the open until the close, session days only), else 0.
 *
 *  Deliberately clock-only -- no holiday lookup. isMarketOpen() is async and reads the holiday
 *  calendar, and importing it here would make every orphan reclaim depend on that call
 *  succeeding during boot, which is the one moment it is least likely to. The cost of being
 *  wrong is that a make-up on a holiday waits a few hours longer; the cost of the reverse is a
 *  17GB trainer landing mid-session. */
export function msUntilMarketCloseIST(now: number = Date.now()): number {
  const ist = new Date(now + 5.5 * 3600_000);   // shift into IST, then read UTC fields
  const dow = ist.getUTCDay();
  if (dow === 0 || dow === 6) return 0;
  const minutes = ist.getUTCHours() * 60 + ist.getUTCMinutes();
  if (minutes < MARKET_OPEN_MIN_IST - HEAVY_RUN_MAX_MIN || minutes >= MARKET_CLOSE_MIN_IST) return 0;
  return (MARKET_CLOSE_MIN_IST - minutes) * 60_000 + POST_CLOSE_BUFFER_MS;
}
let _catchupSlot = 0;

/** An orphan requeue older than this is history, not a miss: re-running a 2-day-old EOD batch
 *  would compute against a market that has moved on. Past this horizon the reclaim still frees
 *  the queue and alerts, but does not requeue. */
export const ORPHAN_REQUEUE_MAX_AGE_MS = 48 * 60 * 60_000;

/** If the job's own schedule fires again within this window, the regular slot IS the make-up:
 *  requeueing would double-run it on concurrency:1 queues. 90min covers every 15-min market-hours
 *  job and the hourly ones with room to spare, while daily/weekly jobs (the ones that genuinely
 *  lose a batch to a restart, like ml-daily-ops on 2026-09-08) sit far outside it and requeue. */
export const ORPHAN_REQUEUE_SKIP_WINDOW_MS = 90 * 60_000;

/** How many times a single missed run may be re-made-up before the reclaim gives up and alerts
 *  (AF-20261001-05). Replaces the old "a make-up never gets a second make-up" rule, which threw
 *  away the ordinary double-restart case to defend against a cascade it could not distinguish.
 *  3 covers "a deploy restart while a make-up was running" (the measured 2026-09-30 shape: run
 *  orphaned at +9min, make-up orphaned at +53min) with headroom, while still bounding the
 *  dl-retrain-weekly OOM cascade that motivated the guard -- that one is additionally deferred
 *  past the close by HEAVY_MAKEUP_JOBS and fails on memory, not on restarts. */
export const MAX_ORPHAN_REQUEUE_GENERATIONS = 3;

/**
 * Requeue a make-up run for a job whose worker died mid-run (AF-20260909-06).
 *
 * reclaimStaleActiveJobs used to be the END of the story: the orphan was moved to failed and
 * only logged. Worse, that failed state is self-masking -- the failed orphan's finishedOn is
 * "just now", so addJobWithCatchup's missed-slot detector sees a fresh "last run" and concludes
 * nothing was missed. That is the exact mechanism which silently lost the 2026-09-08
 * ml-daily-ops batch (block deals, exit labels, performance_tracker, mf_sector_allocation all
 * stale for a day while every sibling heartbeat stayed green).
 *
 * Guards, in order (each skip is logged):
 *  0. The orphan was itself a make-up (orphanRequeue) -- alert only, never a second make-up.
 *  1. Upcoming regular slot -- the job's repeatable fires again within
 *     ORPHAN_REQUEUE_SKIP_WINDOW_MS, so the schedule itself covers the loss.
 *  2. Make-up already in flight -- an active/waiting/delayed instance of the same jobName with
 *     the isCatchup or orphanRequeue marker (so two orphans of the same job across rapid
 *     restarts, or an orphan plus the missed-slot catch-up, don't stack duplicates). Same
 *     marker-not-bare-name rule as addJobWithCatchup's duplicate guard: the repeatable's own
 *     next occurrence sits delayed with this jobName forever.
 *  3. Staleness -- processedOn older than ORPHAN_REQUEUE_MAX_AGE_MS: alert only, no requeue.
 *
 * The requeued job carries `isCatchup: true` (so the existing duplicate-catch-up guard
 * recognizes it on subsequent boots) plus `orphanRequeue: true` (provenance), runs with
 * attempts: 1 (no retry cascade on top of a make-up), and rides the same global stagger as
 * missed-slot catch-ups so several orphans don't stampede on boot.
 *
 * Returns true when a make-up run was actually queued. Never throws.
 */
export async function requeueOrphanedJob(
  queue: any,
  orphan: { name: string; id?: string; data?: any; processedOn?: number | null },
): Promise<boolean> {
  const name = orphan.name;
  try {
    const now = Date.now();
    const startedAt = typeof orphan.processedOn === 'number' ? orphan.processedOn : undefined;

    // Guard 0: the orphan was itself a make-up. A job whose make-up also dies mid-run is a
    // signal, not a miss -- dl-retrain-weekly exhausted host memory and killed the WSL2 VM
    // (taking the DB with it), and each boot requeued it straight into the next kill
    // (2026-09-10 23:48, 09-11 00:42 and 06:34 IST).
    //
    // AF-20261001-05 made this a BOUNDED ladder rather than a hard stop. The old one-shot rule
    // looked like it solved the OOM cascade, but it also discarded the ordinary case: on
    // 2026-09-30 `ml-daily-ops` was orphaned 9 min into its run by one pm2 restart, and the make-up
    // that reclaim queued was then orphaned 44 min later by a SECOND restart inside the same 4h
    // window -- and Guard 0 refused the recovery, so 3,152 gradeable intraday signals were never
    // closed. One make-up per missed run was the wrong invariant; the real risk is an UNBOUNDED
    // loop, so the counter is what carries the protection the hard-stop provided.
    //
    // The counter lives in the make-up's own data, so it survives the worker that died. The
    // dl-retrain-weekly cascade is still stopped -- after MAX_ORPHAN_REQUEUE_GENERATIONS
    // attempts it alerts and stops, instead of looping for as many boots as the VM survives.
    const generation = typeof orphan.data?.orphanRequeueGeneration === 'number'
      ? orphan.data.orphanRequeueGeneration
      : 0;
    if (orphan.data?.orphanRequeue === true && generation >= MAX_ORPHAN_REQUEUE_GENERATIONS) {
      console.warn(
        `[QUEUE] ${queue.name}: orphaned ${name} has died ${generation}x as a make-up -- not ` +
        `requeueing again (investigate before its next scheduled slot).`);
      void alertOrphanedJob(queue.name, name, startedAt, false,
        `make-up died ${generation}x; retry budget exhausted`);
      return false;
    }

    // Guard 1: the regular schedule covers it soon. Must be a FUTURE fire: a stale past `next`
    // (a repeatable about to be replaced, the 2026-09-09 mover cron swap) must not suppress
    // the requeue -- "fires again at yesterday" covers nothing.
    try {
      const repeatables = await queue.getJobSchedulers();
      for (const r of repeatables) {
        if (r.name === name && typeof r.next === 'number' && r.next >= now &&
            r.next - now < ORPHAN_REQUEUE_SKIP_WINDOW_MS) {
          console.log(
            `[QUEUE] ${queue.name}: orphaned ${name} (predates this process) fires again on its ` +
            `regular schedule at ${new Date(r.next).toISOString()} -- not requeueing a make-up.`);
          return false;
        }
      }
    } catch { /* a queue that cannot list repeatables falls through to the other guards */ }

    // Guard 2: a make-up for this jobName is already active/waiting/delayed.
    try {
      const inFlight = await queue.getJobs(['active', 'waiting', 'delayed'], 0, -1, false);
      if (inFlight.some(j => j.name === name &&
          (j.data?.isCatchup === true || j.data?.orphanRequeue === true))) {
        console.log(
          `[QUEUE] ${queue.name}: orphaned ${name} already has a make-up run pending -- not ` +
          `requeueing a duplicate.`);
        return false;
      }
    } catch { /* if we cannot read the queue, leave the decision to the add below */ }

    // Guard 3: too old to be worth recomputing.
    if (startedAt && now - startedAt > ORPHAN_REQUEUE_MAX_AGE_MS) {
      console.warn(
        `[QUEUE] ${queue.name}: orphaned ${name} started ${Math.floor((now - startedAt) / 3_600_000)}h ` +
        `ago -- past the requeue horizon, alerting only.`);
      void alertOrphanedJob(queue.name, name, startedAt, false, 'stale beyond requeue horizon');
      return false;
    }

    // Guard 4: a heavy trainer's make-up must not land inside the session (see
    // HEAVY_MAKEUP_JOBS). Push it past the close rather than dropping it -- the run is still
    // wanted, just not while the intraday jobs need the slots and the RAM.
    const stagger = (_catchupSlot++) * CATCHUP_STAGGER_MS;
    const marketDeferMs = HEAVY_MAKEUP_JOBS.has(name) ? msUntilMarketCloseIST(now) : 0;
    const delay = stagger + marketDeferMs;
    if (marketDeferMs > 0) {
      console.warn(
        `[QUEUE] ${queue.name}: ${name} is a heavy job and NSE is open -- deferring its make-up ` +
        `${Math.round(marketDeferMs / 60_000)}min, to after the close.`);
    }
    await queue.add(name, {
      ...(orphan.data ?? {}),
      isCatchup: true,
      orphanRequeue: true,
      // Carries the ladder: each make-up that itself dies comes back with one more generation, so
      // Guard 0 can tell "restarted twice while deploying" (retry) from "this job kills the host
      // every time it runs" (stop and alert).
      orphanRequeueGeneration: generation + 1,
      requeuedFrom: orphan.id ?? null,
    }, {
      jobId: `${name}-orphan-requeue-${now}`,
      delay,
      attempts: 1,
      removeOnComplete: 10,
      removeOnFail: 10,
    });
    console.warn(
      `[QUEUE] ${queue.name}: REQUEUED make-up for orphaned job ${name} ` +
      `(worker died mid-run; fires in ${Math.round(delay / 60_000)}min) -- AF-20260909-06`);
    void alertOrphanedJob(queue.name, name, startedAt, true,
      `make-up queued with ${Math.round(delay / 60_000)}min stagger`);
    return true;
  } catch (err) {
    // Never let the make-up machinery fail the reclaim (and therefore the boot) itself.
    console.warn(`[QUEUE] ${queue.name}: could not requeue orphaned job ${name}:`, err);
    return false;
  }
}

/** Best-effort Telegram alert about a reclaimed orphan. Fire-and-forget: alerting is additive
 *  and must never break scheduling (sendMarkdownMessage itself is fully guarded, but the dynamic
 *  import and message construction are not -- hence this wrapper). */
async function alertOrphanedJob(
  queueName: string, jobName: string, startedAt: number | undefined, requeued: boolean,
  detail: string,
): Promise<void> {
  try {
    const ranMin = startedAt ? Math.round((Date.now() - startedAt) / 60_000) : null;
    const text = [
      '[ALERT] Orphaned job reclaimed after restart',
      `job: ${jobName} (queue ${queueName})`,
      ranMin !== null ? `was active ${ranMin}m before the worker died` : null,
      requeued ? `action: requeued make-up (${detail})` : `action: none (${detail})`,
    ].filter(Boolean).join('\n');
    const { telegramService } = await import('../telegramService');
    await telegramService.sendMarkdownMessage(text);
  } catch { /* alerting is additive; scheduling must not depend on it */ }
}

/**
 * Adds a repeatable BullMQ job, replacing any existing repeatable registration for the same
 * jobId/jobName, and queues an immediate one-off "catch-up" run if the schedule's last expected
 * fire time was missed (e.g. the process was down across it) — including the case where BullMQ
 * was already holding a not-yet-fired slot whose time has since passed, which a naive
 * remove+re-add would otherwise silently forfeit (`staleNextMissed` below).
 */
// Queues already checked for orphaned active jobs THIS boot, so a queue shared across several
// addJobWithCatchup call sites (multiple jobNames on one queue) is not re-scanned each time.
const RECLAIM_CHECKED = new WeakSet<Queue>();

export async function addJobWithCatchup(
  queue: Queue,
  jobName: string,
  data: any,
  opts: any = {}
) {
  // Reclaim BEFORE anything else, including the SCHEDULER_PAUSED early-return below: a paused
  // boot is exactly when a prior restart's zombie needs clearing, and this must cover every
  // queue in the codebase, not only ones built through registerRepeatableJob.
  //
  // addJobWithCatchup is the single scheduling chokepoint every queue calls (36 call sites, no
  // bypasses) -- unlike registerRepeatableJob, which only queues built through jobs/*.jobs.ts's
  // newer pattern go through. Found 2026-09-06: ml-daily-ops (built via a raw `new Queue()` /
  // `new Worker()` in queues.ts, the older pattern most queues still use) sat `active` for
  // 118+ minutes with the SAME job id across a restart that had just deployed the
  // registerRepeatableJob-only version of this fix, because ml-daily-ops never calls that
  // function. Putting the reclaim here instead covers every queue uniformly.
  if (!RECLAIM_CHECKED.has(queue)) {
    RECLAIM_CHECKED.add(queue);
    const orphans = await reclaimStaleActiveJobs(queue);
    for (const o of orphans) {
      console.warn(`[QUEUE] ${queue.name}: reclaimed orphaned job ${o.name} (id=${o.id}, was `
                 + `active ${o.ageMin}m across a restart) -- queue is free again`
                 + (o.requeued ? ', make-up requeued' : ', NOT requeued (see reclaim log)'));
    }
  }

  if (opts.repeat && (opts.repeat.pattern || opts.repeat.cron) && !opts.repeat.tz) {
    opts.repeat.tz = 'Etc/UTC';
  }

  const now = Date.now();
  // Job Schedulers, keyed by a stable id (AF-20261222-08). BullMQ 6 removed the legacy repeatable
  // API; on 5.x getJobSchedulers also lists the legacy entries, and removeJobScheduler deletes
  // them with their pending next run, so the first boot on this code converts every queue.
  const schedulerId = opts.jobId || jobName;
  const repeatables = await queue.getJobSchedulers();
  let staleNextMissed = false;
  for (const r of repeatables) {
    if (r.key === schedulerId || r.id === opts.jobId || r.name === jobName) {
      if (typeof r.next === 'number' && r.next < now) staleNextMissed = true;
      await queue.removeJobScheduler(r.key);
    }
  }

  // SCHEDULER_PAUSED takes the whole platform off its schedule for a controlled
  // one-job-at-a-time validation sweep, while leaving bharat-server (and therefore every
  // Worker) running so each job can still be enqueued by hand. It sits here, after the
  // removal loop and before the add, deliberately: clearing the repeatable is what stops the
  // cron firing, skipping the add is what stops it being re-registered, and returning before
  // the missed-schedule detector below is what stops the resume from queueing one catch-up per
  // paused job at once -- a paused window is indistinguishable from a long outage to that
  // detector, which is the duplicate-catch-up storm recorded 2026-08-30.
  if (process.env.SCHEDULER_PAUSED === '1') {
    // Removing the repeatable registration does NOT remove the delayed "next occurrence"
    // placeholder BullMQ already materialised from it. Found live 2026-09-05: repeatables
    // cleared, yet 10 delayed jobs remained across 8 queues and two were still due to fire
    // inside the paused window -- the pause did not actually hold. drain(true) covers
    // waiting + delayed; active is deliberately left alone so an in-flight job finishes.
    await queue.drain(true);
    // queue.name is included so the paused-boot log doubles as the authoritative
    // queue -> jobName map the sweep runner needs; parsing queues.ts for it statically would
    // drift the moment a registration moves.
    console.log(`[QUEUE] SCHEDULER_PAUSED=1 queue=${queue.name} job=${jobName} left unscheduled (repeatable cleared, queue drained, no catch-up queued)`);
    return;
  }

  if (!opts.repeat || (!opts.repeat.pattern && !opts.repeat.every && !opts.repeat.cron)) {
    await queue.add(jobName, data, opts);
    return;
  }

  const { repeat: _repeat, jobId: _jobId, ...templateOpts } = opts;
  // A scheduler with a bare `every` runs at once and keeps that phase; the legacy API ran on clock-aligned
  // slots. Without startDate every restart would fire all interval jobs together (AF-20261222-08).
  const { every, offset } = opts.repeat;
  const repeat = every && !offset
    ? { ...opts.repeat, startDate: (Math.floor(now / every) + 1) * every }
    : opts.repeat;
  await queue.upsertJobScheduler(schedulerId, repeat, { name: jobName, data, opts: templateOpts });

  try {
    // Regression 2026-08-29: a single combined getJobs(['completed','failed'], 0, 1) call was
    // used to find "the last run", but BullMQ interleaves statuses in that combined form in
    // whatever order it stores them, not by recency -- live for ml-weekly-retrain, it returned a
    // month-old FAILED job as "the last run" on a day the job had actually completed successfully
    // ~11 hours earlier, so every bharat-server restart concluded the weekly schedule was missed
    // and queued a redundant catch-up (three restarts in one afternoon, three catch-ups, which is
    // what starved exit_policy.py --train of its Python-subprocess slot budget). Query each status
    // separately (BullMQ returns newest-first within a single status) and take whichever of the
    // two is actually more recent -- neither a stale failure nor an absent history should shadow
    // a genuinely recent run of the other kind. Regression 2026-10-15: this must also filter the
    // retained rows by jobName; on shared queues a recent sibling is not evidence this job ran.
    const [completedJobs, failedJobs] = await Promise.all([
      // Shared queues (notably news-sentiment) retain several differently named jobs. Reading
      // only the queue's newest completion lets a recent sibling hide that THIS schedule was
      // missed. Retention is deliberately tiny at every caller (normally 3-5 per state), so
      // reading the retained set and filtering by name is both bounded and correct.
      queue.getJobs(['completed'], 0, -1, false),
      queue.getJobs(['failed'], 0, -1, false),
    ]);
    const matchingRunTimes = [...completedJobs, ...failedJobs]
      .filter((j): j is Job => Boolean(j) && j.name === jobName)
      .map(j => j.finishedOn ?? j.timestamp)
      .filter((t): t is number => typeof t === 'number');
    const lastRunTime = matchingRunTimes.length > 0 ? Math.max(...matchingRunTimes) : null;

    let missed = staleNextMissed;

    if (!missed && lastRunTime) {
      if (opts.repeat.pattern || opts.repeat.cron) {
        const pattern = opts.repeat.pattern || opts.repeat.cron;
        const parserOpts: any = { currentDate: new Date(now) };
        if (opts.repeat.tz) {
          parserOpts.tz = opts.repeat.tz;
        } else {
          parserOpts.utc = true;
        }
        const interval = CronExpressionParser.parse(pattern, parserOpts);
        const prevExpected = interval.prev().getTime();

        if (lastRunTime < prevExpected && prevExpected < now) {
          missed = true;
        }
      } else if (opts.repeat.every) {
        if (now - lastRunTime > opts.repeat.every) {
          missed = true;
        }
      }
    }

    if (missed) {
      // Guard against a second restart queuing a duplicate catchup while one from an earlier
      // restart is still in flight: getJobs(['completed','failed']) above only sees FINISHED
      // work, so a still-running (active/waiting/delayed) catchup from a prior restart is
      // invisible to the "missed" check -- a second restart minutes later independently
      // concludes "missed" too and queues its own. Confirmed live 2026-08-02/03: two
      // ml-weekly-retrain catchups ~30min apart from two restarts ran concurrently, and the
      // resulting resource contention made exit_policy.py --train time out on every attempt
      // that weekend (it has no dedicated timeout headroom for two full retrains competing for
      // the same 5-concurrent-Python-subprocess cap). Same risk for every other queue this
      // helper serves, not just ml-weekly-retrain, so the guard is generic.
      // Must match on data.isCatchup, not just name -- a repeatable job's own perpetually-
      // scheduled NEXT occurrence always sits in 'delayed' with this same jobName (that's how
      // BullMQ repeatables work), so a bare name match makes `alreadyPending` true forever and
      // this guard silently swallows every real catch-up permanently. Confirmed live 2026-08-09:
      // trendlyne-ratios-monthly missed its whole Sunday run and three separate restarts each
      // logged "already active/waiting/delayed -- skipping" against nothing but its own next-
      // Sunday placeholder. Only a job actually queued via the catch-up path below carries
      // isCatchup: true, so that's the correct signal for "a catch-up from an earlier restart
      // is still in flight" -- the thing this guard was actually built to detect.
      //
      // ALSO must match a currently-ACTIVE run of this jobName even without isCatchup: true --
      // the legitimate scheduled occurrence counts too, not just a prior catch-up. Without this,
      // a restart that lands while the real run is still executing (routine for a long job like
      // ml-daily-ops, observed 13:20->22:05 UTC in production) sees no *catchup* pending, "missed"
      // stays true, and queues a duplicate that -- since these queues run at concurrency:1 --
      // waits behind the live run and then re-executes the entire chain a second time same-day.
      // Confirmed live 2026-08-19: ml-daily-ops job_heartbeat showed two runs on 2026-08-18 (a
      // success at 14:50 UTC, a failure at 22:05 UTC on nse-bhavcopy-fetcher -- the second run's
      // late-night steps hit a bhavcopy date NSE hadn't published yet), and trendlyne-midweek (a
      // Tuesday-only job) queued three separate catch-ups on a single Wednesday, each burning
      // into its own finite per-session WAF request budget against the provider.
      const inFlight = await queue.getJobs(['active', 'waiting', 'delayed'], 0, -1, false);
      const activeNow = await queue.getJobs(['active'], 0, -1, false);
      const alreadyPending =
        activeNow.some(j => j.name === jobName) ||
        inFlight.some(j => j.name === jobName && j.data?.isCatchup === true);
      if (alreadyPending) {
        console.log(
          `[QUEUE] Job ${jobName} in ${queue.name} missed its scheduled run, but an instance ` +
          `is already active/waiting/delayed -- skipping duplicate catch-up.`,
        );
      } else {
        // A missed-slot catch-up honours the same placement rule as an orphan make-up (HEAVY_MAKEUP_JOBS).
        const marketDeferMs = HEAVY_MAKEUP_JOBS.has(jobName) ? msUntilMarketCloseIST(now) : 0;
        const delay = _catchupSlot++ * CATCHUP_STAGGER_MS + marketDeferMs;
        console.log(
          `[QUEUE] Job ${jobName} in ${queue.name} missed its scheduled run. ` +
          `Catch-up queued with a ${delay / 60_000}min delay` +
          (marketDeferMs > 0 ? ' (deferred past the NSE close).' : ' stagger.'),
        );
        const catchupOpts = { ...opts };
        delete catchupOpts.repeat;
        catchupOpts.jobId = `${opts.jobId || jobName}-catchup-${now}`;
        catchupOpts.delay = delay;
        await queue.add(jobName, { ...data, isCatchup: true }, catchupOpts);
      }
    }
  } catch (err) {
    console.warn(`[QUEUE] Failed to determine catch-up for ${jobName}:`, err);
  }
}

export interface RepeatableJobConfig {
  connection: any;
  queueName: string;
  /** Name of the job added to the queue (distinct from the queue name itself). */
  jobName: string;
  data?: any;
  repeat: { pattern: string } | { every: number };
  /** When set, the stored schedule is cleared and not re-added (the worker still runs a manual
   *  enqueue). For a job that can only fail in the current environment, e.g. a missing API key. */
  unscheduledReason?: string;
  /** Optional — matches addJobWithCatchup/BullMQ's own API. A few original call sites (e.g.
   *  confluence-compute/outcomes) never set one; the repeatable-cleanup loop still matches by
   *  jobName in that case, so omitting it is safe and must not be defaulted to an invented value. */
  jobId?: string;
  removeOnComplete?: number | { age?: number; count?: number };
  removeOnFail?: number | { age?: number; count?: number };
  attempts?: number;
  backoff?: { type: string; delay: number };
  processor: (job: Job) => Promise<any>;
  /** Passed to recordHeartbeat() and used in the standard `[QUEUE] <name> completed/failed`
   *  log lines. Matches the job's id in JOB_REGISTRY / MONITOR_SCRIPTS. */
  monitorName: string;
  concurrency: number;
  lockDuration: number;
  lockRenewTime?: number;
  stalledInterval?: number;
  maxStalledCount?: number;
  /** Optional extra logging fired after the standard completed log+heartbeat, for jobs whose
   *  original handler logged a detail from the processor's return value (e.g. agent-data-scientist's
   *  `grade`). Additive only — never replaces the standard log line or the heartbeat call. */
  onCompleted?: (result: any) => void;
  /** Same as onCompleted, fired after the standard failed log+heartbeat — for jobs whose
   *  original handler also updated other monitor ids on failure (e.g. outcome-resolver's
   *  outcome-resolver-5d/-15d/performance-tracker sub-states). Additive only. */
  onFailed?: (err: any) => void;
  /** recordHeartbeat() (job_heartbeat table, JOB_REGISTRY-driven lateness checks) by default.
   *  Several jobs instead use updateMonitorState() (monitoringService.ts, MONITOR_SCRIPTS-driven
   *  DB-freshness checks) — a genuinely different mechanism, not interchangeable, so this must be
   *  passed explicitly per job rather than defaulted or guessed. */
  monitorFn?: (name: string, status: 'success' | 'failed', detail?: string, durationMs?: number) => void;
  /** Wires the standard `.on('error', ...)` handler several jobs already had by hand: ignore
   *  benign lock-contention noise (stalled-lock race / "Missing lock"), log anything else as
   *  `[QUEUE] <monitorName> error: <message>`. Off by default — most jobs never had this handler
   *  at all, and adding it where the original had none would be a (harmless but real) behavior
   *  change: an extra 'error' listener on a Worker that previously had zero. */
  suppressLockErrors?: boolean;
}

/**
 * The standard shape repeated ~35 times in queues.ts's initQueues(): create the Queue, drop
 * any stale repeatable registration, register the (possibly-catch-up) repeatable job, create
 * the Worker, and wire completed/failed to a `[QUEUE] <name> completed/failed` log line plus
 * recordHeartbeat(). Only covers jobs using that standard pair of event handlers with no extra
 * log detail (job result fields, custom monitor mechanism, stalled/error handlers) — several
 * jobs in queues.ts (stock-refresh, ai-signals, technical-signals, nse-sync, ...) need those
 * and are not yet migrated onto this helper; do not force them through it as-is.
 */

/**
 * jobName -> monitorName, so a heartbeat is attributed to the JOB rather than to whichever
 * Worker happened to pick it up.
 *
 * registerRepeatableJob creates `new Worker(queueName, ...)` per call, so two schedules sharing
 * a queue (job-digest-daily at 22:50 IST and job-digest-morning at 08:15 IST) leave TWO workers
 * competing on it, each closing over its own cfg.monitorName. Which name a run recorded under
 * was therefore a race. Measured 2026-09-06: `job-digest-morning` had no job_heartbeat row at
 * all -- NEVER RUN in every status view -- while `job-digest` absorbed both schedules' outcomes.
 * digests.jobs.ts's own comment already stated the intent ("its OWN monitorName so job_heartbeat
 * tracks each schedule separately"); only the mechanism was missing.
 */
const MONITOR_NAME_BY_JOB = new Map<string, string>();

export function registerMonitorName(jobName: string, monitorName: string): void {
  MONITOR_NAME_BY_JOB.set(jobName, monitorName);
}

/** The registered monitor name for `jobName`, else `fallback` (ad-hoc and catch-up jobs). */
export function resolveMonitorName(jobName: string | undefined, fallback: string): string {
  return (jobName && MONITOR_NAME_BY_JOB.get(jobName)) || fallback;
}

/** Test-only: clear the registry between cases. */
export function __resetMonitorNames(): void {
  MONITOR_NAME_BY_JOB.clear();
}



/** Wall-clock ms at which THIS process started consuming queues. */
export const PROCESS_BOOTED_AT = Date.now();

/**
 * True when an `active` job cannot belong to this process, i.e. it was orphaned by a worker
 * that died mid-run.
 *
 * A pm2 restart kills the worker but leaves the job `active` in Redis until BullMQ's stalled
 * reclaim fires -- and the long-running queues set lockDuration to 24h precisely because the
 * work takes hours, so with concurrency: 1 the queue can be blocked for a day. The
 * duplicate-catch-up guard then correctly declines to queue a replacement ("an instance is
 * already active"), so the job silently does not run, and nothing in pm2 or getJobCounts
 * distinguishes it from a genuinely long run. Observed twice on 2026-09-06.
 *
 * Keyed on process start, NOT on an age threshold: a three-hour-old job is healthy if this
 * process has been up four hours and definitely orphaned if it has been up thirty seconds.
 * Elapsed time cannot tell those apart; provenance can.
 */
export function isStaleActiveJob(job: { processedOn?: number | null }, bootedAt: number): boolean {
  return typeof job?.processedOn === 'number' && job.processedOn < bootedAt;
}

/**
 * Fail any `active` job this process could not have started, freeing its queue on boot.
 * Returns the jobs it reclaimed, so the caller can log what it found.
 */
export async function reclaimStaleActiveJobs(queue: any, bootedAt = PROCESS_BOOTED_AT) {
  const reclaimed: Array<{ name: string; id: string; ageMin: number; requeued?: boolean }> = [];
  let active: any[] = [];
  try {
    active = await queue.getJobs(['active'], 0, 50);
  } catch {
    return reclaimed;   // a queue we cannot read is not worth failing boot over
  }
  for (const job of active) {
    if (!isStaleActiveJob(job, bootedAt)) continue;
    const ageMin = Math.round((Date.now() - (job.processedOn ?? Date.now())) / 60_000);
    try {
      await job.moveToFailed(
        new Error(`orphaned: worker exited mid-run; job predates this process (active ${ageMin}m)`),
        '0', true,
      );
      // AF-20260909-06: freeing the queue used to be all this did -- the failed orphan's fresh
      // finishedOn also masked it from the missed-slot detector, so the work was simply lost.
      // Requeue a guarded make-up run (see requeueOrphanedJob) and record the outcome.
      const requeued = await requeueOrphanedJob(queue, job);
      reclaimed.push({ name: job.name, id: String(job.id), ageMin, requeued });
    } catch { /* another instance may have reclaimed it first */ }
  }
  return reclaimed;
}


export async function registerRepeatableJob(
  cfg: RepeatableJobConfig,
): Promise<{ queue: Queue; worker: Worker }> {
  const queue = new Queue(cfg.queueName, { connection: cfg.connection });

  // Free any job orphaned by a worker that died mid-run (a pm2 restart, a crash). These queues
  // set lockDuration to 24h because the work legitimately takes hours, so BullMQ's stalled
  // reclaim will not free them for a day -- during which concurrency: 1 blocks the queue and
  // the duplicate-catch-up guard correctly refuses a replacement, so the job silently does not
  // run. Hit twice on 2026-09-06. See isStaleActiveJob for why this keys on process start
  // rather than job age.
  const orphans = await reclaimStaleActiveJobs(queue);
  for (const o of orphans) {
    console.warn(`[QUEUE] ${cfg.queueName}: reclaimed orphaned job ${o.name} (id=${o.id}, was `
               + `active ${o.ageMin}m across a restart) -- queue is free again`
               + (o.requeued ? ', make-up requeued' : ', NOT requeued (see reclaim log)'));
  }

  const repeatables = await queue.getJobSchedulers();
  const toRemove = cfg.unscheduledReason
    ? repeatables.filter(r => r.name === cfg.jobName)
    : repeatables;
  for (const r of toRemove) {
    await queue.removeJobScheduler(r.key);
  }

  if (cfg.unscheduledReason) {
    const disabledKeys = new Set(toRemove.map(r => r.key));
    const delayed = await queue.getJobs(['delayed'], 0, -1);
    for (const job of delayed) {
      if (job.name === cfg.jobName && job.repeatJobKey && disabledKeys.has(job.repeatJobKey)) {
        await job.remove();
      }
    }
    console.log(`[QUEUE] ${cfg.queueName}: ${cfg.jobName} left unscheduled -- ${cfg.unscheduledReason}`);
  } else {
    await addJobWithCatchup(queue, cfg.jobName, cfg.data ?? {}, {
      repeat: cfg.repeat,
      jobId: cfg.jobId,
      removeOnComplete: cfg.removeOnComplete,
      removeOnFail: cfg.removeOnFail,
      attempts: cfg.attempts,
      backoff: cfg.backoff,
    });
  }

  // BullMQ's Worker constructor validates several of its options (observed live:
  // maxStalledCount specifically throws "must be greater or equal than 0") rather than
  // treating an explicit `undefined` the same as an omitted key and falling back to its own
  // internal default. Most callers of registerRepeatableJob don't set lockRenewTime/
  // stalledInterval/maxStalledCount at all, so passing them through unconditionally (as
  // `undefined`) broke the Worker constructor for every one of those jobs -- and because
  // this all happens inside initQueues()'s single try block, one bad Worker construction
  // took down BullMQ initialization for the ENTIRE server (confirmed live: a restart on
  // 2026-08-03 fell back to setInterval-only mode for every scheduled job, not just the
  // one whose config happened to omit these fields). Only include a key when the caller
  // actually set it, so BullMQ's own defaults apply otherwise.
  const workerOpts: any = {
    connection: cfg.connection,
    concurrency: cfg.concurrency,
    lockDuration: cfg.lockDuration,
  };
  if (cfg.lockRenewTime !== undefined) workerOpts.lockRenewTime = cfg.lockRenewTime;
  if (cfg.stalledInterval !== undefined) workerOpts.stalledInterval = cfg.stalledInterval;
  if (cfg.maxStalledCount !== undefined) workerOpts.maxStalledCount = cfg.maxStalledCount;

  registerMonitorName(cfg.jobName, cfg.monitorName);

  const worker = new Worker(cfg.queueName, cfg.processor, workerOpts);

  const monitor = cfg.monitorFn ?? recordHeartbeat;

  worker.on('completed', (job, result) => {
    const mName = resolveMonitorName(job?.name, cfg.monitorName);
    console.log(`[QUEUE] ${mName} completed`);
    // duration_ms (2026-09-04): BullMQ already stamps processedOn when the worker picked the
    // job up, free for the taking here -- no new bookkeeping needed.
    const durationMs = job.processedOn ? Date.now() - job.processedOn : undefined;
    // A skip is not a success: stamping one erases the day's real failures. The four jobs fixed
    // for this in 2026-08-12 each hand-rolled this guard in queues.ts's own completed handlers;
    // every job routed through THIS helper was still missing it. Skip paths return
    // { skipped: true } and must leave the heartbeat (and onCompleted's result logging) alone.
    const r = result as {
      skipped?: boolean;
      success?: boolean;
      failedSteps?: string[];
      monitorAlreadyRecorded?: boolean;
    } | null | undefined;
    if (r?.skipped) return;
    // StepTracker has already persisted both the parent verdict and its measured duration.
    // Writing again here creates two job_run_history rows for one BullMQ execution and doubles
    // its contribution to the digest's failure-rate calculation. Keep onCompleted semantics,
    // but leave the single-writer parent monitor alone.
    if (r?.monitorAlreadyRecorded) {
      cfg.onCompleted?.(result);
      return;
    }
    // Sibling bug, same shape (ml-promotion-gate-review, 2026-08-19): a processor that already
    // tracks its own internal steps via StepTracker and returns { success, failedSteps } (the
    // ml-daily-ops/ml-weekly-retrain pattern, hand-rolled outside this helper specifically to
    // avoid this) must not have that verdict overwritten by a blanket 'success' either -- the
    // exact ACTION_ITEMS #16 bug this repo already fixed once for those two jobs, generalized so
    // any FUTURE job wired through this shared helper doesn't have to bypass it to get the fix.
    // Strict `=== false` (not falsy) so a processor that never reports success/failedSteps at
    // all -- every existing caller, today -- keeps behaving exactly as before.
    if (r?.success === false) {
      monitor(mName, 'failed',
        r.failedSteps?.length ? `${r.failedSteps.length} step(s) failed: ${r.failedSteps.join(', ')}` : undefined,
        durationMs);
      cfg.onCompleted?.(result);
      return;
    }
    monitor(mName, 'success', undefined, durationMs);
    cfg.onCompleted?.(result);
  });
  worker.on('failed', (job, err) => {
    const fName = resolveMonitorName(job?.name, cfg.monitorName);
    console.error(`[QUEUE] ${fName} failed:`, err?.message);
    const durationMs = job?.processedOn ? Date.now() - job.processedOn : undefined;
    monitor(fName, 'failed', err?.message, durationMs);
    cfg.onFailed?.(err);
  });
  if (cfg.suppressLockErrors) {
    worker.on('error', (err) => {
      if (isBenignLockError(err)) return;
      console.error(`[QUEUE] ${cfg.monitorName} error:`, err.message);
    });
  }

  return { queue, worker };
}
