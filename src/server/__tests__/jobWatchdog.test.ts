import { describe, it, expect, vi, beforeEach } from 'vitest';

// vi.mock() calls are hoisted above all other statements, so any variable referenced
// inside a factory must itself be created via vi.hoisted() (or be "mock"-prefixed and
// still hit ordering edge cases with multiple mocks) — see https://vitest.dev/api/vi.html#vi-hoisted
const {
  mockSend, mockGetLateJobs, mockGetLostSessionJobs, mockWasAlreadyAlerted, mockMarkAlerted, mockGetSystemStatus,
  mockDbGet, mockDbRun, mockDbAll, mockRunDataQualityChecks, mockGetLatestDataQualityResults,
  mockReadFileSync, mockIsDeliberatelyIdleOccurrence, mockChatbotPm2Status,
} = vi.hoisted(() => ({
  mockChatbotPm2Status: vi.fn(async (): Promise<string | null> => 'online'),
  mockSend: vi.fn(async (_text: string) => true),
  mockGetLateJobs: vi.fn(),
  mockGetLostSessionJobs: vi.fn(),
  mockWasAlreadyAlerted: vi.fn(),
  mockMarkAlerted: vi.fn(),
  mockGetSystemStatus: vi.fn(async () => []),
  mockDbGet: vi.fn(async () => undefined),
  mockDbRun: vi.fn(async () => ({ changes: 0, lastInsertRowid: 0 })),
  mockDbAll: vi.fn(async (_sql?: string) => []),
  mockRunDataQualityChecks: vi.fn(async () => []),
  mockGetLatestDataQualityResults: vi.fn(async () => []),
  // Default: no log file on disk -- getRecentCatchupCounts treats that as "nothing to report",
  // not an error (see its try/catch). Individual tests override this to supply log content.
  mockReadFileSync: vi.fn((..._args: unknown[]): string => { throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' }); }),
  // Default: not a trading holiday (mirrors isDeliberatelyIdleOccurrence's fail-open false).
  // The holiday-banner test flips this to true.
  mockIsDeliberatelyIdleOccurrence: vi.fn(() => false),
}));

vi.mock('fs', () => ({ default: { readFileSync: mockReadFileSync }, readFileSync: mockReadFileSync }));

vi.mock('../telegramService', () => ({
  telegramService: { sendMarkdownMessage: mockSend },
  sanitizeMarkdown: (text: string | null | undefined) =>
    (text || '').replace(/[_*`[\]]/g, ' ').replace(/\s+/g, ' ').trim(),
}));

vi.mock('../jobHeartbeat', async () => {
  const actual = await vi.importActual<typeof import('../jobHeartbeat')>('../jobHeartbeat');
  return {
    ...actual,
    getLateJobs: mockGetLateJobs,
    getLostSessionJobs: mockGetLostSessionJobs,
    wasAlreadyAlerted: mockWasAlreadyAlerted,
    markAlerted: mockMarkAlerted,
    getRecentTradingSessions: vi.fn(async () => null),
    isDeliberatelyIdleOccurrence: mockIsDeliberatelyIdleOccurrence,
  };
});

vi.mock('../chatbotPm2Status', () => ({ chatbotPm2Status: mockChatbotPm2Status }));

vi.mock('../jobRegistry', () => ({
  JOB_REGISTRY: [
    { jobName: 'critical-job', label: 'Critical Job', cronPattern: '0 10 * * 1-5', graceMinutes: 45, critical: true },
    { jobName: 'noncritical-job', label: 'Noncritical Job', cronPattern: '0 11 * * 1-5', graceMinutes: 45, critical: false },
    { jobName: 'chatbot-reingest', label: 'Chatbot RAG Re-ingest', cronPattern: '0 20 * * *', graceMinutes: 90, critical: false },
    { jobName: 'saturday-job', label: 'Saturday Job', cronPattern: '0 2 * * 6', graceMinutes: 120, critical: false },
  ],
  HOLIDAY_ACTIVE_JOB_NAMES: new Set(['closed-day-early-batch']),
}));

vi.mock('../routers/monitor.router', () => ({
  getSystemStatus: mockGetSystemStatus,
  MONITOR_SCRIPTS: [],
}));

vi.mock('../dbAsync', () => ({
  dbGet: mockDbGet,
  dbRun: mockDbRun,
  dbAll: mockDbAll,
}));

vi.mock('../dataQualityChecks', () => ({
  runDataQualityChecks: mockRunDataQualityChecks,
  getLatestDataQualityResults: mockGetLatestDataQualityResults,
}));

import { checkAndAlertLateJobs, checkAndAlertLostSession, buildDailyDigest, checkAndAlertStaleScripts, checkAndAlertDataQuality, collapsePendingRunSheet } from '../jobWatchdog';

describe('checkAndAlertLateJobs', () => {
  beforeEach(() => {
    mockSend.mockClear();
    mockMarkAlerted.mockClear();
    mockWasAlreadyAlerted.mockReset().mockResolvedValue(false);
  });

  it('sends one Telegram alert for a late critical job not yet alerted', async () => {
    mockGetLateJobs.mockResolvedValue([
      { job: 'critical-job', label: 'Critical Job', expectedAt: new Date('2026-07-02T10:00:00Z'), hoursLate: 2, lastError: null },
    ]);
    await checkAndAlertLateJobs(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(mockSend.mock.calls[0][0]).toContain('Critical Job');
    expect(mockMarkAlerted).toHaveBeenCalledWith('critical-job', new Date('2026-07-02T10:00:00Z').getTime());
  });

  it('does not re-alert if wasAlreadyAlerted returns true for this occurrence', async () => {
    mockGetLateJobs.mockResolvedValue([
      { job: 'critical-job', label: 'Critical Job', expectedAt: new Date('2026-07-02T10:00:00Z'), hoursLate: 2, lastError: null },
    ]);
    mockWasAlreadyAlerted.mockResolvedValue(true);
    await checkAndAlertLateJobs(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });

  it('does not alert for a late but non-critical job', async () => {
    mockGetLateJobs.mockResolvedValue([
      { job: 'noncritical-job', label: 'Noncritical Job', expectedAt: new Date('2026-07-02T11:00:00Z'), hoursLate: 1, lastError: null },
    ]);
    await checkAndAlertLateJobs(new Date('2026-07-02T13:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });
});

describe('checkAndAlertLostSession', () => {
  const lost = (job: string, ran = false) => ({ job, label: job, expectedAt: new Date('2026-07-03T10:00:00Z'), ran });
  beforeEach(() => { vi.clearAllMocks(); mockWasAlreadyAlerted.mockResolvedValue(false); });

  it('sends one message for all lost jobs, with the repair steps, and marks each', async () => {
    mockGetLostSessionJobs.mockResolvedValue([lost('job-a'), lost('job-b', true)]);
    await checkAndAlertLostSession(new Date('2026-07-04T03:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    const text = mockSend.mock.calls[0][0];
    expect(text).toContain('2026-07-03');
    expect(text).toMatch(/job-a.*did not run/);
    expect(text).toMatch(/job-b.*failed/);
    expect(text).toContain('docs/agent-operations.md');
    expect(mockMarkAlerted).toHaveBeenCalledTimes(2);
  });

  it('leaves a job unmarked when Telegram did not take the message, so the next poll retries', async () => {
    mockGetLostSessionJobs.mockResolvedValue([lost('job-a')]);
    mockSend.mockResolvedValueOnce(false);
    await checkAndAlertLostSession(new Date('2026-07-04T03:00:00Z'));
    expect(mockMarkAlerted).not.toHaveBeenCalled();
  });

  it('does not repeat an alert already sent on Friday night', async () => {
    mockGetLostSessionJobs.mockResolvedValue([lost('job-a')]);
    mockWasAlreadyAlerted.mockResolvedValue(true);
    await checkAndAlertLostSession(new Date('2026-07-04T03:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });
});

describe('checkAndAlertStaleScripts', () => {
  beforeEach(() => {
    mockSend.mockClear();
    mockMarkAlerted.mockClear();
    mockWasAlreadyAlerted.mockReset().mockResolvedValue(false);
  });

  it('sends one Telegram alert for a critical script in stale state not yet alerted today', async () => {
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'stale', lastRunAt: '2026-07-01T09:00:00Z', critical: true, error: null },
    ]);
    await checkAndAlertStaleScripts(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(mockSend.mock.calls[0][0]).toContain('Technical Signal Scan');
    expect(mockMarkAlerted).toHaveBeenCalledWith('technical-scan', Date.UTC(2026, 6, 2));
  });

  it('sends one Telegram alert for a critical script in failed state', async () => {
    mockGetSystemStatus.mockResolvedValue([
      {
        id: 'fii-dii-fetcher',
        label: 'FII/DII Fetcher',
        runState: 'failed',
        lastRunAt: '2026-07-01T09:00:00Z',
        lastFailureAt: '2026-07-02T09:00:00Z',
        critical: true,
        error: 'boom',
      },
    ]);
    await checkAndAlertStaleScripts(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(mockSend.mock.calls[0][0]).toContain('FII/DII Fetcher');
    expect(mockSend.mock.calls[0][0]).toContain('Last failure: 2026-07-02T09:00:00Z');
    expect(mockSend.mock.calls[0][0]).not.toContain('Last run: 2026-07-01T09:00:00Z');
  });

  // 2026-11-13 (AF-20261113-22): at 23:56 IST on 11-12 the freshness probe for Feature Engineering
  // failed under database starvation (nightly backup plus test traffic), fell back to the stored
  // 2026-07-05 manual-trigger stamp, and paged "Critical engine stale" for a table that was fresh.
  // The AF-20260929-02 retry only covers about 10 s of starvation.
  it('does not page a critical script whose freshness probe itself failed', async () => {
    mockGetSystemStatus.mockResolvedValue([
      { id: 'feature-engineering', label: 'Feature Engineering', runState: 'stale', lastRunAt: '2026-07-05T11:12:28Z', critical: true, error: null, probeFailed: true },
    ]);
    await checkAndAlertStaleScripts(new Date('2026-11-12T18:26:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
    expect(mockMarkAlerted).not.toHaveBeenCalled();
  });

  it('does not alert for a critical script in success/running/never state', async () => {
    mockGetSystemStatus.mockResolvedValue([
      { id: 'a', label: 'A', runState: 'success', lastRunAt: '2026-07-02T09:00:00Z', critical: true, error: null },
      { id: 'b', label: 'B', runState: 'running', lastRunAt: '2026-07-02T09:00:00Z', critical: true, error: null },
      { id: 'c', label: 'C', runState: 'never', lastRunAt: null, critical: true, error: null },
    ]);
    await checkAndAlertStaleScripts(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });

  it('does not alert for a non-critical script even if stale/failed', async () => {
    mockGetSystemStatus.mockResolvedValue([
      { id: 'noncrit', label: 'Noncrit', runState: 'stale', lastRunAt: '2026-07-01T09:00:00Z', critical: false, error: null },
    ]);
    await checkAndAlertStaleScripts(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });

  it('does not re-alert if wasAlreadyAlerted returns true for today', async () => {
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'stale', lastRunAt: '2026-07-01T09:00:00Z', critical: true, error: null },
    ]);
    mockWasAlreadyAlerted.mockResolvedValue(true);
    await checkAndAlertStaleScripts(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });
});

describe('checkAndAlertDataQuality', () => {
  beforeEach(() => {
    mockSend.mockClear();
    mockMarkAlerted.mockClear();
    mockWasAlreadyAlerted.mockReset().mockResolvedValue(false);
    mockRunDataQualityChecks.mockReset();
  });

  it('sends one Telegram alert for a critical check in fail state not yet alerted today', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      { id: 'ohlcv-freshness-coverage', label: 'OHLCV freshness', category: 'ohlcv', critical: true, status: 'fail', detail: 'stale' },
    ]);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(mockSend.mock.calls[0][0]).toContain('OHLCV freshness');
    expect(mockMarkAlerted).toHaveBeenCalledWith('ohlcv-freshness-coverage', Date.UTC(2026, 6, 2));
  });

  it('alerts for a critical check in error state too', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      { id: 'some-check', label: 'Some Check', category: 'ohlcv', critical: true, status: 'error', detail: 'query threw' },
    ]);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
  });

  // Live 2026-08-04, 08:40 IST: data-quality-daily's detail strings routinely embed raw
  // snake_case table names ("mf_sector_allocation is empty"), and Telegram's legacy Markdown
  // parser aborts the ENTIRE message on the unbalanced underscore -- "Failed to dispatch
  // telegram notification: can't parse entities". Confirms sanitizeMarkdown is actually wired
  // into the outgoing text, not just present as an unused import.
  it('strips markdown-breaking characters from a table-name-bearing detail before sending', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      {
        id: 'mf-sector-allocation-freshness',
        label: 'MF sector allocation',
        category: 'ownership',
        critical: true,
        status: 'fail',
        detail: 'mf_sector_allocation is empty (0 rows) -- *never* populated, see [fetcher] `logs`',
      },
    ]);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    const sent = mockSend.mock.calls[0][0] as string;
    // The message legitimately keeps its own *bold*/`code` formatting -- only the interpolated
    // detail text (everything after the label's closing backtick) must be free of raw entities.
    const detailPortion = sent.split('\n')[1];
    expect(detailPortion).not.toMatch(/[_*`[\]]/);
    expect(detailPortion).toBe('mf sector allocation is empty (0 rows) -- never populated, see fetcher logs');
  });

  it('does not alert for a critical check in pass/warn state', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      { id: 'a', label: 'A', category: 'ohlcv', critical: true, status: 'pass', detail: 'ok' },
      { id: 'b', label: 'B', category: 'ohlcv', critical: true, status: 'warn', detail: 'borderline' },
    ]);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });

  it('does not alert for a non-critical check even if failing', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      { id: 'noncrit', label: 'Noncrit', category: 'ohlcv', critical: false, status: 'fail', detail: 'oops' },
    ]);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });

  it('does not re-alert if wasAlreadyAlerted returns true for today', async () => {
    mockRunDataQualityChecks.mockResolvedValue([
      { id: 'ohlcv-freshness-coverage', label: 'OHLCV freshness', category: 'ohlcv', critical: true, status: 'fail', detail: 'stale' },
    ]);
    mockWasAlreadyAlerted.mockResolvedValue(true);
    await checkAndAlertDataQuality(new Date('2026-07-02T12:00:00Z'));
    expect(mockSend).not.toHaveBeenCalled();
  });
});

describe('buildDailyDigest', () => {
  beforeEach(() => {
    mockDbGet.mockReset().mockResolvedValue(undefined);
    mockDbRun.mockReset().mockResolvedValue({ changes: 0, lastInsertRowid: 0 });
    mockDbAll.mockReset().mockResolvedValue([]);
    mockGetLatestDataQualityResults.mockReset().mockResolvedValue([]);
    mockRunDataQualityChecks.mockClear();
    mockReadFileSync.mockReset().mockImplementation(() => {
      throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' });
    });
    mockGetLateJobs.mockResolvedValue([]);
    mockGetSystemStatus.mockResolvedValue([]);
    mockIsDeliberatelyIdleOccurrence.mockReset().mockReturnValue(false);
  });

  it('shows the trading-holiday banner when the judged day is a closed session', async () => {
    mockIsDeliberatelyIdleOccurrence.mockReturnValue(true);
    const digest = await buildDailyDigest(new Date('2026-09-16T17:50:00Z')); // a Wednesday
    expect(digest).toContain('Trading holiday');
    // The banner states why nothing counts as late, so a green digest on a holiday reads
    // as "planned idle", not as alarming silence.
    expect(digest).toContain('planned');
  });

  it('shows no holiday banner on a normal session day', async () => {
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).not.toContain('Trading holiday');
  });

  describe('chatbot re-ingest while the chatbot is switched off', () => {
    const now = new Date('2026-07-02T17:20:00Z');
    beforeEach(() => {
      mockGetLateJobs.mockResolvedValue([
        { job: 'chatbot-reingest', label: 'Chatbot RAG Re-ingest', expectedAt: new Date('2026-07-01T20:00:00Z'), hoursLate: 21.3, lastError: null },
      ]);
    });

    it('says it is switched off, not late, when the owner stopped the chatbot', async () => {
      mockChatbotPm2Status.mockResolvedValue('stopped');
      const digest = await buildDailyDigest(now);
      expect(digest).toContain('⏸️ Chatbot RAG Re-ingest — switched off');
      expect(digest).not.toContain('Needs attention');
      expect(digest).not.toContain('late/missed');
    });

    it.each(['online', 'errored', null])('still reports it late when pm2 says %s', async (status) => {
      mockChatbotPm2Status.mockResolvedValue(status);
      const digest = await buildDailyDigest(now);
      expect(digest).toContain('❌ Chatbot RAG Re-ingest — late/missed (21.3h late)');
      expect(digest).toContain('Needs attention (1)');
    });
  });

  it('lists a late registry job and a stale script under "Needs attention"', async () => {
    mockGetLateJobs.mockResolvedValue([
      { job: 'critical-job', label: 'Critical Job', expectedAt: new Date('2026-07-02T10:00:00Z'), hoursLate: 2, lastError: null },
    ]);
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'stale', lastRunAt: '2026-06-28T09:00:00Z', critical: true },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Needs attention');
    expect(digest).toContain('Critical Job');
    expect(digest).toContain('Technical Signal Scan');
    // Healthy, never-before-seen "Noncritical Job" isn't spammed into the digest body —
    // first-seen keys are recorded but not diffed/listed until the next run.
    expect(digest).toContain('Noncritical Job');
  });

  it('shows the failed attempt time instead of the prior success time', async () => {
    mockGetSystemStatus.mockResolvedValue([
      {
        id: 'strategy-optimizer',
        label: 'Strategy Optimizer',
        runState: 'failed',
        lastRunAt: '2026-11-29T07:40:28.165Z',
        lastFailureAt: '2026-12-06T05:00:00.000Z',
      },
    ] as any);

    const digest = await buildDailyDigest(new Date('2026-12-10T15:00:00Z'));
    expect(digest).toContain('Strategy Optimizer (failed, last: 2026-12-06T05:00:00.000Z)');
    expect(digest).not.toContain('Strategy Optimizer (failed, last: 2026-11-29T07:40:28.165Z)');
  });

  it('lists every job expected on the IST date with its actual daily run status', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => {
      if (sql?.includes('daily-job-run-sheet')) {
        return [{
          job_name: 'critical-job', total: 2, successes: 1, failures: 1,
          last_status: 'success', last_ran_at: '2026-07-02T10:12:00.000Z', last_error: null,
        }];
      }
      return [];
    });

    const digest = await buildDailyDigest(new Date('2026-07-02T10:30:00Z'));
    expect(digest).toContain('Today’s scheduled jobs (3)');
    expect(digest).toContain('Critical Job — recovered (1 failed, 1 succeeded)');
    expect(digest).toContain('Noncritical Job — pending (scheduled later today)');
    expect(digest).toContain('2026-07-02 IST');
  });

  // 2026-11-13 (AF-20261113-23): the 08:15 digest listed 57 of 64 jobs as "pending (scheduled later
  // today)", burying the 3 lines that mattered. Many pending lines collapse to one count.
  it('collapses a long run of not-yet-due jobs into one line and leaves real statuses alone', () => {
    const pending = (n: number) => `🕒 Job ${n} — pending (scheduled later today)`;
    const lines = ['✅ A — succeeded (1 run)', ...Array.from({ length: 9 }, (_, i) => pending(i)), '❌ B — late/missed (2h late)'];
    const out = collapsePendingRunSheet(lines);
    expect(out).toEqual(['✅ A — succeeded (1 run)', '❌ B — late/missed (2h late)', '🕒 9 more jobs scheduled later today, not yet due']);
    // a handful of pending jobs (the evening digest) stays itemised
    const few = ['✅ A — succeeded (1 run)', pending(1), pending(2)];
    expect(collapsePendingRunSheet(few)).toEqual(few);
  });

  it('does not call a due-but-unrecorded job healthy merely because its grace window is open', async () => {
    const digest = await buildDailyDigest(new Date('2026-07-02T10:30:00Z'));
    expect(digest).toContain('Critical Job — awaiting completion (within grace)');
    expect(digest).not.toContain('Critical Job — succeeded');
  });

  it('reports a recovery in "Changed since last report" when a previously-stale item turns healthy', async () => {
    mockDbGet.mockResolvedValue({
      value: JSON.stringify({ 'registry:critical-job': 'ontime', 'script:technical-scan': 'stale' }),
    });
    mockGetLateJobs.mockResolvedValue([]); // critical-job on time again
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'success', lastRunAt: '2026-07-02T09:00:00Z', critical: true },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Changed since last report');
    expect(digest).toContain('Technical Signal Scan');
    expect(digest).toContain('recovered');
    expect(digest).not.toContain('Needs attention');
  });

  it('reports a compact "all healthy, unchanged" summary when nothing changed and nothing is wrong', async () => {
    mockDbGet.mockResolvedValue({
      value: JSON.stringify({ 'registry:critical-job': 'ontime', 'registry:noncritical-job': 'ontime', 'script:technical-scan': 'success' }),
    });
    mockGetLateJobs.mockResolvedValue([]);
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'success', lastRunAt: '2026-07-02T09:00:00Z', critical: true },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Nothing changed since the last report');
    expect(digest).toContain('3 other job(s) healthy and unchanged');
    expect(digest).not.toContain('Needs attention');
    expect(digest).not.toContain('Changed since last report');
  });

  it('persists the current state for the next run to diff against', async () => {
    mockGetLateJobs.mockResolvedValue([]);
    mockGetSystemStatus.mockResolvedValue([
      { id: 'technical-scan', label: 'Technical Signal Scan', runState: 'success', lastRunAt: '2026-07-02T09:00:00Z', critical: true },
    ]);
    await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(mockDbRun).toHaveBeenCalled();
    const call = mockDbRun.mock.calls[0] as unknown as [string, any[]];
    const saved = JSON.parse(call[1][1]);
    expect(saved).toMatchObject({ 'registry:critical-job': 'ontime', 'script:technical-scan': 'success' });
  });

  it('lists a failing critical data-quality check under "Needs attention" and reads it from the persisted table, not a fresh run', async () => {
    mockGetLateJobs.mockResolvedValue([]);
    mockGetSystemStatus.mockResolvedValue([]);
    mockGetLatestDataQualityResults.mockResolvedValue([
      { id: 'ohlcv-freshness-coverage', label: 'OHLCV freshness', category: 'ohlcv', critical: true, status: 'fail', detail: 'Latest bar is 6.0d old' },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Needs attention');
    expect(digest).toContain('OHLCV freshness');
    expect(digest).toContain('Latest bar is 6.0d old');
    expect(mockRunDataQualityChecks).not.toHaveBeenCalled();
  });

  it('reports fail-to-warn as mitigated but still warning, rather than fully recovered', async () => {
    mockDbGet.mockResolvedValue({
      value: JSON.stringify({ 'dq:ur-engine-dispersion-collapse': 'fail' }),
    });
    mockGetLatestDataQualityResults.mockResolvedValue([{
      id: 'ur-engine-dispersion-collapse',
      label: 'ML dispersion',
      category: 'scoring',
      critical: false,
      status: 'warn',
      detail: 'raw source remains dispersed; blend is deliberately excluded',
    }]);
    const digest = await buildDailyDigest(new Date('2026-10-15T00:30:00Z'));
    expect(digest).toContain('no longer failing; remains warn');
    expect(digest).toContain('deliberately excluded');
    expect(digest).not.toContain('ML dispersion — recovered');
  });

  // job-runtime-audit (2026-08-19): the deterministic, dailyable slice of that audit.
  // 2026-09-02: source switched from job_heartbeat lifetime ratios to job_run_history's
  // rolling-7-day window (a decommissioned job's lifetime ratio was being reported as
  // current health); the mock rows follow the new query shape.
  it('flags a job whose failure rate crosses the warn threshold with enough runs to mean something', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => sql?.includes('daily-job-run-sheet') ? [] : [
      { job_name: 'ml-daily-ops', total: 89, fails: 44 },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Job-runtime health');
    expect(digest).toContain('ml-daily-ops');
    expect(digest).toContain('49%');
  });

  it('calls a high trailing fail rate historical when the latest run recovered', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => sql?.includes('daily-job-run-sheet') ? [] : [
      { job_name: 'morning-brief', total: 5, fails: 2, latest_status: 'success' },
    ]);
    const digest = await buildDailyDigest(new Date('2026-10-14T15:30:00Z'));
    expect(digest).toContain('morning-brief');
    expect(digest).toContain('latest run recovered');
    expect(digest).not.toContain('morning-brief` failing');
  });

  // 2026-11-13 (AF-20261113-21): screener-performance runs once per weekday, so it reaches the
  // 5-run floor only if no weekday is missed; it failed on 11-11 and 11-12 (4 runs in 7 days) and
  // no digest said so.
  it('flags a low-frequency job whose last two runs both failed, even below the run floor', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => sql?.includes('daily-job-run-sheet') ? [] : [
      { job_name: 'screener-performance', total: 4, fails: 2, latest_status: 'failed', last_two_failed: true },
    ]);
    const digest = await buildDailyDigest(new Date('2026-11-13T02:45:00Z'));
    expect(digest).toContain('Job-runtime health');
    expect(digest).toContain('screener-performance');
    expect(digest).toContain('failed its last 2 runs');
  });

  it('the fail-rate query reads low-frequency jobs and reports whether the last two runs failed', async () => {
    const queries: string[] = [];
    mockDbAll.mockImplementation(async (sql?: string) => { if (sql) queries.push(sql); return []; });
    await buildDailyDigest(new Date('2026-11-13T02:45:00Z'));
    const q = queries.find(s => s.includes('last_two_failed'));
    expect(q, 'fail-rate query must select last_two_failed').toBeDefined();
    expect(q).toMatch(/HAVING COUNT\(\*\) >= 2/);
  });

  it('does not flag a low-frequency job that failed once and then recovered', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => sql?.includes('daily-job-run-sheet') ? [] : [
      { job_name: 'screener-performance', total: 4, fails: 1, latest_status: 'success', last_two_failed: false },
    ]);
    const digest = await buildDailyDigest(new Date('2026-11-13T02:45:00Z'));
    expect(digest).not.toContain('Job-runtime health');
  });

  it('does not flag a job below the fail-rate threshold or with too few runs to judge', async () => {
    mockDbAll.mockImplementation(async (sql?: string) => sql?.includes('daily-job-run-sheet') ? [] : [
      { job_name: 'healthy-job', total: 40, fails: 2 }, // 5% -- fine
    ]);
    // fewer than MIN_RUNS_FOR_FAIL_RATE total runs is filtered at the query level (the HAVING
    // clause), so only the healthy row reaches the flag logic.
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).not.toContain('Job-runtime health');
  });

  it('deduplicates only the proven double-recording parents before computing fail rates', async () => {
    const queries: string[] = [];
    mockDbAll.mockImplementation(async (sql?: string) => {
      if (sql) queries.push(sql);
      return [];
    });
    await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    const failRateSql = queries.find(sql => sql.includes("interval '7 days'")) ?? '';
    expect(failRateSql).toContain('LAG(ran_at)');
    expect(failRateSql).toContain("interval '1 second'");
    expect(failRateSql).toContain("job_name NOT IN ('confluence-outcomes', 'outcome-resolver', 'quant-scoring'");
    expect(failRateSql).not.toContain("'news-sentiment'");
  });

  it('flags a job with more than one real catch-up queued in the last 24h', async () => {
    // getRecentCatchupCounts reads TWO files (today + yesterday); mockImplementationOnce so the
    // "yesterday" call still hits the default ENOENT throw instead of double-reading this content.
    mockReadFileSync.mockImplementationOnce(() =>
      [
        '{"message":"[QUEUE] Job trendlyne-midweek-batch in trendlyne-midweek missed its scheduled run. Catch-up queued with a 110min stagger."}',
        '{"message":"[QUEUE] Job trendlyne-midweek-batch in trendlyne-midweek missed its scheduled run. Catch-up queued with a 75min stagger."}',
      ].join('\n'),
    );
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).toContain('Job-runtime health');
    expect(digest).toContain('trendlyne-midweek-batch');
    expect(digest).toContain('2 catch-ups');
  });

  it('does not flag a job with exactly one real catch-up (one genuine outage, correctly caught once)', async () => {
    mockReadFileSync.mockImplementationOnce(() =>
      '{"message":"[QUEUE] Job ml-daily-ops in ml-daily-ops missed its scheduled run. Catch-up queued with a 55min stagger."}',
    );
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).not.toContain('Job-runtime health');
  });

  it('does not count a deduped "skipping duplicate catch-up" line as a real catch-up', async () => {
    mockReadFileSync.mockImplementationOnce(() =>
      [
        '{"message":"[QUEUE] Job ml-daily-ops in ml-daily-ops missed its scheduled run. Catch-up queued with a 55min stagger."}',
        '{"message":"[QUEUE] Job ml-daily-ops in ml-daily-ops missed its scheduled run, but an instance is already active/waiting/delayed -- skipping duplicate catch-up."}',
      ].join('\n'),
    );
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z'));
    expect(digest).not.toContain('Job-runtime health');
  });

  it('does not mislabel catch-ups from two distinct scheduler outages as duplicate detection', async () => {
    mockReadFileSync.mockImplementationOnce(() =>
      [
        '{"timestamp":"2026-10-14T08:16:19.000Z","message":"[QUEUE] Job nse-announcements-refresh in news-sentiment missed its scheduled run. Catch-up queued with a 0min stagger."}',
        '{"timestamp":"2026-10-14T12:03:00.000Z","message":"[QUEUE] Job nse-announcements-refresh in news-sentiment missed its scheduled run. Catch-up queued with a 30min stagger."}',
      ].join('\n'),
    );
    const digest = await buildDailyDigest(new Date('2026-10-14T15:30:00Z'));
    expect(digest).not.toContain('repeated missed-run detection');
  });

  it('does not chain separate outages through an intermediate event outside one 30-minute window', async () => {
    mockReadFileSync.mockImplementationOnce(() =>
      [
        '{"timestamp":"2026-10-14T08:00:00.000Z","message":"[QUEUE] Job chained-catchup in shared missed its scheduled run. Catch-up queued with a 0min stagger."}',
        '{"timestamp":"2026-10-14T08:25:00.000Z","message":"[QUEUE] Job chained-catchup in shared missed its scheduled run. Catch-up queued with a 0min stagger."}',
        '{"timestamp":"2026-10-14T08:50:00.000Z","message":"[QUEUE] Job chained-catchup in shared missed its scheduled run. Catch-up queued with a 0min stagger."}',
      ].join('\n'),
    );
    const digest = await buildDailyDigest(new Date('2026-10-14T15:30:00Z'));
    expect(digest).toContain('2 catch-ups inside one 30-minute outage window');
    expect(digest).not.toContain('3 catch-ups inside one 30-minute outage window');
  });

  it('does not count clustered events outside the stated trailing 24-hour window', async () => {
    mockReadFileSync.mockImplementationOnce(() =>
      [
        '{"timestamp":"2026-10-13T13:00:00.000Z","message":"[QUEUE] Job old-catchup in shared missed its scheduled run. Catch-up queued with a 0min stagger."}',
        '{"timestamp":"2026-10-13T13:05:00.000Z","message":"[QUEUE] Job old-catchup in shared missed its scheduled run. Catch-up queued with a 0min stagger."}',
      ].join('\n'),
    );
    const digest = await buildDailyDigest(new Date('2026-10-14T15:30:00Z'));
    expect(digest).not.toContain('old-catchup');
  });

  it('does NOT report Saturday jobs as late in a weekday digest', async () => {
    mockGetLateJobs.mockResolvedValue([
      { job: 'saturday-job', label: 'Saturday Job', expectedAt: new Date('2026-06-27T02:00:00Z'), hoursLate: 133, lastError: 'failed on sat' },
    ]);
    const digest = await buildDailyDigest(new Date('2026-07-02T15:30:00Z')); // Thursday
    expect(digest).not.toContain('Saturday Job');
    expect(digest).not.toContain('Needs attention');
  });

  it('excludes Saturday jobs and skipped weekday jobs from digest on a trading holiday', async () => {
    mockIsDeliberatelyIdleOccurrence.mockReturnValue(true);
    mockGetLateJobs.mockResolvedValue([
      { job: 'saturday-job', label: 'Saturday Job', expectedAt: new Date('2026-09-12T02:00:00Z'), hoursLate: 100, lastError: null },
      { job: 'critical-job', label: 'Critical Job', expectedAt: new Date('2026-09-16T10:00:00Z'), hoursLate: 2, lastError: null },
    ]);
    const digest = await buildDailyDigest(new Date('2026-09-16T17:50:00Z')); // Wednesday holiday
    expect(digest).toContain('Trading holiday');
    expect(digest).not.toContain('Saturday Job');
    expect(digest).not.toContain('Critical Job');
    expect(digest).not.toContain('Needs attention');
    expect(digest).not.toContain('Changed since last report');
  });
});

describe('daily digest lists ledger rows due for recheck (AF-20261127-07)', () => {
  const ledger = [
    '| ID | Found | Class | Finding | Lane | Status | Immunized | Closed |',
    '|---|---|---|---|---|---|---|---|',
    '| AF-20261001-01 | 2026-10-01 | c | f | EVIDENCE | Open: EVIDENCE. Recheck: 2026-11-27. | | |',
    '| AF-20261001-02 | 2026-10-01 | c | f | EVIDENCE | Open: EVIDENCE. Recheck: 2026-12-27. | | |',
  ].join('\n');

  it('names the due row and not the future one', async () => {
    mockGetLateJobs.mockResolvedValue([]);
    mockReadFileSync.mockImplementation((p: unknown) => {
      if (String(p).includes('audit-findings.md')) return ledger;
      throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' });
    });
    const text = await buildDailyDigest(new Date('2026-11-28T03:00:00Z'));
    expect(text).toContain('AF-20261001-01');
    expect(text).not.toContain('AF-20261001-02');
  });

  it('names every due study in words, even behind ten older rows (owner, 2027-01-02)', async () => {
    const row = (n: number, status: string) =>
      `| AF-20261001-${n} | 2026-10-01 | c | f | EVIDENCE | Open: EVIDENCE. ${status} | | |`;
    const older = Array.from({ length: 12 }, (_, i) => row(10 + i, 'Recheck: 2026-11-01.'));
    const studies = Array.from({ length: 11 }, (_, i) => row(40 + i, `Recheck: 2026-11-27. Study: "test_number ${i}".`));
    mockGetLateJobs.mockResolvedValue([]);
    mockReadFileSync.mockImplementation((p: unknown) => {
      if (String(p).includes('audit-findings.md')) {
        return [ledger.split('\n').slice(0, 2).join('\n'), ...older, ...studies, row(60, 'Recheck: 2026-12-27. Study: "later one".')].join('\n');
      }
      throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' });
    });
    const text = await buildDailyDigest(new Date('2026-11-28T03:00:00Z'));
    expect(text).toContain('Studies due (11)');
    for (let i = 0; i < 11; i++) expect(text).toContain(`test number ${i} (\`AF-20261001-${40 + i}\`, since 2026-11-27)`);
    expect(text).not.toContain('later one');
    expect(text).toContain('Ledger rows due for recheck (12)');
    expect(text).toContain('and 2 more');
  });
});
