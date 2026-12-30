import { beforeEach, expect, it } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) throw new Error('writes fixture rows: needs VITEST_PG_SCHEMA');
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');
const status = async (id: string) => {
  const c = DATA_QUALITY_CHECKS.find((x) => x.id === id)!;
  return c.evaluate(await dbGet<any>(c.sql, c.params ?? []) ?? undefined, new Date()).status;
};

beforeEach(async () => { await dbRun('DELETE FROM eco_calendar'); });

// One table, two sources (AF-20261204-07): fresh rows of one must not hide that the other has stopped.
it('judges each source of the economic calendar by its own rows', async () => {
  const put = (id: string, ago: number, event: number) => dbRun(`INSERT INTO eco_calendar (calendar_id, event_date, event_name, fetched_at)
    VALUES ('${id}', CURRENT_DATE + ${event}, 'x', (now() - interval '${ago} days')::text)`);
  await put('445', 40, -40); await put('IS-1', 0, 28);
  expect(await status('eco-calendar-recency')).not.toBe('pass');
  expect(await status('eco-calendar-coming-events-recency')).toBe('pass');
});
