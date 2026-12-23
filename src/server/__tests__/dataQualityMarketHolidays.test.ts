import { describe, it, expect, beforeEach } from 'vitest';

/** AF-20261221-09: a year with no market_holidays rows makes every weekday a session. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityMarketHolidays.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');
const check = DATA_QUALITY_CHECKS.find(c => c.id === 'market-holidays-next-year')!;

const read = async () => (await dbGet(check.sql, [])) as Record<string, any>;
const seed = (yearOffset: number) => dbRun(
  `INSERT INTO "${SCHEMA}".market_holidays (date, exchange, description)
   VALUES ((date_trunc('year', CURRENT_DATE) + make_interval(years => ?::int) + interval '25 days')::date, 'NSE', 'x')`, [yearOffset]);

describe('market-holidays-next-year', () => {
  beforeEach(() => dbRun(`DELETE FROM "${SCHEMA}".market_holidays`));

  it('fails when the current year has no holidays', async () => {
    await seed(-1);
    expect(check.evaluate(await read(), new Date()).status).toBe('fail');
  });

  it('warns once the next year is due and missing, and passes when it is stored', async () => {
    await seed(0);
    expect(check.evaluate({ ...await read(), next_year_due: true }, new Date()).status).toBe('warn');
    expect(check.evaluate({ ...await read(), next_year_due: false }, new Date()).status).toBe('pass');
    await seed(1);
    expect(check.evaluate({ ...await read(), next_year_due: true }, new Date()).status).toBe('pass');
  });
});
