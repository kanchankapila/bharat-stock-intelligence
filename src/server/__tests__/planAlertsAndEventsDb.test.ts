import { describe, it, expect, beforeEach, vi } from 'vitest';

/**
 * The real SQL of recPlanAlerts / planEvents against the vitest throwaway schema (column types from
 * db/schema.postgres.sql). The mocked tests beside them could not see either defect:
 *  - STRONG_BUY plans (the highest conviction) were excluded by `rec_type = 'BUY'`;
 *  - `record_date LIKE ...` on a DATE column raises in Postgres, and fetchPlanEvents' callers swallow
 *    the error, so every plan silently showed no ex-date tag.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('planAlertsAndEventsDb.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const mockSend = vi.hoisted(() => vi.fn());
vi.mock('../telegramService', () => ({
  sanitizeMarkdown: (s: string) => s,
  telegramService: { isConfigured: async () => true, sendMarkdownMessage: mockSend },
}));
const { dbRun } = await import('../dbAsync');
const { checkRecPlanHits } = await import('../recPlanAlerts');
const { fetchPlanEvents } = await import('../planEvents');

const NOW = new Date('2026-11-19T06:00:00Z'); // 11:30 IST

describe('recPlanAlerts SQL (AF-20261117-15)', () => {
  beforeEach(async () => {
    mockSend.mockReset();
    await dbRun(`DELETE FROM "${SCHEMA}".recommendation_log WHERE symbol IN ('SBUY', 'PBUY')`);
    await dbRun(`DELETE FROM "${SCHEMA}".intraday_ohlcv WHERE symbol IN ('SBUY', 'PBUY')`);
  });

  it('alerts a STRONG_BUY plan as well as a BUY plan', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, target_1)
       VALUES ('SBUY', 'STRONG_BUY', '2026-11-18', now(), 'swing', 't', 'ACTIVE', 100, 95, 110),
              ('PBUY', 'BUY',        '2026-11-18', now(), 'swing', 't', 'ACTIVE', 100, 95, 110)`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m'),
              ('PBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m')`);
    mockSend.mockResolvedValue(true);
    const res = await checkRecPlanHits(NOW);
    expect(res.alerted).toBe(2);
    expect(String(mockSend.mock.calls[0][0])).toContain('SBUY');
  });

  it('does not alert intraday plans, whose graded net is negative (AF-20261217-07)', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, target_1)
       VALUES ('SBUY', 'BUY', '2026-11-18', now(), 'intraday', 'scoring_engine', 'ACTIVE', 100, 95, 110),
              ('PBUY', 'BUY', '2026-11-18', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110)`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m'),
              ('PBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m')`);
    mockSend.mockResolvedValue(true);
    const res = await checkRecPlanHits(NOW);
    expect(res.alerted).toBe(1);
    expect(String(mockSend.mock.calls[0][0])).not.toContain('SBUY');
  });
});

describe('HIT_KIND_SQL classifies by alert order (AF-20261217-04)', () => {
  it('target then a later stop is a target, windowed on the target date; only the same tick is both', async () => {
    const { HIT_AT_SQL, HIT_KIND_SQL } = await import('../recPlanAlerts');
    await dbRun(`DELETE FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%'`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, trailing_stop, target_1, target_alerted_at, stop_alerted_at)
       VALUES ('HKT', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 98, 110, '2026-12-03T05:00:00Z', '2026-12-09T08:00:00Z'),
              ('HKB', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, NULL, 110, '2026-12-03T05:00:01Z', '2026-12-03T05:00:00Z'),
              ('HKR', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 101, 110, NULL, '2026-12-09T08:00:00Z'),
              ('HKL', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 95, 110, NULL, '2026-12-09T08:00:00Z'),
              ('HKN', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, NULL, 110, NULL, NULL)`);
    const { dbAll } = await import('../dbAsync');
    const rows = await dbAll<{ symbol: string; k: string | null }>(
      `SELECT symbol, ${HIT_KIND_SQL} AS k FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%' ORDER BY symbol`);
    expect(Object.fromEntries(rows.map(r => [r.symbol, r.k]))).toEqual({
      HKB: 'BOTH', HKL: 'STOP', HKN: null, HKR: 'STOP', HKT: 'TARGET',
    });
    // The router's window: a target on 12-03 is not a hit inside a window that starts on its later stop's day.
    const inWindow = await dbAll<{ symbol: string }>(
      `SELECT symbol FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%'
          AND (${HIT_AT_SQL} AT TIME ZONE 'Asia/Kolkata')::date >= '2026-12-09'::date ORDER BY symbol`);
    expect(inWindow.map(r => r.symbol)).toEqual(['HKL', 'HKR']);
  });
});

describe('fetchPlanEvents SQL (AF-20261117-14)', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".stock_corporate_action_history WHERE symbol = 'EVT'`);
  });

  it('reads a DATE record_date and tags the ex-date inside the plan window', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".stock_corporate_action_history (symbol, action_type, event_key, record_date)
       VALUES ('EVT', 'dividend', 'k1', '2026-11-24'), ('EVT', 'split', 'k2', '2026-12-15')`);
    const events = await fetchPlanEvents([{ symbol: 'EVT', validUntil: '2026-11-28' }], NOW);
    expect(events.get('EVT')).toEqual(['Ex-dividend 24 Nov']);
  });
});
