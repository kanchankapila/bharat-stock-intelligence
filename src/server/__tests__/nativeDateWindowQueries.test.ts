import { describe, it, expect, beforeEach } from 'vitest';

// 2026-12-04: `deal_date` / `event_date` became native DATE in the 2026-09-03 migration, and
// sqlTranslate renders date('now', ...) as TEXT, so both procedures failed on every call with
// `operator does not exist: date >= text` (Market Command's deal feed and the economic calendar).
const { dbRun } = await import('../dbAsync');
const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');
const caller = createCallerFactory(appRouter)({} as any);

describe('date-window queries on native DATE columns', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM institutional_deal_signals WHERE symbol = 'ZZDATEWIN'`);
    await dbRun(`DELETE FROM eco_calendar WHERE calendar_id LIKE 'zzdatewin-%'`);
  });

  it('getInstitutionalDealHistory keeps only deals inside the window', async () => {
    await dbRun(`INSERT INTO institutional_deal_signals (id, symbol, action, deal_date)
                 VALUES ('zzdatewin-new', 'ZZDATEWIN', 'BUY', CURRENT_DATE - 3),
                        ('zzdatewin-old', 'ZZDATEWIN', 'BUY', CURRENT_DATE - 30)`);
    const rows = await caller.getInstitutionalDealHistory({ symbol: 'ZZDATEWIN', days: 14 });
    expect(rows.map((r: any) => r.action)).toEqual(['BUY']);
    expect(rows).toHaveLength(1);
  });

  it('getEconomicCalendar returns upcoming events only', async () => {
    await dbRun(`INSERT INTO eco_calendar (calendar_id, event_date, event_time, event_name)
                 VALUES ('zzdatewin-future', CURRENT_DATE + 2, '10:00', 'ZZ future'),
                        ('zzdatewin-past', CURRENT_DATE - 2, '10:00', 'ZZ past')`);
    const rows = await caller.getEconomicCalendar();
    const names = rows.map((r: any) => r.event_name);
    expect(names).toContain('ZZ future');
    expect(names).not.toContain('ZZ past');
  });
});
