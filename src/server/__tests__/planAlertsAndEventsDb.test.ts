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
const { dbAll, dbRun } = await import('../dbAsync');
const { checkRecPlanHits } = await import('../recPlanAlerts');
const { fetchPlanEvents } = await import('../planEvents');

const NOW = new Date('2026-11-19T06:00:00Z'); // 11:30 IST

describe('recPlanAlerts SQL (AF-20261117-15)', () => {
  beforeEach(async () => {
    mockSend.mockReset();
    await dbRun(`DELETE FROM "${SCHEMA}".recommendation_log WHERE symbol IN ('SBUY', 'PBUY')`);
    await dbRun(`DELETE FROM "${SCHEMA}".intraday_ohlcv WHERE symbol IN ('SBUY', 'PBUY')`);
  });

  it('records a STRONG_BUY plan as well as a BUY plan, with the stop level that fired, and sends nothing (AF-20261217-05)', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, trailing_stop, target_1)
       VALUES ('SBUY', 'STRONG_BUY', '2026-11-18', now(), 'swing', 't', 'ACTIVE', 100, 95, 95.5, 110),
              ('PBUY', 'BUY',        '2026-11-18', now(), 'swing', 't', 'ACTIVE', 100, 95, NULL, 110)`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m'),
              ('PBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m')`);
    const res = await checkRecPlanHits(NOW);
    expect(res.stamped).toBe(2);
    expect(mockSend).not.toHaveBeenCalled();
    const rows = await dbAll<{ symbol: string; stop_alerted_level: number; stamped: boolean }>(
      `SELECT symbol, stop_alerted_level, stop_alerted_at IS NOT NULL AS stamped
         FROM "${SCHEMA}".recommendation_log WHERE symbol IN ('SBUY', 'PBUY') ORDER BY symbol`);
    expect(rows).toEqual([
      { symbol: 'PBUY', stop_alerted_level: 95, stamped: true },
      { symbol: 'SBUY', stop_alerted_level: 95.5, stamped: true },
    ]);
  });

  it('does not record intraday plans, whose graded net is negative (AF-20261217-07)', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, target_1)
       VALUES ('SBUY', 'BUY', '2026-11-18', now(), 'intraday', 'scoring_engine', 'ACTIVE', 100, 95, 110),
              ('PBUY', 'BUY', '2026-11-18', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110)`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m'),
              ('PBUY', '2026-11-19T04:00:00Z', 96, 97, 94, 96, 10, '15m')`);
    const res = await checkRecPlanHits(NOW);
    expect(res.stamped).toBe(1);
    const stamped = await dbAll<{ symbol: string }>(
      `SELECT symbol FROM "${SCHEMA}".recommendation_log WHERE symbol IN ('SBUY', 'PBUY') AND stop_alerted_at IS NOT NULL`);
    expect(stamped.map(r => r.symbol)).toEqual(['PBUY']);
  });
});

describe('HIT_KIND_SQL classifies by alert order (AF-20261217-04)', () => {
  it('target then a later stop is a target, windowed on the target date; only the same tick is both', async () => {
    const { HIT_AT_SQL, HIT_KIND_SQL } = await import('../recPlanAlerts');
    await dbRun(`DELETE FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%'`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, trailing_stop, target_1, target_alerted_at, stop_alerted_at, stop_alerted_level)
       VALUES ('HKT', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 98, 110, '2026-12-03T05:00:00Z', '2026-12-09T08:00:00Z', 98),
              ('HKB', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, NULL, 110, '2026-12-03T05:00:01Z', '2026-12-03T05:00:00Z', 90),
              ('HKR', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 101, 110, NULL, '2026-12-09T08:00:00Z', NULL),
              ('HKP', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 103, 110, NULL, '2026-12-09T08:00:00Z', 101),
              ('HKQ', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 103, 110, NULL, '2026-12-09T08:00:00Z', 99),
              ('HKL', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, 95, 110, NULL, '2026-12-09T08:00:00Z', 95),
              ('HKN', 'BUY', '2026-12-01', now(), 'long_term', 't', 'ACTIVE', 100, 90, NULL, 110, NULL, NULL, NULL)`);
    const rows = await dbAll<{ symbol: string; k: string | null }>(
      `SELECT symbol, ${HIT_KIND_SQL} AS k FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%' ORDER BY symbol`);
    expect(Object.fromEntries(rows.map(r => [r.symbol, r.k]))).toEqual({
      HKB: 'BOTH', HKL: 'STOP', HKN: null, HKR: 'STOP', HKT: 'TARGET',
      // AF-20261217-05: judged on the level that fired, never on today's ratcheted trailing_stop (HKQ: 103 now, 99 then).
      HKP: 'TRAIL', HKQ: 'STOP',
    });
    // The router's window: a target on 12-03 is not a hit inside a window that starts on its later stop's day.
    const inWindow = await dbAll<{ symbol: string }>(
      `SELECT symbol FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'HK%'
          AND (${HIT_AT_SQL} AT TIME ZONE 'Asia/Kolkata')::date >= '2026-12-09'::date ORDER BY symbol`);
    expect(inWindow.map(r => r.symbol)).toEqual(['HKL', 'HKP', 'HKQ', 'HKR']);
  });
});

describe('POSITION_START_SQL: one position per stock while its plan is open (AF-20261217-06)', () => {
  it('a re-issued plan joins the open position; the first plan after that position closed starts the next', async () => {
    const { POSITION_START_SQL } = await import('../recPlanAlerts');
    await dbRun(`DELETE FROM "${SCHEMA}".recommendation_log WHERE symbol LIKE 'EP%'`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, target_1, stop_alerted_at, resolved_at)
       VALUES ('EPA', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110, NULL, NULL),
              ('EPA', 'BUY', '2026-11-03', now(), 'long_term', 'scoring_engine', 'ACTIVE', 101, 96, 111, NULL, NULL),
              ('EPB', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110, '2026-11-03T05:00:00Z', NULL),
              ('EPB', 'BUY', '2026-11-03', now(), 'long_term', 'scoring_engine', 'ACTIVE', 99, 94, 109, NULL, NULL),
              ('EPB', 'BUY', '2026-11-04', now(), 'long_term', 'scoring_engine', 'ACTIVE', 99, 94, 109, NULL, NULL),
              ('EPC', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110, NULL, '2026-11-03T12:00:00Z'),
              ('EPC', 'BUY', '2026-11-04', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110, NULL, NULL),
              ('EPD', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'ACTIVE', 100, 95, 110, NULL, NULL),
              ('EPD', 'BUY', '2026-11-03', now(), NULL, 'technical_scan', 'ACTIVE', 100, 95, 110, NULL, NULL)`);
    // EPE: the first plan stops on 11-05 while the 11-03 re-issue is still open; the 11-06 Buy is a re-entry.
    // EPF: an EXPIRED plan that was never stamped or graded closes at its horizon (5 sessions ~ 7 days, 11-09).
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, horizon_days, entry_price, stop_loss, target_1, stop_alerted_at)
       VALUES ('EPE', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'ACTIVE', 15, 100, 95, 110, '2026-11-05T05:00:00Z'),
              ('EPE', 'BUY', '2026-11-03', now(), 'long_term', 'scoring_engine', 'ACTIVE', 15, 100, 90, 110, NULL),
              ('EPE', 'BUY', '2026-11-06', now(), 'long_term', 'scoring_engine', 'ACTIVE', 15, 96, 91, 106, NULL),
              ('EPF', 'BUY', '2026-11-02', now(), 'long_term', 'scoring_engine', 'EXPIRED', 5, 100, 95, 110, NULL),
              ('EPF', 'BUY', '2026-11-05', now(), 'long_term', 'scoring_engine', 'ACTIVE', 5, 100, 95, 110, NULL),
              ('EPF', 'BUY', '2026-11-12', now(), 'long_term', 'scoring_engine', 'ACTIVE', 5, 100, 95, 110, NULL)`);
    const rows = await dbAll<{ k: string }>(
      `SELECT r.symbol || ' ' || r.signal_date::text AS k FROM "${SCHEMA}".recommendation_log r
        WHERE r.symbol LIKE 'EP%' AND ${POSITION_START_SQL} ORDER BY 1`);
    // EPB's first plan stopped on 11-03 (IST), the day of the next plan: that plan enters on 11-04 as a new position.
    expect(rows.map(r => r.k)).toEqual([
      'EPA 2026-11-02', 'EPB 2026-11-02', 'EPB 2026-11-03', 'EPC 2026-11-02', 'EPC 2026-11-04',
      'EPD 2026-11-02', 'EPD 2026-11-03', 'EPE 2026-11-02', 'EPE 2026-11-06', 'EPF 2026-11-02', 'EPF 2026-11-12',
    ]);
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
