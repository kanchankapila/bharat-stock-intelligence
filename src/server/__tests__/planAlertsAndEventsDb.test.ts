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
const mockLive = vi.hoisted(() => vi.fn());
vi.mock('../liveQuotes', () => ({ loadLiveQuotes: mockLive }));
const { dbAll, dbRun } = await import('../dbAsync');
const { checkRecPlanHits } = await import('../recPlanAlerts');
const { fetchPlanEvents, fetchRescaledSincePlan } = await import('../planEvents');
const { fetchPlanClosures, livePlanCheck } = await import('../planGuard');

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

describe('a split between a plan and today is never a stop (AF-20261231-04)', () => {
  // Bosch, 2026-12-23: plans with a stop near 53,000 were marked stopped against a price of 2,765 on the new scale.
  const publishedAt = '2026-11-18T17:00:00Z';
  beforeEach(async () => {
    for (const t of ['recommendation_log', 'intraday_ohlcv', 'corporate_actions', 'unified_recommendations', 'stock_ohlcv']) {
      await dbRun(`DELETE FROM "${SCHEMA}".${t} WHERE symbol = 'SPLT'`);
    }
    await dbRun(`INSERT INTO "${SCHEMA}".corporate_actions (symbol, ex_date, action_type) VALUES ('SPLT', '2026-11-19', 'SPLIT')`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SPLT', '2026-11-19T04:00:00Z', 5, 5.2, 4.9, 5, 10, '15m')`);
  });

  it('the recorder skips the plan from before the split and still marks one from after it', async () => {
    await dbRun(
      `INSERT INTO "${SCHEMA}".recommendation_log
         (symbol, rec_type, signal_date, generated_at, timeframe, source, status, entry_price, stop_loss, target_1)
       VALUES ('SPLT', 'BUY', '2026-11-18', '${publishedAt}', 'swing', 'before', 'ACTIVE', 100, 95, 110),
              ('SPLT', 'BUY', '2026-11-18', '2026-11-19T03:50:00Z', 'swing', 'after', 'ACTIVE', 5.1, 4.95, 6)`);
    await checkRecPlanHits(NOW);
    const marked = await dbAll<{ source: string }>(
      `SELECT source FROM "${SCHEMA}".recommendation_log WHERE symbol = 'SPLT' AND stop_alerted_at IS NOT NULL`);
    expect(marked.map((r) => r.source)).toEqual(['after']);
  });

  it('the live check, the stored bars and the plan history say so too', async () => {
    const plans = [{ symbol: 'SPLT', publishedAt, stop: 95, target: 110 }];
    const rescaled = await fetchRescaledSincePlan(plans, NOW);
    expect(livePlanCheck({ entryLow: 98, entryHigh: 102, stop: 95, target: 110 },
      { symbol: 'SPLT', price: 5, changePct: 0, open: 5, high: 5.2, low: 4.9, prevClose: 5 }, rescaled.has('SPLT'))?.state)
      .toBe('PRICE_SCALE_CHANGED');
    expect((await fetchPlanClosures(plans, rescaled)).size).toBe(0);

    await dbRun(
      `INSERT INTO "${SCHEMA}".unified_recommendations
         (symbol, computed_at, generated_at, regime, unified_score, conviction_level, classification, stop_loss, target_1)
       VALUES ('SPLT', '2026-11-19', '${publishedAt}', 'BULL', 80, 'A_HIGH', 'Buy', 95, 110)`);
    await dbRun(`INSERT INTO "${SCHEMA}".stock_ohlcv (symbol, date, open, high, low, close, volume)
                 VALUES ('SPLT', '2026-11-19', 5, 5.2, 4.9, 5, 10)`);
    const { createCallerFactory } = await import('../trpc');
    const { edgeRouter } = await import('../routers/edge.router');
    const { plans: history } = await createCallerFactory(edgeRouter)({} as any).getPlanTimeline({ symbol: 'SPLT' });
    expect(history[0].firstTouch).toEqual({ result: 'RESCALED', date: '2026-11-19' });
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

describe('WATCHED_PLANS_SQL: a published top-tier Buy is watched until its own stop, target or expiry (AF-20261217-05)', () => {
  beforeEach(async () => {
    mockSend.mockReset();
    await dbRun(`DELETE FROM "${SCHEMA}".unified_recommendations`);
    await dbRun(`DELETE FROM "${SCHEMA}".intraday_ohlcv WHERE symbol LIKE 'W%'`);
    const fillers = Array.from({ length: 60 }, (_, i) => `('F${String(i).padStart(2, '0')}', 3, ${200 + i}, 'A_HIGH', 'Buy', NULL)`).join(', ');
    await dbRun(
      `INSERT INTO "${SCHEMA}".unified_recommendations
         (symbol, computed_at, regime, unified_score, conviction_level, classification,
          entry_zone_low, entry_zone_high, stop_loss, target_1, valid_until, generated_at)
       SELECT v.symbol, (d.t - v.ago)::text, 'BULL', v.score, v.conv, v.cls, 98, 102, 95, 110,
              CASE WHEN v.valid_days IS NULL THEN NULL ELSE now() + v.valid_days * interval '1 day' END,
              ((d.t - v.ago - 1)::timestamp + interval '22 hours 30 minutes') AT TIME ZONE 'Asia/Kolkata'
         FROM (SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date AS t) d,
              (VALUES ('WCUR', 0, 90, 'A_HIGH', 'Buy', 5), ('WNEW', 0, 80, 'S_ELITE', 'Strong Buy', 5),
                      ('WOLD', 2, 70, 'A_HIGH', 'Buy', 5), ('WHIT', 2, 69, 'A_HIGH', 'Buy', 5),
                      ('WSAME', 2, 67, 'A_HIGH', 'Buy', 5), ('WTODAY', 2, 66, 'A_HIGH', 'Buy', 5),
                      ('WPRE', 2, 62, 'A_HIGH', 'Buy', 5),
                      ('WNEW', 2, 68, 'A_HIGH', 'Buy', 5), ('WEXP', 2, 65, 'A_HIGH', 'Buy', -1),
                      ('WSELL', 2, 64, 'A_HIGH', 'Sell', 5), ('WLOW', 2, 63, 'B_MEDIUM', 'Buy', 5),
                      ('WRANK', 3, 1, 'A_HIGH', 'Buy', 5), ${fillers}) AS v(symbol, ago, score, conv, cls, valid_days)`);
    // A run dated D is published the evening before D. WHIT touched its stop on D+1, WSAME on D itself (both
    // after publication); WPRE only on D-1, before publication; WTODAY only today (left to the live quote).
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       SELECT v.symbol, ((d.t - v.ago)::timestamp + interval '10 hours') AT TIME ZONE 'Asia/Kolkata', 96, 97, 94, 96, 10, '15m'
         FROM (SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date AS t) d,
              (VALUES ('WHIT', 1), ('WSAME', 2), ('WPRE', 3), ('WTODAY', 0)) AS v(symbol, ago)`);
  });

  it('keeps older still-open picks beside the latest run, once per stock, and drops closed, expired, Sell, low-tier and past-rank picks', async () => {
    const { WATCHED_PLANS_SQL } = await import('../planGuardAlerts');
    const rows = await dbAll<{ symbol: string; current: boolean }>(
      `SELECT symbol, current FROM (${WATCHED_PLANS_SQL}) w WHERE symbol LIKE 'W%' ORDER BY symbol`);
    expect(rows.map((r) => `${r.symbol} ${r.current}`)).toEqual(
      ['WCUR true', 'WNEW true', 'WOLD false', 'WPRE false', 'WTODAY false']);
  });

  it('alerts an older pick only on a stop or target touch, labelled with its plan date', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const today = (await dbAll<{ t: string }>(`SELECT ((now() AT TIME ZONE 'Asia/Kolkata')::date)::text AS t`))[0].t;
    const asOf = new Date(`${today}T11:00:00+05:30`);
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = ?`, [`plan_guard_alerted:${today}`]);
    const gappedUp = { price: 106, open: 105, high: 107, low: 104.5, changePct: 0, prevClose: 100 };
    const stopped = { price: 96, open: 99, high: 99.5, low: 94.5, changePct: 0, prevClose: 100 };
    mockLive.mockResolvedValue({
      asOf: asOf.toISOString(), marketOpen: true,
      quotes: new Map([['WCUR', { symbol: 'WCUR', ...gappedUp }], ['WOLD', { symbol: 'WOLD', ...gappedUp }],
                       ['WPRE', { symbol: 'WPRE', ...stopped }]]),
    });
    await sendPlanGuardAlerts(asOf);
    expect(mockSend).toHaveBeenCalledTimes(1);
    const msg = String(mockSend.mock.calls[0][0]);
    expect(msg).toContain('*WCUR* Opened above the entry zone');
    expect(msg).not.toContain('WOLD');
    expect(msg).toContain(`*WPRE* Stop touched today: plan invalid (plan of ${(await dbAll<{ d: string }>(
      `SELECT (((now() AT TIME ZONE 'Asia/Kolkata')::date) - 2)::text AS d`))[0].d})`);
  });

  /** One published plan in its entry zone, with nothing sent today and no news. */
  async function onePlan(quote: Record<string, number>) {
    const today = (await dbAll<{ t: string }>(`SELECT ((now() AT TIME ZONE 'Asia/Kolkata')::date)::text AS t`))[0].t;
    await dbRun(`DELETE FROM "${SCHEMA}".unified_recommendations WHERE symbol <> 'WCUR'`);
    await dbRun(`DELETE FROM "${SCHEMA}".news_sentiment_items`);
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = ?`, [`plan_guard_alerted:${today}`]);
    const at = (hhmm: string) => new Date(`${today}T${hhmm}:00+05:30`);
    const live = (q: Record<string, number>) => mockLive.mockResolvedValue({
      asOf: at('09:20').toISOString(), marketOpen: true,
      quotes: new Map([['WCUR', { symbol: 'WCUR', changePct: 0, prevClose: 100, ...q }]]),
    });
    live(quote);
    return { at, live };
  }

  it('alerts bearish news from the night between publication and the session (AF-20261222-60)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const { at } = await onePlan({ price: 106, open: 101, high: 107, low: 100 });
    mockSend.mockResolvedValue(true);
    // The plan went out at 22:30 the evening before; one headline came before it and one 30 minutes after it.
    await dbRun(
      `INSERT INTO "${SCHEMA}".news_sentiment_items (id, title, source, published_at, sentiment, impact, symbols_json)
       SELECT v.id, v.title, 't', generated_at + v.mins * interval '1 minute', 'BEARISH', 'HIGH', '["WCUR"]'
         FROM "${SCHEMA}".unified_recommendations,
              (VALUES ('n1', 'WCUR auditor resigns', 30), ('n0', 'WCUR old warning', -30)) AS v(id, title, mins)
        WHERE symbol = 'WCUR'`);
    await sendPlanGuardAlerts(at('11:00'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(String(mockSend.mock.calls[0][0])).toContain('WCUR auditor resigns');
    expect(String(mockSend.mock.calls[0][0])).not.toContain('WCUR old warning');
  });

  it('does not send a headline again on a later day, but does send a new filing with the same bare title (AF-20261224-63)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const { at } = await onePlan({ price: 106, open: 101, high: 107, low: 100 });
    mockSend.mockResolvedValue(true);
    const old = (await dbAll<{ k: string }>(
      `SELECT 'plan_guard_alerted:' || ((now() AT TIME ZONE 'Asia/Kolkata')::date - 2)::text AS k`))[0].k;
    await dbRun(`INSERT INTO "${SCHEMA}".app_settings (key, value) VALUES (?, ?)`,
      [old, JSON.stringify(['WCUR:news:WCUR auditor resigns', 'WCUR:news:WCUR Limited: NSE Announcements'])]);
    await dbRun(
      `INSERT INTO "${SCHEMA}".news_sentiment_items (id, title, source, published_at, sentiment, impact, symbols_json)
       SELECT v.id, v.title, 't', generated_at + interval '30 minutes', 'BEARISH', 'HIGH', '["WCUR"]'
         FROM "${SCHEMA}".unified_recommendations,
              (VALUES ('r1', 'WCUR auditor resigns - Mint'), ('r2', 'WCUR Limited: NSE Announcements')) AS v(id, title)
        WHERE symbol = 'WCUR'`);
    await sendPlanGuardAlerts(at('11:00'));
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = ?`, [old]);
    const msg = mockSend.mock.calls.map((c) => String(c[0])).join('\n');
    expect(msg).toContain('WCUR Limited: NSE Announcements');
    expect(msg).not.toContain('auditor resigns');
  });

  it('sends an alert again on the next run when Telegram refused it, and only then (AF-20261222-61)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const { at } = await onePlan({ price: 96, open: 99, high: 99.5, low: 94.5 });
    mockSend.mockResolvedValueOnce(false).mockResolvedValue(true);
    expect((await sendPlanGuardAlerts(at('11:00'))).sent).toBe(0);
    expect((await sendPlanGuardAlerts(at('11:15'))).sent).toBe(1);
    expect((await sendPlanGuardAlerts(at('11:30'))).sent).toBe(0);
    expect(mockSend).toHaveBeenCalledTimes(2);
  });

  it('keeps the opening summary for a later run when no pick was in its zone at 09:15 (AF-20261222-61)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const { at, live } = await onePlan({ price: 106, open: 101, high: 107, low: 101 });
    mockSend.mockResolvedValue(true);
    await sendPlanGuardAlerts(at('09:15'));
    expect(mockSend).not.toHaveBeenCalled();
    live({ price: 101, open: 101, high: 107, low: 100 });
    await sendPlanGuardAlerts(at('09:30'));
    await sendPlanGuardAlerts(at('09:45'));
    expect(mockSend).toHaveBeenCalledTimes(1);
    expect(String(mockSend.mock.calls[0][0])).toContain('Market-Open Actionable Check');
  });

  it('does not call a split or bonus a stop hit, and says the levels no longer apply (AF-20261223-10)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    // Stop 95, and the stock opens at 5 after a 1:20 split: Bosch on 2026-12-23.
    const { at } = await onePlan({ price: 5, open: 5.1, high: 5.2, low: 4.9 });
    mockSend.mockResolvedValue(true);
    await dbRun(`DELETE FROM "${SCHEMA}".corporate_actions WHERE symbol = 'WCUR'`);
    await dbRun(`INSERT INTO "${SCHEMA}".corporate_actions (symbol, ex_date, action_type)
                 VALUES ('WCUR', (now() AT TIME ZONE 'Asia/Kolkata')::date, 'SPLIT')`);
    await dbRun(`INSERT INTO "${SCHEMA}".news_sentiment_items (id, title, source, published_at, sentiment, impact, symbols_json)
                 SELECT 'sp1', 'Why did WCUR crash 95%? The bonus and split explained', 't', generated_at + interval '1 hour', 'BEARISH', 'HIGH', '["WCUR"]'
                   FROM "${SCHEMA}".unified_recommendations WHERE symbol = 'WCUR'`);
    await sendPlanGuardAlerts(at('09:30'));
    const msg = mockSend.mock.calls.map((c) => String(c[0])).join('\n');
    expect(msg).toContain('*WCUR* Split or bonus since this plan');
    expect(msg).not.toContain('below the stop');
    expect(msg).not.toContain('crash 95%');
  });

  it('still reports a stop when the split was before the plan or is only due later (AF-20261223-10)', async () => {
    const { sendPlanGuardAlerts } = await import('../planGuardAlerts');
    const { at } = await onePlan({ price: 96, open: 99, high: 99.5, low: 94.5 });
    mockSend.mockResolvedValue(true);
    await dbRun(`DELETE FROM "${SCHEMA}".corporate_actions WHERE symbol = 'WCUR'`);
    await dbRun(`INSERT INTO "${SCHEMA}".corporate_actions (symbol, ex_date, action_type)
                 SELECT 'WCUR', (now() AT TIME ZONE 'Asia/Kolkata')::date + v.d, v.a FROM (VALUES (-1, 'SPLIT'), (1, 'BONUS'), (0, 'DIVIDEND')) AS v(d, a)`);
    await sendPlanGuardAlerts(at('11:00'));
    expect(String(mockSend.mock.calls[0][0])).toContain('*WCUR* Stop touched today');
    await dbRun(`DELETE FROM "${SCHEMA}".corporate_actions WHERE symbol = 'WCUR'`);
  });

  it('shows the same split or bonus state on Best Picks (AF-20261223-10)', async () => {
    const { createCallerFactory } = await import('../trpc');
    const { commandCenterRouter } = await import('../routers/commandCenter.router');
    await onePlan({ price: 5, open: 5.1, high: 5.2, low: 4.9 });
    await dbRun(`DELETE FROM "${SCHEMA}".corporate_actions WHERE symbol = 'WCUR'`);
    await dbRun(`INSERT INTO "${SCHEMA}".corporate_actions (symbol, ex_date, action_type)
                 VALUES ('WCUR', (now() AT TIME ZONE 'Asia/Kolkata')::date, 'BONUS')`);
    const { picks } = await createCallerFactory(commandCenterRouter)({} as any).getBuyRecommendations({ conviction: 'ALL' });
    expect((picks.find((x: any) => x.symbol === 'WCUR') as any).liveCheck.state).toBe('PRICE_SCALE_CHANGED');
    await dbRun(`DELETE FROM "${SCHEMA}".corporate_actions WHERE symbol = 'WCUR'`);
  });
});

describe('fetchPlanClosures SQL (AF-20261224-95)', () => {
  const plan = (o = {}) => ({ symbol: 'SBUY', publishedAt: '2026-11-18T17:00:00Z', stop: 95, target: 110, ...o });
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".intraday_ohlcv WHERE symbol IN ('SBUY', 'PBUY')`);
    await dbRun(
      `INSERT INTO "${SCHEMA}".intraday_ohlcv (symbol, datetime, open, high, low, close, volume, interval)
       VALUES ('SBUY', '2026-11-18T09:00:00Z', 96, 97, 90, 96, 10, '15m'),
              ('SBUY', '2026-11-19T04:00:00Z', 105, 111, 104, 110, 10, '15m'),
              ('SBUY', '2026-11-19T05:00:00Z', 100, 101, 94, 95, 10, '15m'),
              ('PBUY', '2026-11-19T04:00:00Z', 100, 101, 99, 100, 10, '15m')`);
  });

  it('names the first level reached after publication and ignores bars from before it', async () => {
    const got = await fetchPlanClosures([plan(), plan({ symbol: 'PBUY' })]);
    expect(got.get('SBUY')).toEqual({ state: 'TARGET_HIT', label: 'Closed: target reached on 2026-11-19', invalidated: true });
    expect(got.has('PBUY')).toBe(false);
  });

  it('judges neither a plan from before a split nor one without levels', async () => {
    expect((await fetchPlanClosures([plan()], new Set(['SBUY']))).size).toBe(0);
    expect((await fetchPlanClosures([plan({ stop: null })])).size).toBe(0);
  });
});
