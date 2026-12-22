import { describe, it, expect, beforeEach } from 'vitest';

/**
 * `ml-signal-columns-populated`: a nightly run that fails on an unrelated step still writes the ML
 * columns, so the check must grade the day before the last RUN, not the last fully successful run.
 * Anchored on success, it kept reporting 2026-12-16 as dead on 12-22 although every later day was
 * written. Runs the check's real SQL against the vitest throwaway schema.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityMlSignalColumns.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

async function run() {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'ml-signal-columns-populated')!;
  return check.evaluate((await dbGet(check.sql, check.params ?? [])) as Record<string, any> | undefined, new Date());
}
const ms = (day: string) => `(extract(epoch from (DATE '${day}' + TIME '16:00')) * 1000)::bigint`;

async function seed(day: string, written: boolean) {
  const p = written ? 0.5 : 'NULL';
  await dbRun(`INSERT INTO "${SCHEMA}".technical_signals (symbol, date, win_probability, calibrated_win_probability, breakout_probability)
               VALUES ('PROBE', DATE '${day}', ${p}, ${p}, ${p})`);
}
async function heartbeat(lastSuccess: string, lastRun: string, status: string) {
  await dbRun(`INSERT INTO "${SCHEMA}".job_heartbeat (job_name, last_status, last_run_at, last_success_at)
               VALUES ('ml-daily-ops', '${status}', ${ms(lastRun)}, ${ms(lastSuccess)})`);
}

describe('ml-signal-columns-populated', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".technical_signals`);
    await dbRun(`DELETE FROM "${SCHEMA}".job_heartbeat WHERE job_name = 'ml-daily-ops'`);
    await seed('2026-12-16', false);
    await seed('2026-12-18', true);
    await seed('2026-12-21', true);
  });

  it('grades the day before the last run when that run failed on another step', async () => {
    await heartbeat('2026-12-17', '2026-12-21', 'failed');
    expect((await run()).status).toBe('pass');
  });

  it('still fails when the run before a day never wrote it', async () => {
    await heartbeat('2026-12-15', '2026-12-17', 'failed');
    expect((await run()).status).toBe('fail');
  });
});
