/**
 * Combines the two existing freshness signals — cron-aware job_heartbeat lateness
 * (jobHeartbeat.ts, for pure-BullMQ queues) and MONITOR_SCRIPTS/getSystemStatus
 * (monitor.router.ts, for the 20 Python-engine entries with real DB-freshness checks) —
 * into one Telegram watchdog + daily digest. Both sources are checked in real time by the
 * 15-minute watchdog (checkAndAlertLateJobs + checkAndAlertStaleScripts), in addition to
 * appearing in the once-daily digest. Deliberately does not introduce a third job registry:
 * see docs/superpowers/specs/2026-07-02-job-monitoring-telegram-alerts-design.md. [removed 2026-10-03; see git history]
 */
import fs from 'fs';
import path from 'path';
import { CronExpressionParser } from 'cron-parser';
import {
  getLateJobs,
  getLostSessionJobs,
  wasAlreadyAlerted,
  markAlerted,
  getRecentTradingSessions,
  isDeliberatelyIdleOccurrence,
  isJobSupposedToRunOnDate,
  hasOccurrenceOnIstDate,
  istDateStr,
  patternsAreWeekdayOnly,
  describeCadence,
} from './jobHeartbeat';
import { JOB_REGISTRY } from './jobRegistry';
import { chatbotPm2Status } from './chatbotPm2Status';
import { getSystemStatus } from './routers/monitor.router';
import { telegramService, sanitizeMarkdown } from './telegramService';
import { dbGet, dbRun, dbAll } from './dbAsync';
import { runDataQualityChecks, getLatestDataQualityResults } from './dataQualityChecks';
import { recoverPgStatsIfReset } from './pgStatsRecovery';
import log from './logger';
import { overdueRows } from '../../scripts/checkFindingsLedger.mjs';

// Needs a minimum sample so a job with 1 failure out of 2 runs doesn't false-positive.
const FAIL_RATE_WARN = 0.25;
const MIN_RUNS_FOR_FAIL_RATE = 5;

// These are the only parents proven to have received a second history row from both
// StepTracker.finish() and registerRepeatableJob's completed handler. Keep the historical
// cleanup deliberately narrow: high-frequency jobs such as news-sentiment can legitimately
// finish two independent runs inside one second.
const DOUBLE_RECORDED_STEP_JOBS_SQL =
  "'confluence-outcomes', 'outcome-resolver', 'quant-scoring', " +
  "'screener-performance', 'nse-sync', 'dl-macro-fetch'";

/** job-runtime-audit (2026-08-19) found ml-daily-ops failing ~49% of runs and traced it to
 *  addJobWithCatchup queuing a duplicate full pipeline run behind the still-active real one on
 *  restart -- fixed in registerJob.ts, but nothing was watching for this SHAPE of problem
 *  recurring (here or in any other job routed through the same helper). These two checks are
 *  the deterministic, dailyable slice of that audit; the reasoning-heavy part (root-causing a
 *  new pattern) still needs an actual /job-runtime-audit pass by hand.
 *
 *  Rewritten 2026-09-02 to read job_run_history over a rolling 7-day window instead of
 *  job_heartbeat's LIFETIME run_count/fail_count: the lifetime ratio reported long-repaired
 *  jobs as currently failing (2026-09-01 digest showed deploy-drift "failing 25% (186/737)" —
 *  a job decommissioned 2026-08-28 with zero runs since — and stock-scoring/unified-ranker/
 *  data-quality-daily all at ~30% off failures mostly weeks old). job_run_history rows exist
 *  per actual run (job_name/status/ran_at), so removed jobs drop out of the window naturally
 *  and the percentage means "is this job failing NOW". */
export async function getJobFailRateFlags(): Promise<string[]> {
  const rows = await dbAll<{ job_name: string; total: number; fails: number; latest_status: string; last_two_failed?: boolean }>(
    `WITH ordered AS (
       SELECT job_name, status, ran_at,
              LAG(ran_at) OVER (PARTITION BY job_name ORDER BY ran_at) AS prev_ran_at,
              LAG(status) OVER (PARTITION BY job_name ORDER BY ran_at) AS prev_status
       FROM job_run_history
       WHERE ran_at > now() - interval '7 days'
     ), deduped AS (
       SELECT job_name, status, ran_at
     FROM ordered
     WHERE prev_ran_at IS NULL
          OR job_name NOT IN (${DOUBLE_RECORDED_STEP_JOBS_SQL})
          OR ran_at - prev_ran_at > interval '1 second'
          OR status IS DISTINCT FROM prev_status
     )
     SELECT job_name,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status <> 'success') AS fails,
            (ARRAY_AGG(status ORDER BY ran_at DESC))[1] AS latest_status,
            ((ARRAY_AGG(status ORDER BY ran_at DESC))[1] <> 'success'
              AND (ARRAY_AGG(status ORDER BY ran_at DESC))[2] <> 'success'
              AND (ARRAY_AGG(ran_at ORDER BY ran_at DESC))[1] - (ARRAY_AGG(ran_at ORDER BY ran_at DESC))[2]
                  > interval '1 hour') AS last_two_failed
     FROM deduped
     GROUP BY job_name
     HAVING COUNT(*) >= 2`,
  );
  // A once-per-weekday job has at most 5 rows in 7 days and misses the 5-run floor after any holiday,
  // so below the floor only two consecutive failures count (screener-performance failed 11-11 and
  // 11-12 with 4 runs in the window and no digest said so, AF-20261113-21). The two must be over an
  // hour apart: a retry burst inside one incident is not two failed runs.
  return rows
    .filter(r => r.total < MIN_RUNS_FOR_FAIL_RATE ? r.last_two_failed === true : r.fails / r.total > FAIL_RATE_WARN)
    .map(r => r.total < MIN_RUNS_FOR_FAIL_RATE
      ? `📉 \`${sanitizeMarkdown(r.job_name)}\` failed its last 2 runs (${r.fails}/${r.total} runs failed in the trailing 7d)`
      : r.latest_status === 'success'
      ? `📈 \`${sanitizeMarkdown(r.job_name)}\` latest run recovered; ${r.fails}/${r.total} earlier runs failed in the trailing 7d (${Math.round(100 * r.fails / r.total)}%)`
      : `📉 \`${sanitizeMarkdown(r.job_name)}\` failing ${Math.round(100 * r.fails / r.total)}% of runs (${r.fails}/${r.total}, last 7d)`);
}

const PENDING_LINE_MARK = '— pending (scheduled later today)';
const PENDING_COLLAPSE_MIN = 8;

/** The morning digest runs before most jobs have, so nearly every line read "pending" and buried the
 *  few that mattered (57 of 64 on 2026-11-13). Past a handful, fold the pending lines into one count;
 *  every line with a real status (succeeded, late, awaiting grace) is kept as is. */
export function collapsePendingRunSheet(lines: string[]): string[] {
  const pending = lines.filter(l => l.includes(PENDING_LINE_MARK));
  if (pending.length < PENDING_COLLAPSE_MIN) return lines;
  return [...lines.filter(l => !l.includes(PENDING_LINE_MARK)), `🕒 ${pending.length} more jobs scheduled later today, not yet due`];
}

/** Counts suspiciously clustered REAL catch-up queuings (not the already-deduped "skipping
 * duplicate" path). Two catch-ups hours apart can be two distinct process outages; only two
 * inside one 30-minute restart window are evidence that one missed slot was detected twice. */
function getRecentCatchupCounts(now: Date): Map<string, number> {
  const logDir = path.join(process.cwd(), 'logs');
  const events = new Map<string, Array<number | null>>();
  const windowStart = now.getTime() - 86_400_000;
  for (const d of [now, new Date(now.getTime() - 86_400_000)]) {
    let text: string;
    try {
      text = fs.readFileSync(path.join(logDir, `app-${d.toISOString().slice(0, 10)}.log`), 'utf8');
    } catch {
      continue; // log rotated away or not yet created -- not an error
    }
    for (const line of text.split('\n')) {
      let message = line;
      let eventTime: number | null = null;
      try {
        const parsed = JSON.parse(line);
        if (typeof parsed?.message === 'string') message = parsed.message;
        const rawTime = parsed?.timestamp ?? parsed?.time;
        const timestamp = rawTime ? Date.parse(rawTime) : Number.NaN;
        if (Number.isFinite(timestamp)) eventTime = timestamp;
      } catch { /* legacy/plain-text line: count conservatively, without time bucketing */ }
      const m = message.match(/Job (\S+) in \S+ missed its scheduled run\. Catch-up queued/);
      if (!m) continue;
      if (eventTime !== null && (eventTime < windowStart || eventTime > now.getTime())) continue;
      const jobEvents = events.get(m[1]) ?? [];
      jobEvents.push(eventTime);
      events.set(m[1], jobEvents);
    }
  }
  const suspicious = new Map<string, number>();
  const sameOutageWindowMs = 30 * 60_000;
  for (const [job, times] of events) {
    const unknownTimes = times.filter(t => t === null).length;
    const knownTimes = times.filter((t): t is number => t !== null).sort((a, b) => a - b);
    let largestCluster = unknownTimes;
    let left = 0;
    for (let right = 0; right < knownTimes.length; right++) {
      while (knownTimes[right] - knownTimes[left] > sameOutageWindowMs) left++;
      largestCluster = Math.max(largestCluster, right - left + 1);
    }
    if (largestCluster > 1) suspicious.set(job, largestCluster);
  }
  return suspicious;
}

/**
 * True when the platform has been deliberately taken off its schedule.
 *
 * Must match `registerJob.ts`'s own gate exactly (`=== '1'`). If the two ever disagree the
 * platform can end up half-paused -- jobs unscheduled while the watchdog still alerts on them,
 * or the reverse -- which is worse than either state alone.
 */
export function schedulerIsPaused(): boolean {
  return process.env.SCHEDULER_PAUSED === '1';
}

/**
 * Filters the late list down to what is worth alerting a human about.
 *
 * A deliberately-unscheduled job is not late. SCHEDULER_PAUSED clears every repeatable and
 * drains every queue, so getLateJobs() -- which asks "what has missed its cron slot" -- returns
 * essentially the whole registry, and the watchdog then sent one "Job running late" Telegram per
 * critical job every 15 minutes for the length of the pause. Measured live 2026-09-05, that was
 * the mechanical cause of the delay/miss alerts being investigated: the jobs were fine, they had
 * been switched off on purpose, and the alerting layer was never told.
 *
 * Deliberately NOT a blanket mute -- the caller reports the pause itself once instead, so a
 * pause is visible rather than a blind spot.
 */
export function lateJobsToAlert<T>(late: T[]): T[] {
  return schedulerIsPaused() ? [] : late;
}

export async function checkAndAlertLateJobs(now: Date = new Date()): Promise<void> {
  const allLate = await getLateJobs(now);
  const late = lateJobsToAlert(allLate);
  if (schedulerIsPaused()) {
    // One line, not one Telegram per job: the pause stays visible without a 15-minute alert
    // storm about jobs that were switched off on purpose.
    console.log(`[WATCHDOG] SCHEDULER_PAUSED=1 — suppressing ${allLate.length} late-job alert(s); ` +
                `jobs are deliberately unscheduled, not late.`);
    return;
  }
  const registryByName = new Map(JOB_REGISTRY.map(j => [j.jobName, j]));

  for (const item of late) {
    const entry = registryByName.get(item.job);
    if (!entry?.critical) continue;
    if (await wasAlreadyAlerted(item.job, item.expectedAt)) continue;

    // Wrapped in backticks (inline code), but the message-level entity is still unbalanced if
    // the error text itself contains a stray backtick/underscore/asterisk -- sanitize regardless.
    const errorLine = item.lastError ? `\nLast error: \`${sanitizeMarkdown(item.lastError.slice(0, 300))}\`` : '';
    // Cadence label so "5.2h late" on a weekly/monthly job doesn't read the same as 5.2h late
    // on a daily one -- display only, `item` is already `isJobSupposedToRunOnDate`-filtered.
    const cadence = entry ? ` (${describeCadence(entry)})` : '';
    const text = `⚠️ *Job running late*: \`${sanitizeMarkdown(item.label)}\`${cadence}\nExpected by ~${item.expectedAt.toISOString()} (${item.hoursLate}h late)${errorLine}`;
    await telegramService.sendMarkdownMessage(text);
    await markAlerted(item.job, item.expectedAt.getTime());
  }
}

/** One message on a closed day naming what the last session lost: nothing retries it before the next session. */
export async function checkAndAlertLostSession(now: Date = new Date()): Promise<void> {
  if (schedulerIsPaused()) return;
  const lost = [];
  for (const j of await getLostSessionJobs(now)) {
    if (!(await wasAlreadyAlerted(j.job, j.expectedAt))) lost.push(j);
  }
  if (!lost.length) return;
  const text = [
    `⚠️ *Last session's jobs were lost* (${istDateStr(lost[0].expectedAt.getTime())})`,
    ...lost.map(j => `• \`${sanitizeMarkdown(j.label)}\`: ${j.ran ? 'ran but failed' : 'did not run'}`),
    'They are not retried while the market is closed. Repair before the next session: "Repairing a lost session" in `docs/agent-operations.md`.',
  ].join('\n');
  if (!(await telegramService.sendMarkdownMessage(text))) return;
  for (const j of lost) await markAlerted(j.job, j.expectedAt.getTime());
}

/**
 * Real-time counterpart to the daily digest's "ML/data engines" section: alerts
 * immediately (next 15-min poll) when a critical MONITOR_SCRIPTS entry goes stale or
 * failed, instead of waiting for the once-daily digest. Scripts don't have a cron
 * "expected fire time" the way JOB_REGISTRY jobs do, so dedupe by calendar day (UTC)
 * instead — reusing wasAlreadyAlerted/markAlerted's existing last_alert_sent_at column
 * with the start of today as the "occurrence" key means at most one alert per script per
 * day, keyed by MONITOR_SCRIPTS id (which never collides with a JOB_REGISTRY jobName).
 */
export async function checkAndAlertStaleScripts(now: Date = new Date()): Promise<void> {
  const startOfToday = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const statuses = await getSystemStatus(now, { withStats: false });
  for (const s of statuses) {
    if (!s.critical) continue;
    if (s.runState !== 'stale' && s.runState !== 'failed') continue;
    // A probe that errored leaves only an old stored stamp, so "stale" there means "could not look",
    // not "did not run": do not page on it (AF-20261113-22).
    if ((s as { probeFailed?: boolean }).probeFailed) {
      console.warn(`[MONITOR] not alerting on '${s.id}': its freshness probe failed`);
      continue;
    }
    if (await wasAlreadyAlerted(s.id, startOfToday)) continue;

    const errorLine = s.error ? `\nLast error: \`${sanitizeMarkdown(String(s.error).slice(0, 300))}\`` : '';
    const lastAt = s.runState === 'failed' ? s.lastFailureAt ?? s.lastRunAt : s.lastRunAt;
    const lastLabel = s.runState === 'failed' ? 'Last failure' : 'Last run';
    const text = `⚠️ *Critical engine ${s.runState}*: \`${sanitizeMarkdown(s.label)}\`\n${lastLabel}: ${lastAt ?? 'never'}${errorLine}`;
    await telegramService.sendMarkdownMessage(text);
    await markAlerted(s.id, startOfToday.getTime());
  }
}

/**
 * Data-quality counterpart to checkAndAlertStaleScripts: MONITOR_SCRIPTS/JOB_REGISTRY only
 * know whether a job *ran*; dataQualityChecks.ts asks whether what it wrote is actually
 * correct/complete (see that module's header for the class of bug this exists to catch).
 * This is the only place that actually re-runs the checks (buildDailyDigest below just
 * reads what this already persisted) — dedupes alerts by calendar day (UTC) the same way,
 * reusing markAlerted/wasAlreadyAlerted keyed by check id, so a persistently-failing check
 * pages once per day, not every 15 minutes.
 */
export async function checkAndAlertDataQuality(now: Date = new Date()): Promise<void> {
  const startOfToday = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const results = await runDataQualityChecks(now, { reuseRecentPasses: true });
  for (const r of results) {
    if (!r.critical) continue;
    if (r.status !== 'fail' && r.status !== 'error') continue;
    if (await wasAlreadyAlerted(r.id, startOfToday)) continue;

    const icon = r.status === 'error' ? '⛔' : '🚨';
    // r.detail routinely embeds raw snake_case table names (e.g. "mf_sector_allocation is
    // empty") -- the underscores are unbalanced Markdown entities to Telegram's legacy
    // parser and silently killed the whole message (confirmed live 2026-08-04, 08:40 IST,
    // matching this check's own cron).
    const text = `${icon} *Data quality ${r.status}*: \`${sanitizeMarkdown(r.label)}\`\n${sanitizeMarkdown(r.detail)}`;
    await telegramService.sendMarkdownMessage(text);
    await markAlerted(r.id, startOfToday.getTime());
  }
}

const DIGEST_STATE_KEY = 'job_digest_last_state';

interface DailyJobRunSummary {
  job_name: string;
  total: number | string;
  successes: number | string;
  failures: number | string;
  last_status: string;
  last_ran_at: string | Date;
  last_error: string | null;
}

async function getDailyJobRunSummaries(now: Date): Promise<Map<string, DailyJobRunSummary>> {
  const istDate = istDateStr(now.getTime());
  const start = new Date(`${istDate}T00:00:00+05:30`);
  const end = new Date(start.getTime() + 86_400_000);
  const rows = await dbAll<DailyJobRunSummary>(
    `/* daily-job-run-sheet */
     WITH ordered AS (
       SELECT job_name, status, ran_at, error,
              LAG(ran_at) OVER (PARTITION BY job_name ORDER BY ran_at) AS prev_ran_at,
              LAG(status) OVER (PARTITION BY job_name ORDER BY ran_at) AS prev_status
       FROM job_run_history
       WHERE ran_at >= ? AND ran_at < ?
     ), deduped AS (
       SELECT job_name, status, ran_at, error
       FROM ordered
       WHERE prev_ran_at IS NULL
          OR job_name NOT IN (${DOUBLE_RECORDED_STEP_JOBS_SQL})
          OR ran_at - prev_ran_at > interval '1 second'
          OR status IS DISTINCT FROM prev_status
     )
     SELECT job_name,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status = 'success') AS successes,
            COUNT(*) FILTER (WHERE status <> 'success') AS failures,
            (ARRAY_AGG(status ORDER BY ran_at DESC))[1] AS last_status,
            MAX(ran_at) AS last_ran_at,
            (ARRAY_AGG(error ORDER BY ran_at DESC))[1] AS last_error
       FROM deduped
      GROUP BY job_name`,
    [start.toISOString(), end.toISOString()],
  );
  return new Map(rows.map(row => [row.job_name, row]));
}

function scheduledSlotHasElapsed(
  entry: { cronPattern?: string; everyMs?: number },
  now: Date,
): boolean {
  if (entry.everyMs) return true;
  if (!entry.cronPattern) return false;
  try {
    const previous = CronExpressionParser.parse(entry.cronPattern, {
      currentDate: now,
      tz: 'Etc/UTC',
    }).prev().toDate();
    return istDateStr(previous.getTime()) === istDateStr(now.getTime());
  } catch {
    return true;
  }
}

function dailyRunSheetLine(
  entry: { jobName: string; label: string; cronPattern?: string; everyMs?: number },
  summary: DailyJobRunSummary | undefined,
  late: { hoursLate: number; lastError: string | null } | undefined,
  now: Date,
): string {
  const label = sanitizeMarkdown(entry.label);
  if (late) {
    const delay = late.hoursLate >= 1
      ? `${late.hoursLate}h late`
      : `${Math.max(1, Math.round(late.hoursLate * 60))}m late`;
    return `❌ ${label} — late/missed (${delay})`;
  }
  if (!summary) {
    return scheduledSlotHasElapsed(entry, now)
      ? `⏳ ${label} — awaiting completion (within grace)`
      : `🕒 ${label} — pending (scheduled later today)`;
  }

  const successes = Number(summary.successes) || 0;
  const failures = Number(summary.failures) || 0;
  if (summary.last_status !== 'success') {
    const detail = summary.last_error ? `: ${sanitizeMarkdown(summary.last_error).slice(0, 140)}` : '';
    return `❌ ${label} — failed so far (${failures} failed, ${successes} succeeded)${detail}`;
  }
  if (failures > 0) return `✅ ${label} — recovered (${failures} failed, ${successes} succeeded)`;
  return `✅ ${label} — succeeded (${successes} run${successes === 1 ? '' : 's'})`;
}

async function loadDigestState(): Promise<Record<string, string>> {
  try {
    const row = await dbGet<{ value: string }>('SELECT value FROM app_settings WHERE key = ?', [DIGEST_STATE_KEY]);
    return row?.value ? JSON.parse(row.value) : {};
  } catch {
    return {};
  }
}

async function saveDigestState(state: Record<string, string>): Promise<void> {
  try {
    await dbRun(
      'INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
      [DIGEST_STATE_KEY, JSON.stringify(state)],
    );
  } catch (err) {
    console.warn('[WATCHDOG] saveDigestState failed:', (err as Error).message);
  }
}

const scriptIcon = (state: string) => state === 'success' ? '✅' : state === 'stale' ? '⚠️' : state === 'failed' ? '❌' : '⏳';
const dqIcon = (state: string) => state === 'pass' ? '✅' : state === 'warn' ? '⚠️' : state === 'fail' ? '❌' : '⛔';

/**
 * Incremental digest: instead of re-listing all ~45 tracked jobs every time (mostly unchanged
 * day to day, and noisy to read on Telegram), this reports (1) whatever is CURRENTLY a problem
 * (late/stale/failed/data-quality-fail — so nothing silently persists unmentioned), (2) whatever
 * CHANGED state since the last time the digest ran (recoveries and new problems), and (3) a
 * one-line count of everything else that's healthy and unchanged. State is persisted in
 * app_settings so the next run can diff against it. Data-quality results are read via
 * getLatestDataQualityResults() (already kept fresh by checkAndAlertDataQuality's 15-min poll)
 * rather than re-run here, so the digest doesn't duplicate that DB work or its persistence.
 */
function ledgerRecheckLines(now: Date): string[] {
  try {
    const ledger = String(fs.readFileSync(path.join(process.cwd(), 'docs/audit-findings.md'), 'utf8'));
    const due: { id: string; recheck: string; study?: string }[] = overdueRows(ledger, istDateStr(now.getTime()));
    // Studies are never cut off: behind ten older rows one could fall due unseen (owner, 2027-01-02).
    const studies = due.filter(r => r.study);
    const rest = due.filter(r => !r.study);
    return [
      ...(studies.length ? ['', `*Studies due (${studies.length}):*`,
        ...studies.map(r => `🔬 ${sanitizeMarkdown(r.study!)} (\`${r.id}\`, since ${r.recheck})`)] : []),
      ...(rest.length ? ['', `*Ledger rows due for recheck (${rest.length}):*`,
        ...rest.slice(0, 10).map(r => `📌 \`${r.id}\` since ${r.recheck}`)] : []),
      ...(rest.length > 10 ? [`and ${rest.length - 10} more`] : []),
    ];
  } catch (err) {
    console.warn('[WATCHDOG] could not read the findings ledger:', (err as Error).message);
    return [];
  }
}

export async function buildDailyDigest(now: Date = new Date()): Promise<string> {
  const late = await getLateJobs(now);
  const lateByName = new Map(late.map(l => [l.job, l]));
  // The re-ingest skips itself while the owner keeps the chatbot stopped, so it never succeeds and would read
  // "late" every day. Only an explicit 'stopped' counts: a crashed or unreadable chatbot is still late.
  const chatbotOff = lateByName.has('chatbot-reingest') && await chatbotPm2Status() === 'stopped';
  if (chatbotOff) lateByName.delete('chatbot-reingest');
  const scheduledRegistry = JOB_REGISTRY.filter(j => j.cronPattern || j.everyMs);
  const eventDriven = JOB_REGISTRY.filter(j => !j.cronPattern && !j.everyMs);
  const scriptStatuses = await getSystemStatus(now, { withStats: false });
  const dqResults = await getLatestDataQualityResults();

  // Holiday context (2026-09-14): on a closed-session weekday the whole skip family was
  // planned to idle, so "nothing changed / all on schedule" reads as alarming silence unless
  // the reader knows why. Judged with the SAME window getLateJobs() used (cached), so the
  // banner and the lateness verdicts can never disagree.
  const sessions = await getRecentTradingSessions(now).catch(() => null);
  const isTradingHolidayToday = isDeliberatelyIdleOccurrence(now, sessions);

  // Filter registry jobs to ONLY those supposed to run on this IST date
  const todaysScheduledJobs = scheduledRegistry.filter(j => isJobSupposedToRunOnDate(j, now, isTradingHolidayToday));
  const dailyRuns = await getDailyJobRunSummaries(now);
  const runSheet = todaysScheduledJobs.map(j => chatbotOff && j.jobName === 'chatbot-reingest'
    ? `⏸️ ${j.label} — switched off (the chatbot is stopped in pm2)`
    : dailyRunSheetLine(
    j,
    dailyRuns.get(j.jobName),
    lateByName.get(j.jobName),
    now,
  ));

  // Filter MONITOR_SCRIPTS to those scheduled / supposed to run on this IST date
  const istToday = istDateStr(now.getTime());
  const todaysScriptStatuses = (scriptStatuses as any[]).filter(s => {
    const cronPatterns = s.cronPatterns as string[] | undefined;
    if (!cronPatterns || !cronPatterns.length) return true;
    if (isTradingHolidayToday && patternsAreWeekdayOnly(cronPatterns)) return false;
    return cronPatterns.some(p => hasOccurrenceOnIstDate(p, istToday));
  });

  const prevState = await loadDigestState();
  const currState: Record<string, string> = { ...prevState };
  const attention: string[] = [];
  const changed: string[] = [];
  let unchangedHealthy = 0;

  for (const j of todaysScheduledJobs) {
    const key = `registry:${j.jobName}`;
    const lateEntry = lateByName.get(j.jobName);
    const state = lateEntry ? 'late' : chatbotOff && j.jobName === 'chatbot-reingest' ? 'off' : 'ontime';
    currState[key] = state;
    const prev = prevState[key];

    if (state === 'late') {
      const delayText = lateEntry!.hoursLate >= 1
        ? `~${lateEntry!.hoursLate}h late`
        : `~${Math.max(1, Math.round(lateEntry!.hoursLate * 60))}m late`;
      // Cadence label so a delayed weekly/monthly job (still well inside its own catch-up
      // window) doesn't read the same as a delayed daily one -- `j` already passed
      // isJobSupposedToRunOnDate, this is purely how the delay is DESCRIBED.
      attention.push(`⚠️ ${j.label} (${delayText}, ${describeCadence(j)})`);
    }

    if (prev === undefined || state === 'off') continue; // nothing to diff yet, or switched off on purpose
    if (prev !== state) {
      changed.push(state === 'ontime' ? `✅ ${j.label} — recovered` : `⚠️ ${j.label} — newly late`);
    } else if (state === 'ontime') {
      unchangedHealthy++;
    }
  }

  for (const s of todaysScriptStatuses) {
    const key = `script:${s.id}`;
    const state: string = s.runState;
    currState[key] = state;
    const prev = prevState[key];
    const isProblem = state === 'stale' || state === 'failed';

    if (isProblem) {
      const lastAt = state === 'failed' ? s.lastFailureAt ?? s.lastRunAt : s.lastRunAt;
      attention.push(`${scriptIcon(state)} ${s.label} (${state}, last: ${lastAt ?? 'never'})`);
    }

    if (prev === undefined) continue;
    if (prev !== state) {
      const wasProblem = prev === 'stale' || prev === 'failed';
      if (wasProblem && !isProblem) changed.push(`✅ ${s.label} — recovered (was ${prev})`);
      else if (!wasProblem && isProblem) changed.push(`${scriptIcon(state)} ${s.label} — newly ${state}`);
      // routine transitions (never→running→success etc.) aren't worth a line
    } else if (state === 'success') {
      unchangedHealthy++;
    }
  }

  for (const r of dqResults) {
    const key = `dq:${r.id}`;
    const state = r.status;
    currState[key] = state;
    const prev = prevState[key];
    const isProblem = state === 'fail' || state === 'error';

    if (isProblem) {
      // r.detail routinely embeds raw snake_case table names -- same unbalanced-entity failure
      // as checkAndAlertDataQuality above, but here inside one single joined message, so an
      // unsanitized detail anywhere in this loop kills the whole digest, not just one line.
      attention.push(`${dqIcon(state)} ${sanitizeMarkdown(r.label)} — ${sanitizeMarkdown(r.detail)}`);
    }

    if (prev === undefined) continue;
    if (prev !== state) {
      const wasProblem = prev === 'fail' || prev === 'error';
      if (wasProblem && state === 'warn') {
        changed.push(`⚠️ ${sanitizeMarkdown(r.label)} — no longer failing; remains warn: ${sanitizeMarkdown(r.detail)}`);
      } else if (wasProblem && !isProblem) changed.push(`✅ ${sanitizeMarkdown(r.label)} — recovered (was ${prev})`);
      else if (!wasProblem && isProblem) changed.push(`${dqIcon(state)} ${sanitizeMarkdown(r.label)} — newly ${state}: ${sanitizeMarkdown(r.detail)}`);
      // pass<->warn transitions aren't worth a line
    } else if (state === 'pass') {
      unchangedHealthy++;
    }
  }

  await saveDigestState(currState);

  const lines = [`📋 *Daily Job Health Digest* — ${now.toISOString().slice(0, 10)}`, ''];

  lines[0] = lines[0].replace(now.toISOString().slice(0, 10), `${istDateStr(now.getTime())} IST`);

  if (isTradingHolidayToday) {
    lines.push(
      '🇮🇳 *Trading holiday* — the exchange never opened, so every weekday job was planned ' +
      'to skip today (closed-day-early-batch ran the critical pipeline in the morning). ' +
      'Nothing below counts as late for that reason.',
      '',
    );
  }

  lines.push(`*Today’s scheduled jobs (${runSheet.length}):*`, ...collapsePendingRunSheet(runSheet), '');

  if (attention.length) {
    lines.push(`*Needs attention (${attention.length}):*`, ...attention, '');
  }
  if (changed.length) {
    lines.push(`*Changed since last report (${changed.length}):*`, ...changed, '');
  }
  if (!attention.length && !changed.length) {
    lines.push('✅ Nothing changed since the last report — all jobs on schedule.', '');
  }
  lines.push(`_${unchangedHealthy} other job(s) healthy and unchanged._`);

  const failRateFlags = await getJobFailRateFlags().catch(err => {
    console.warn('[WATCHDOG] getJobFailRateFlags failed:', (err as Error).message);
    return [] as string[];
  });
  const catchupFlags = [...getRecentCatchupCounts(now).entries()]
    .filter(([, n]) => n > 1)
    .map(([job, n]) => `🔁 \`${sanitizeMarkdown(job)}\` queued ${n} catch-ups inside one 30-minute outage window — repeated missed-run detection`);
  if (failRateFlags.length || catchupFlags.length) {
    lines.push('', '*Job-runtime health:*', ...failRateFlags, ...catchupFlags);
  }

  if (eventDriven.length) {
    lines.push('', '*Event-driven (no fixed schedule):*', ...eventDriven.map(j => `⏳ ${j.label}`));
  }

  lines.push(...ledgerRecheckLines(now));

  // A pause makes essentially every scheduled job read as "late". Silently filtering that out
  // would turn a pause into a blind spot -- the digest would look green while nothing ran. State
  // it once, at the top, so the reader knows why the section below says what it says.
  if (schedulerIsPaused()) {
    lines.unshift(
      '⏸️ *SCHEDULER PAUSED* (`SCHEDULER_PAUSED=1`) — every job below is deliberately ' +
      'unscheduled, so "late" here means "switched off", not "failed". Per-job late alerts ' +
      'are suppressed while this is set.',
      '',
    );
  }
  return lines.join('\n');
}

export function startJobWatchdog(): void {
  const check = async () => {
    try {
      await checkAndAlertLateJobs();
    } catch (err) {
      console.error('[WATCHDOG] checkAndAlertLateJobs failed:', (err as Error).message);
    }
    try {
      await checkAndAlertLostSession();
    } catch (err) {
      console.error('[WATCHDOG] checkAndAlertLostSession failed:', (err as Error).message);
    }
    try {
      await checkAndAlertStaleScripts();
    } catch (err) {
      console.error('[WATCHDOG] checkAndAlertStaleScripts failed:', (err as Error).message);
    }
    try {
      await checkAndAlertDataQuality();
    } catch (err) {
      console.error('[WATCHDOG] checkAndAlertDataQuality failed:', (err as Error).message);
    }
    // Not awaited: a repair ANALYZE takes ~8 min and must not delay the next poll's checks.
    recoverPgStatsIfReset().catch(err =>
      log.error(`[WATCHDOG] recoverPgStatsIfReset failed: ${(err as Error).message}`));
  };
  setInterval(() => { void check(); }, 15 * 60 * 1000).unref();
  console.log('[WATCHDOG] Job lateness watchdog started (every 15 min).');
}
