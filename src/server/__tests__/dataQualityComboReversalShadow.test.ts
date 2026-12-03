import { readFileSync } from 'fs';
import { join } from 'path';
import { describe, it, expect } from 'vitest';

/**
 * AF-20261203-01: the combined reversal + delivery forward arm is only evidence if it keeps accumulating. Pins that
 * ml-daily-ops runs it with --persist and that its freshness check fires on a missing or stale snapshot and on a
 * cohort skipped for missing signals (a day absent from the bhavcopy source).
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityComboReversalShadow.test.ts runs real SQL and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbGet, dbRun } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

const check = () => DATA_QUALITY_CHECKS.find(c => c.id === 'combo-reversal-shadow-freshness')!;
const NOW = new Date('2026-12-09T12:00:00+05:30'); // a Wednesday
const status = (row: Record<string, any> | undefined) => check().evaluate(row, NOW).status;

describe('combo-reversal-shadow-freshness', () => {
  it('reads the skipped-cohort count out of the stored snapshot', async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = 'combo_reversal_shadow'`);
    await dbRun(`INSERT INTO "${SCHEMA}".app_settings (key, value, "updatedAt")
                 VALUES ('combo_reversal_shadow', '{"no_signal_cohorts":2,"cohorts":[]}', now())`);
    const row = await dbGet(check().sql, check().params ?? []) as Record<string, any>;
    expect(Number(row.no_signal)).toBe(2);
    expect(row.last_date).toBeTruthy();
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = 'combo_reversal_shadow'`);
  });

  it('warns when the arm has never written a snapshot', () => {
    expect(status(undefined)).toBe('warn');
  });

  it('passes on a snapshot from the last run with no skipped cohort', () => {
    expect(status({ last_date: '2026-12-08T22:30:00+05:30', no_signal: 0 })).toBe('pass');
  });

  it('fails once the arm has stopped accumulating', () => {
    expect(status({ last_date: '2026-11-27T22:30:00+05:30', no_signal: 0 })).toBe('fail');
  });

  it('warns when a cohort was skipped for missing signals although the snapshot is fresh', () => {
    expect(status({ last_date: '2026-12-08T22:30:00+05:30', no_signal: 1 })).toBe('warn');
  });

  it('ml-daily-ops runs the arm with --persist and records its failure', () => {
    const queues = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');
    expect(queues).toMatch(
      /await runPython\('combo_reversal_shadow\.py', \['--persist'\], [^)]*\)\n\s*\.catch\(e => T\.fail\('combo_reversal_shadow', e\)\);/,
    );
  });
});
