import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const mockRows: any[] = [];
vi.mock('../dbAsync', () => ({
  dbAll: vi.fn(async (sql: string) => sql.includes('information_schema.columns')
    ? [{ column_name: 'last_alert_sent_at' }] : mockRows),
  dbRun: vi.fn(async () => {}),
  dbExec: vi.fn(async () => {}),
}));
vi.mock('../jobRegistry', () => ({
  JOB_REGISTRY: [
    { jobName: 'daily-job', label: 'Daily Job', cronPattern: '0 10 * * 1-5', graceMinutes: 60, critical: true },
    { jobName: 'event-job', label: 'Event Job', graceMinutes: 0, critical: false },
    // Mirrors intraday-fetcher/live-screener-collect: cron fires through 10:45 UTC as a
    // post-close safety margin, but the job's real work window (via isMarketOpen()) closes at
    // 10:00 UTC. cronPattern is deliberately identical to 'stale-tail-job' below (same
    // generous-tail shape) so the two tests are a true before/after pair, not different setups.
    { jobName: 'market-hours-job', label: 'Market Hours Job', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 45, critical: false,
      lateDeadlineCronPatterns: ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'] },
    { jobName: 'stale-tail-job', label: 'Stale Tail Job', cronPattern: '*/15 3-10 * * 1-5', graceMinutes: 45, critical: false },
  ],
  HOLIDAY_ACTIVE_JOB_NAMES: new Set<string>(),
}));
vi.mock('../monitorScripts', () => ({ MONITOR_SCRIPTS: [] }));
vi.mock('../dataQualityChecks', async () => {
  // Real tradingDaysStale() is a pure function with no DB import-time side effects (see its
  // module's header) -- use the actual implementation so the weekend-aware tests below exercise
  // real behavior instead of a hand-copied reimplementation that can't disagree with the code
  // it's meant to be checking.
  const actual = await vi.importActual<typeof import('../dataQualityChecks')>('../dataQualityChecks');
  return {
    DATA_QUALITY_CHECKS: [{ id: 'ohlcv-freshness-coverage' }],
    tradingDaysStale: actual.tradingDaysStale,
  };
});

import { getLostSessionJobs } from '../jobHeartbeat';
import { getLateJobs, getStaleJobs, bullJobDurationMs, describeCadence, __setProcessStartForTests } from '../jobHeartbeat';

describe('getLateJobs', () => {
  beforeEach(() => { mockRows.length = 0; });

  it('flags a job whose last success predates today\'s expected fire time plus grace', async () => {
    // 'daily-job' fires 10:00 UTC weekdays; "now" is Thu 2026-07-02T12:00:00Z (2h after fire+60min grace)
    const now = new Date('2026-07-02T12:00:00Z');
    mockRows.push({ job_name: 'daily-job', last_success_at: new Date('2026-07-01T10:05:00Z').getTime(), last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).toContain('daily-job');
  });

  it('does not flag a job that already succeeded after today\'s fire time', async () => {
    const now = new Date('2026-07-02T12:00:00Z');
    mockRows.push({ job_name: 'daily-job', last_success_at: new Date('2026-07-02T10:02:00Z').getTime(), last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).not.toContain('daily-job');
  });

  it('does not flag before the grace period has elapsed', async () => {
    // fire time 10:00 UTC, grace 60 min -> not late until 11:00 UTC
    const now = new Date('2026-07-02T10:30:00Z');
    mockRows.push({ job_name: 'daily-job', last_success_at: new Date('2026-07-01T10:05:00Z').getTime(), last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).not.toContain('daily-job');
  });

  it('skips event-driven jobs entirely', async () => {
    const now = new Date('2026-07-02T12:00:00Z');
    mockRows.push({ job_name: 'event-job', last_success_at: null, last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).not.toContain('event-job');
  });

  /**
   * A brand-new JOB_REGISTRY entry used to be reported LATE on the day it was added.
   *
   * Live 2026-09-30: `ontology-refresh` was added to the registry that day (cron 50 21 * * *).
   * At the 22:50 IST digest the cron branch computed expectedAt = 2026-09-29T21:50Z -- 19.5h
   * earlier -- and compared it against a heartbeat that could not exist yet, producing
   * "Semantic Ontology/Identity Refresh (~19.5h late, daily)". The job then ran first-thing
   * 03:20 IST and the next digest said "recovered": the red/green pair was pure artifact, and a
   * newly-added job is guaranteed to emit one.
   *
   * The guard is narrow on purpose (the opposite error -- masking a real miss -- is worse), so
   * these four cases pin BOTH sides of it: an occurrence predating process start with no evidence
   * is pardoned, and every other combination still alerts.
   */
  describe('first-occurrence-after-registration (no false "late" on the day a job is added)', () => {
    // daily-job fires 10:00 UTC weekdays. The digest reads it at 12:00 UTC on a Thursday, which is
    // 2h past fire+grace -- the same geometry as the live ontology-refresh case.
    const now = new Date('2026-07-02T12:00:00Z');
    const occurrenceBeforeBoot = new Date('2026-07-02T10:00:00Z').getTime();

    beforeEach(() => { __setProcessStartForTests(new Date('2026-07-02T11:00:00Z').getTime()); });

    afterEach(() => { __setProcessStartForTests(null); });

    it('does NOT flag a never-run job for an occurrence that predates this process', async () => {
      // No heartbeat row at all -- the job has no evidence of existing before this process.
      const late = await getLateJobs(now);
      expect(late.map(l => l.job)).not.toContain('daily-job');
    });

    it('DOES still flag it once the occurrence is newer than process start', async () => {
      // Boot AFTER the cron slot: the job had a real chance to run and did not.
      __setProcessStartForTests(new Date('2026-07-02T09:00:00Z').getTime());
      const late = await getLateJobs(now);
      expect(late.map(l => l.job)).toContain('daily-job');
    });

    it('DOES still flag a job that has run before (evidence it predates this process)', async () => {
      mockRows.push({ job_name: 'daily-job', last_success_at: new Date('2026-06-01T10:05:00Z').getTime(), last_error: null, last_alert_sent_at: null });
      const late = await getLateJobs(now);
      expect(late.map(l => l.job)).toContain('daily-job');
    });

    it('DOES still flag a never-run job whose failure predates process start', async () => {
      // A heartbeat row exists (so the job was known before boot) but it has never succeeded:
      // the "added to the registry and never wired up" case must keep alerting.
      mockRows.push({ job_name: 'daily-job', last_success_at: null, last_error: 'boom', last_alert_sent_at: null });
      const late = await getLateJobs(now);
      expect(late.map(l => l.job)).toContain('daily-job');
      expect(occurrenceBeforeBoot).toBeLessThanOrEqual(now.getTime()); // documents the setup
    });
  });

  // 2026-08-13: intraday-fetcher/live-screener-collect were "newly late" in the daily digest
  // every single trading day, deterministically, despite running fine -- see jobRegistry.ts's
  // lateDeadlineCronPatterns doc comment. This pair is the negative control: same last-success
  // time, same "now" (18:45 UTC digest run), only the presence of lateDeadlineCronPatterns
  // differs -- proving the fix actually changes the verdict, not just that the new code path
  // doesn't crash.
  it('does not flag a market-hours job whose last success was at real market close, even at digest time', async () => {
    const now = new Date('2026-08-12T18:45:00Z'); // digest run time
    mockRows.push({ job_name: 'market-hours-job', last_success_at: new Date('2026-08-12T10:02:00Z').getTime(), last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).not.toContain('market-hours-job');
  });

  it('flags the same last-success/now pair as late without lateDeadlineCronPatterns (proves the fix matters)', async () => {
    const now = new Date('2026-08-12T18:45:00Z');
    mockRows.push({ job_name: 'stale-tail-job', last_success_at: new Date('2026-08-12T10:02:00Z').getTime(), last_error: null, last_alert_sent_at: null });
    const late = await getLateJobs(now);
    expect(late.map(l => l.job)).toContain('stale-tail-job');
  });
});

describe('getLostSessionJobs', () => {
  // 'daily-job' is critical and fires 10:00 UTC (15:30 IST) on weekdays. 2026-07-03 is a Friday.
  const SAT = new Date('2026-07-04T03:00:00Z');
  const row = (ok: string, run = ok) => ({
    job_name: 'daily-job', last_success_at: new Date(ok).getTime(), last_run_at: new Date(run).getTime(), last_error: null, last_alert_sent_at: null });
  beforeEach(() => { mockRows.length = 0; });

  it('reports on Saturday a Friday run that never happened, which getLateJobs does not', async () => {
    mockRows.push(row('2026-07-02T10:05:00Z'));
    expect((await getLateJobs(SAT)).map(l => l.job)).not.toContain('daily-job');
    const lost = await getLostSessionJobs(SAT);
    expect(lost.map(l => [l.job, l.expectedAt.toISOString(), l.ran])).toEqual([['daily-job', '2026-07-03T10:00:00.000Z', false]]);
  });

  it('says when the Friday run started but failed', async () => {
    mockRows.push(row('2026-07-02T10:05:00Z', '2026-07-03T10:40:00Z'));
    expect((await getLostSessionJobs(SAT)).map(l => l.ran)).toEqual([true]);
  });

  it('is silent when Friday succeeded, inside the grace period, and on a weekday', async () => {
    mockRows.push(row('2026-07-03T10:05:00Z'));
    expect(await getLostSessionJobs(SAT)).toEqual([]);
    mockRows.length = 0;
    mockRows.push(row('2026-07-02T10:05:00Z'));
    expect(await getLostSessionJobs(new Date('2026-07-06T03:00:00Z'))).toEqual([]);
  });
});

describe('getStaleJobs', () => {
  beforeEach(() => { mockRows.length = 0; });

  // 2026-10-25 (AF-20261025-07): a JOB_REGISTRY entry with NEITHER cronPattern NOR everyMs sits
  // in a monitoring dead zone -- getLateJobs() skips it ("event-driven, no schedule to be late
  // against") and this function skipped it too ("covered by cron-aware getLateJobs() instead"),
  // which is false for exactly those entries. Measured live 2026-10-25: `dl-retrain-emergency`
  // had sat last_status='failed' for 61 days and `ai-signals` had not run for 78, with no
  // instrument able to say so. Per bugs-monitoring.md ("failure status wins independently of
  // freshness") a TERMINAL FAILURE is the honest signal for an event-driven job; staleness is
  // not, because a job nothing triggered is legitimately idle and alerting on that is the
  // "check that can never pass" anti-pattern. Uses the mocked registry's own 'event-job'
  // (no schedule) and 'daily-job' (scheduled). Negative control: the first case fails against
  // the blanket `if (registryNames.has(r.job_name)) continue`.
  it('flags an event-driven registry job whose last run FAILED and has not succeeded since', async () => {
    vi.setSystemTime(new Date('2026-10-25T07:00:00Z'));
    mockRows.push({
      job_name: 'event-job', last_status: 'failed',
      last_success_at: new Date('2026-08-14T07:00:00Z').getTime(),
      last_error: 'SyntaxError', last_alert_sent_at: null,
    });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).toContain('event-job');
  });

  // 2026-11-12: DL inference and retraining were retired 2026-11-11 (AF-20261111-01); their
  // heartbeat rows stay behind and were re-announced as stale (dl-trainer 264h,
  // dl-retrain-emergency 2145h) on every digest.
  it('does not re-announce the retired DL jobs as stale', async () => {
    vi.setSystemTime(new Date('2026-11-12T07:00:00Z'));
    for (const job_name of ['dl-trainer', 'dl-retrain-emergency', 'dl-retrain-weekly', 'dl-engine-infer']) {
      mockRows.push({ job_name, last_status: 'success', last_success_at: new Date('2026-08-14T07:00:00Z').getTime() });
    }
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job).filter(j => j.startsWith('dl-'))).toEqual([]);
  });

  // 2026-11-12 (AF-20261112-11): retiring DL also dropped the BiLSTM model-registry check, so its
  // last heartbeat (11-11 18:04) went stale and was announced hourly ("~28h") from 20:50 IST.
  it('does not re-announce the retired BiLSTM model-registry check as stale', async () => {
    vi.setSystemTime(new Date('2026-11-12T17:30:00Z'));
    mockRows.push({
      job_name: 'model-registry-active-BiLSTM', last_status: 'success',
      last_success_at: new Date('2026-11-11T12:34:00Z').getTime(),
    });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).not.toContain('model-registry-active-BiLSTM');
  });

  it('does NOT flag an event-driven registry job that is merely idle (last run succeeded)', async () => {
    vi.setSystemTime(new Date('2026-10-25T07:00:00Z'));
    mockRows.push({
      job_name: 'event-job', last_status: 'success',
      last_success_at: new Date('2026-08-08T07:00:00Z').getTime(),
      last_error: null, last_alert_sent_at: null,
    });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).not.toContain('event-job');
  });

  it('reports a terminal event-driven failure even immediately after a recent success', async () => {
    vi.setSystemTime(new Date('2026-10-25T07:00:00Z'));
    try {
      mockRows.push({ job_name: 'event-job', last_status: 'failed', last_success_at: Date.now() - 1000 });
      expect(await getStaleJobs()).toContainEqual({ job: 'event-job', reason: 'failed', hoursStale: 0 });
    } finally { vi.useRealTimers(); }
  });

  it('still leaves a SCHEDULED registry job to getLateJobs even when its last run failed', async () => {
    vi.setSystemTime(new Date('2026-10-25T07:00:00Z'));
    mockRows.push({
      job_name: 'daily-job', last_status: 'failed',
      last_success_at: new Date('2026-08-08T07:00:00Z').getTime(),
      last_error: 'boom', last_alert_sent_at: null,
    });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).not.toContain('daily-job');
  });

  it('does not flag a data-quality check id even with last_success_at null', async () => {
    // markAlerted() inserts a job_heartbeat row keyed by DQ check id to dedupe Telegram
    // alerts; recordHeartbeat() is never called for these ids so last_success_at stays
    // NULL forever. Without the dataQualityIds exclusion this false-positives as
    // "has never succeeded" permanently, even after the check itself starts passing.
    mockRows.push({ job_name: 'ohlcv-freshness-coverage', last_success_at: null, last_error: null, last_alert_sent_at: 1234 });
    const stale = await getStaleJobs();
    expect(stale.map(s => s.job)).not.toContain('ohlcv-freshness-coverage');
  });

  it('still flags an unknown job with last_success_at null', async () => {
    mockRows.push({ job_name: 'some-untracked-job', last_success_at: null, last_error: null, last_alert_sent_at: null });
    const stale = await getStaleJobs();
    expect(stale.map(s => s.job)).toContain('some-untracked-job');
  });

  // 2026-08-30: 'deploy-drift'/'port-drift' pm2 apps were deliberately removed (`b27e588`,
  // 2026-08-27) and their DATA_QUALITY_CHECKS entries removed after them (AF-20260829-17,
  // 2026-08-29) since a checker for a job that will never run again is structurally guaranteed
  // to fail. That second fix silently dropped these two out of `dataQualityIds` too, so their
  // pre-existing job_heartbeat rows (never deleted) fell through into the generic 26h-staleness
  // branch and started logging a fresh "STALE" warning every hour for monitoring this session
  // intentionally turned off. Negative control: this test fails against jobHeartbeat.ts as it
  // stood right after AF-20260829-17, before the explicit `decommissionedJobs` exclusion.
  it('does not flag deploy-drift/port-drift as stale even though nothing will ever heartbeat them again', async () => {
    mockRows.push({ job_name: 'deploy-drift', last_success_at: Date.now() - 48 * 3_600_000, last_error: null, last_alert_sent_at: null });
    mockRows.push({ job_name: 'port-drift', last_success_at: null, last_error: null, last_alert_sent_at: null });
    const stale = await getStaleJobs();
    expect(stale.map(s => s.job)).not.toContain('deploy-drift');
    expect(stale.map(s => s.job)).not.toContain('port-drift');
  });

  // 2026-08-30: ml-daily-ops's T.run() sub-steps (event-triggers, online-learner,
  // breakout-classifier-train, ...) write their own job_heartbeat row, are Mon-Fri-only, and
  // are NOT in JOB_REGISTRY (only their parent 'ml-daily-ops' is) -- so they fell through into
  // this flat 26h calendar check and logged "STALE" every single weekend, live-confirmed
  // 2026-08-30 (a Sunday) against a Friday success. Negative control: fails against the plain
  // `now - last_success_at > DEFAULT_STALE_MS` comparison before the tradingDaysStale() fix.
  it('does not flag a Mon-Fri-only step as stale on a weekend read of its Friday success', async () => {
    const now = new Date('2026-08-30T07:00:00Z'); // Sunday
    const fridaySuccess = new Date('2026-08-28T15:09:25Z').getTime(); // Friday
    vi.setSystemTime(now);
    mockRows.push({ job_name: 'event-triggers', last_success_at: fridaySuccess, last_error: null, last_alert_sent_at: null });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).not.toContain('event-triggers');
  });

  it('still flags a step whose last success predates the weekend by a genuine multi-day gap', async () => {
    const now = new Date('2026-08-30T07:00:00Z'); // Sunday
    const staleSuccess = new Date('2026-08-24T15:09:25Z').getTime(); // the Monday before -- a real week-long gap
    vi.setSystemTime(now);
    mockRows.push({ job_name: 'event-triggers', last_success_at: staleSuccess, last_error: null, last_alert_sent_at: null });
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale.map(s => s.job)).toContain('event-triggers');
  });

  it('does not apply the generic daily threshold to retired checks or parent-managed weekly steps', async () => {
    vi.setSystemTime(new Date('2026-10-21T12:00:00Z'));
    const old = new Date('2026-10-17T12:00:00Z').getTime();
    for (const job_name of [
      'semantic-claim-freshness',
      'semantic-evidence-freshness',
      'nse-financial-results-freshness',
      'signal-outcomes',
      'nse-equity-master',
      'screener-performance-compute',
      'live-screener-ml-train',
      // AF-20261210-09: retired producers/checks and two more weekly nse-sync children.
      'movement-predictor-train',
      'trendlyne-fno-activity-freshness',
      'trendlyne-market-insights-recency',
      'dl-training-coverage',
      'mc-code-backfill',
      'vendor-code-backfill',
      'ticker-mapping-audit',
      'reconcile-newly-admitted',
      'cs-ranker-train',
      // AF-20261023-01: snapshot writer and its freshness check retired 2026-12-17.
      'nt-live-filter-capture',
      'nt-live-screener-freshness',
      // AF-20261121-02: live-screener ML model retired 2026-12-20.
      'live-screener-ml-scores-freshness',
      // AF-20261222-80: both optimisers left the weekly schedule 2026-12-22.
      'strategy-optimizer', 'backtest-optimizer',
      // AF-20261230-35: exit-policy training left the weekly schedule, its output had no reader.
      'exit-policy-train', 'model-registry-active-exit_policy',
    ]) {
      mockRows.push({ job_name, last_success_at: old, last_error: null, last_alert_sent_at: null });
    }
    const stale = await getStaleJobs();
    vi.useRealTimers();
    expect(stale).toEqual([]);
  });
});

/**
 * duration_ms landed 2026-09-04 but was populated on only 21 of 432 job_run_history rows (4.9%)
 * measured 2026-09-05 -- recordHeartbeat is the write chokepoint, but it has no way to derive a
 * duration itself, and the ~44 hand-wired worker handlers in queues.ts all called it without one.
 * The job object those handlers already receive carries BullMQ's own processedOn/finishedOn, so
 * the duration is available at every call site without threading a timer through anything.
 *
 * The undefined-job case is not hypothetical: BullMQ passes `undefined` to an 'failed' handler
 * when the job could not be loaded, so a helper that assumes a job would throw inside an error
 * handler -- turning a recorded failure into a lost one.
 */
describe('bullJobDurationMs', () => {
  it('returns the processing duration when BullMQ recorded both timestamps', () => {
    expect(bullJobDurationMs({ processedOn: 1_000, finishedOn: 4_500 } as any)).toBe(3_500);
  });

  it('returns undefined for a job BullMQ never loaded, rather than throwing in a failed handler', () => {
    expect(bullJobDurationMs(undefined)).toBeUndefined();
    expect(bullJobDurationMs(null as any)).toBeUndefined();
  });

  it('returns undefined when either timestamp is missing', () => {
    expect(bullJobDurationMs({ processedOn: 1_000 } as any)).toBeUndefined();
    expect(bullJobDurationMs({ finishedOn: 4_500 } as any)).toBeUndefined();
  });

  it('returns undefined rather than a negative duration if the clocks disagree', () => {
    expect(bullJobDurationMs({ processedOn: 9_000, finishedOn: 1_000 } as any)).toBeUndefined();
  });

  it('counts a sub-millisecond job as 0, not as missing', () => {
    // 0 is a real measurement; coercing it to undefined would silently drop the fastest jobs
    // from every duration statistic, which is exactly the population most likely to be a no-op.
    expect(bullJobDurationMs({ processedOn: 5_000, finishedOn: 5_000 } as any)).toBe(0);
  });
});

describe('describeCadence', () => {
  it('labels a plain daily cron', () => {
    expect(describeCadence({ cronPattern: '30 21 * * *' })).toBe('daily');
  });

  it('labels a weekday-only cron as daily (weekdays), not weekly', () => {
    // The dow field ('1-5') is not '*', so a naive "dow set -> weekly" check would mislabel
    // this -- it must reuse patternsAreWeekdayOnly's own weekday-range logic.
    expect(describeCadence({ cronPattern: '20 13 * * 1-5' })).toBe('daily (weekdays)');
  });

  it('labels a single-day-of-week cron as weekly', () => {
    expect(describeCadence({ cronPattern: '30 8 * * 6' })).toBe('weekly'); // mover-study-weekly
  });

  it('labels a day-of-month-restricted cron as monthly', () => {
    expect(describeCadence({ cronPattern: '0 3 1 * *' })).toBe('monthly');
  });

  it('labels an everyMs job by its interval', () => {
    expect(describeCadence({ everyMs: 15 * 60 * 1000 })).toBe('every 15m');
    expect(describeCadence({ everyMs: 30 * 60 * 1000 })).toBe('every 30m');
    expect(describeCadence({ everyMs: 60 * 60 * 1000 })).toBe('every 1h');
  });

  it('falls back to event-driven when neither schedule field is set', () => {
    expect(describeCadence({})).toBe('event-driven');
  });
});
