import { describe, it, expect, vi } from 'vitest';

// Mutable per-test fixture so individual `it` blocks can simulate a job_heartbeat row
// without redefining the whole vi.mock factory (hoisting rules require the mock itself to
// stay static, but the closed-over object it reads can be reassigned per test).
const jobHeartbeatRows: any[] = [];

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async (sql: string) => {
    if (sql.includes('app_settings')) return undefined;
    // trendlyne-midweek's getLastRunAt reads a bare 'YYYY-MM-DD' (no time) from
    // MIN(MAX(date)) over two DATE columns -- simulate a genuinely successful run on the
    // expected Tuesday occurrence to exercise the date-only-vs-cron-time comparison below.
    if (sql.includes('trendlyne_adv_tech_daily') || sql.includes('trendlyne_price_analysis')) {
      return { t: '2026-08-04' };
    }
    if (sql.includes('market_regimes')) return { t: '2026-07-05T11:12:07.704Z' };
    if (sql.includes('screener_weight_history')) return { t: '2026-11-29T07:40:28.165Z' };
    return { t: null };
  }),
  dbAll: vi.fn(async (sql: string) => {
    if (sql.includes('app_settings')) return [];
    if (sql.includes('job_heartbeat')) return jobHeartbeatRows;
    return [];
  }),
  dbRun: vi.fn(async () => {}),
}));

import { getSystemStatus } from '../routers/monitor.router';
import { MONITOR_SCRIPTS } from '../routers/monitor.router';
import { dbGet } from '../dbAsync';

describe('getSystemStatus (extracted)', () => {
  it('returns one entry per MONITOR_SCRIPTS item with a runState', async () => {
    const status = await getSystemStatus();
    expect(status.length).toBe(MONITOR_SCRIPTS.length);
    for (const s of status) {
      expect(['never', 'running', 'success', 'failed', 'stale', 'disabled']).toContain(s.runState);
    }
  });

  it('does not report the intentionally unscheduled company-profile job as failed without a key', async () => {
    const status = await getSystemStatus(new Date('2026-11-02T01:30:00Z'));
    const profiles = status.find(s => s.id === 'company-profiles-sync');

    expect(process.env.GEMINI_API_KEY).toBeFalsy();
    expect(process.env.LM_STUDIO_BASE_URL).toBeFalsy();
    expect(profiles).toMatchObject({
      runState: 'disabled',
      disabledReason: 'GEMINI_API_KEY and LM_STUDIO_BASE_URL not set (AF-20261017-08)',
    });
  });

  it('does not permanently flag a date-only cron entry stale on the same day as its own success', async () => {
    // 2026-08-09 (Sunday) is before the NEXT Tuesday occurrence (08-11) of trendlyne-midweek's
    // '30 14 * * 2' cron -- the most recent expected occurrence is 08-04, which is exactly what
    // the mocked success date is. A date-only value compared as UTC midnight (< the cron's own
    // 14:30 UTC fire time on that same date) would incorrectly read as 'stale' forever; end-of-day
    // is the fix under test.
    const status = await getSystemStatus(new Date('2026-08-09T06:00:00Z'));
    const midweek = status.find(s => s.id === 'trendlyne-midweek');
    expect(midweek).toBeDefined();
    expect(midweek!.runState).not.toBe('stale');
  });

  it('uses the declared parent heartbeat for an always-run child step', async () => {
    // financial-ratios is executed on every trendlyne-ratios-monthly run, but its output table
    // deliberately changes only on the fetcher's 20-day smart cadence. Treating table writes as
    // job executions made a clean no-op week look like a missed job. The parent can be used as
    // execution evidence because it fails whenever this child step fails.
    jobHeartbeatRows.length = 0;
    jobHeartbeatRows.push({
      job_name: 'trendlyne-ratios-monthly',
      last_status: 'success',
      last_run_at: new Date('2026-10-03T00:47:56Z').getTime(),
      last_success_at: new Date('2026-10-03T00:47:56Z').getTime(),
      last_error: null,
      run_count: 21,
      fail_count: 0,
    });

    const status = await getSystemStatus(new Date('2026-10-09T12:00:00Z'));
    const ratios = status.find(s => s.id === 'financial-ratios');
    expect(ratios).toBeDefined();
    expect(ratios!.runState).toBe('success');
    expect(ratios!.lastSuccessAt).toBe('2026-10-03T00:47:56.000Z');
  });

  it('counts no whole tables when the caller does not show the stats', async () => {
    vi.mocked(dbGet).mockClear();
    await getSystemStatus(new Date('2026-08-09T06:00:00Z'), { withStats: false });
    const counts = vi.mocked(dbGet).mock.calls.map(([sql]) => sql).filter(sql => /COUNT\(/i.test(sql));
    expect(counts).toEqual([]);
  });

  it('uses schema-scoped, normalized planner estimates for large-table stats', async () => {
    vi.mocked(dbGet).mockClear();
    await getSystemStatus();

    const statsQueries = vi.mocked(dbGet).mock.calls
      .map(([sql]) => sql)
      .filter(sql => sql.includes('pg_stats') || sql.includes('pg_class'));
    expect(statsQueries.length).toBeGreaterThan(0);
    expect(statsQueries.every(sql => sql.includes('current_schema()'))).toBe(true);
    expect(statsQueries.some(sql => sql.includes('s.n_distinct < 0'))).toBe(true);
    expect(statsQueries.every(sql => !sql.includes("'public."))).toBe(true);
  });

  // 2026-08-11: runState used to be computed purely from app_settings.monitor_<id> (rawState),
  // which only triggerScript's manual "run now" tRPC path ever writes -- a script driven by its
  // normal BullMQ schedule (regime-detector included) never touches it. That script's real
  // failures land in job_heartbeat via recordHeartbeat()/updateMonitorState() instead, a
  // completely different store this computation never consulted, so a genuinely failed
  // scheduled run always degraded to a bare 'stale' label with the real error hidden. Fixed by
  // also reading job_heartbeat.last_status/last_error.
  it('surfaces a real job_heartbeat failure as runState "failed", not just "stale" (regression 2026-08-11)', async () => {
    jobHeartbeatRows.length = 0;
    jobHeartbeatRows.push({
      job_name: 'regime-detector',
      last_status: 'failed',
      // Attempted (and failed) well after market_regimes' last real write (2026-07-05 per the
      // dbGet mock above) -- i.e. this failure is genuinely why nothing fresher landed.
      last_run_at: new Date('2026-08-11T05:00:00Z').getTime(),
      last_success_at: null,
      last_error: '[HMM] No model at .../hmm_regime.pkl — run --mode train first',
      run_count: 40,
      fail_count: 6,
    });

    const status = await getSystemStatus(new Date('2026-08-11T09:00:00Z'));
    const regime = status.find(s => s.id === 'regime-detector');
    expect(regime).toBeDefined();
    expect(regime!.runState).toBe('failed');
    expect(regime!.error).toMatch(/run --mode train first/);
  });

  it('reports the failed attempt time separately from the last successful output time', async () => {
    jobHeartbeatRows.length = 0;
    jobHeartbeatRows.push({
      job_name: 'strategy-optimizer',
      last_status: 'failed',
      last_run_at: new Date('2026-12-06T05:00:00Z').getTime(),
      last_success_at: new Date('2026-11-29T07:40:28.165Z').getTime(),
      last_error: 'connection closed',
      run_count: 10,
      fail_count: 1,
    });

    const status = await getSystemStatus(new Date('2026-12-10T12:00:00Z'));
    const optimizer = status.find(s => s.id === 'strategy-optimizer');
    expect(optimizer).toMatchObject({
      runState: 'failed',
      lastRunAt: '2026-11-29T07:40:28.165Z',
      lastFailureAt: '2026-12-06T05:00:00.000Z',
    });
  });

  it('still reports "stale" (not "failed") when job_heartbeat has no failure evidence at all', async () => {
    jobHeartbeatRows.length = 0; // no heartbeat row -- e.g. a script that never once recorded one
    const status = await getSystemStatus(new Date('2026-08-11T09:00:00Z'));
    const regime = status.find(s => s.id === 'regime-detector');
    expect(regime).toBeDefined();
    expect(regime!.runState).toBe('stale');
  });

  it('does not let a STALE prior failure (superseded by a later heartbeat-less success) mask as "failed"', async () => {
    jobHeartbeatRows.length = 0;
    jobHeartbeatRows.push({
      job_name: 'regime-detector',
      last_status: 'failed',
      // This failed attempt predates market_regimes' last real write (2026-07-05) -- a later,
      // real success happened without going through the heartbeat path again, so the failure
      // is stale evidence, not the reason for today's staleness.
      last_run_at: new Date('2026-06-01T05:00:00Z').getTime(),
      last_success_at: null,
      last_error: 'some older, since-resolved error',
      run_count: 10,
      fail_count: 1,
    });

    const status = await getSystemStatus(new Date('2026-08-11T09:00:00Z'));
    const regime = status.find(s => s.id === 'regime-detector');
    expect(regime).toBeDefined();
    expect(regime!.runState).toBe('stale');
  });
});

// AF-20261113-22 follow-up (Opus review 2026-11-13): only a TRANSIENT connection failure may mark a
// probe as failed-to-look and suppress the page. A broken probe (dropped table, renamed column) must
// still read as stale and page, or a critical engine could go dark for good.
describe('getSystemStatus probeFailed', () => {
  async function withFeatureProbeError(message: string) {
    const orig = (dbGet as any).getMockImplementation();
    (dbGet as any).mockImplementation(async (sql: string, ...rest: unknown[]) => {
      if (sql.includes('FROM feature_store WHERE date')) throw new Error(message);
      return orig(sql, ...rest);
    });
    try {
      const status = await getSystemStatus(new Date('2026-11-12T18:26:00Z'));
      return status.find(s => s.id === 'feature-engineering') as any;
    } finally {
      (dbGet as any).mockImplementation(orig);
    }
  }

  it('does not set probeFailed for a non-transient probe error, so the alert still fires', async () => {
    const fe = await withFeatureProbeError('relation "feature_store" does not exist');
    expect(fe.probeFailed).toBe(false);
  });

  it('sets probeFailed when the probe could not get a connection', async () => {
    const fe = await withFeatureProbeError('timeout exceeded when trying to connect');
    expect(fe.probeFailed).toBe(true);
  }, 30_000);
});
