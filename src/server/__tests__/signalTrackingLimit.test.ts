import { describe, it, expect, beforeEach } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('signalTrackingLimit.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun } = await import('../dbAsync');
const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');
const caller = createCallerFactory(appRouter)({} as any);

// AF-20261217-09: getSignalTracking returned every row of the window (31.6 MB / 2.9 s for the default 30 days,
// 83.6 MB / 7.9 s for 90) to a page that shows 40. `limit` keeps the newest N; callers that pass none are unchanged.
describe('getSignalTracking limit', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".unified_signals WHERE symbol LIKE 'TRKLIM%'`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".unified_signals (symbol, signal_source, signal_type, signal_generated_at)
       SELECT 'TRKLIM' || g, 'technical', 'BUY', now() - g * interval '1 minute' FROM generate_series(1, 12) AS g`);
  });

  it('returns only the newest N rows when a limit is given', async () => {
    const rows = await caller.getSignalTracking({ days: 30, limit: 5 });
    expect(rows.map((r: any) => r.symbol)).toEqual(['TRKLIM1', 'TRKLIM2', 'TRKLIM3', 'TRKLIM4', 'TRKLIM5']);
  });

  it('is unchanged without a limit: every row of the window, newest first', async () => {
    const rows = await caller.getSignalTracking({ days: 30 });
    const ours = rows.filter((r: any) => String(r.symbol).startsWith('TRKLIM'));
    expect(ours).toHaveLength(12);
    expect(ours[0].symbol).toBe('TRKLIM1');
  });
});
