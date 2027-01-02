import { describe, expect, it, vi } from 'vitest';

// /alpha (getCommandCenter) used to return the plan geometry only: the price-band lock, plan events,
// bearish news and the live plan check were computed for getBuyRecommendations and never reached the
// canonical page. Levels below are the live NITINSPIN plan of 2026-12-22, under a stand-in symbol.
const PICK = {
  symbol: 'AUROPHARMA', classification: 'Buy', computed_at: '2026-12-22', generated_at: '2026-12-21T17:00:00.000Z',
  valid_until: '2026-12-29T10:00:00.000Z', entry_zone_low: 771.52, entry_zone_high: 783.88,
  stop_loss: 761.12, target_1: 810.87, target_2: 830, unified_score: 61,
};

// Sell rows carry no levels (0 of 48,931 Sell/Strong Sell rows in unified_recommendations, 2026-12-22).
const SELL = { symbol: 'MOIL', classification: 'Sell', computed_at: PICK.computed_at, valid_until: PICK.valid_until,
  entry_zone_low: null, entry_zone_high: null, stop_loss: null, target_1: null, target_2: null, unified_score: 60 };

const state = { news: [] as any[], failNews: false, rescaled: new Set<string>() };

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => ({ regime: 'HIGH_VOL', regime_prob: 0.7, date: '2026-12-21' })),
  dbAll: vi.fn(async (sql: string) => {
    if (sql.includes('FROM unified_recommendations')) return [PICK, SELL];
    if (sql.includes('FROM news_sentiment_items')) {
      if (state.failNews) throw new Error('news read failed');
      return state.news;
    }
    if (sql.includes('nse_results_filings')) return [{ symbol: 'AUROPHARMA', date: '2026-12-21', stock_pct: 5.2, market_pct: 0.5, liquid: true, recent_results: false, read_to: '2026-12-20' }];
    if (sql.includes('FROM stock_ohlcv')) return [{ symbol: 'AUROPHARMA', date: '2026-12-19', open: 800, high: 800, low: 800, close: 800, prev_close: 760 }];
    if (sql.includes('FROM nse_stocks')) return [{ symbol: 'AUROPHARMA', is_asm: 0, gsm_stage: 0 }];
    if (sql.includes('deliv_qty')) return [{ symbol: 'AUROPHARMA', date: '2026-12-21', times: 6.2 }];
    if (sql.includes('FROM nse_universe_history')) return [{ symbol: 'AUROPHARMA', cr: 181.8, sessions: 60, as_of: '2026-12-21' }];
    if (sql.includes('hv_20d')) return [{ symbol: 'AUROPHARMA', hv_20d: 27.58, date: '2026-12-21' }];
    if (sql.includes('earnings_calendar_snapshots')) return [{ symbol: 'AUROPHARMA', snapshot_date: '2026-12-21', next_result_date: '2027-02-10' }];
    return [];
  }),
}));
vi.mock('../liveQuotes', () => ({
  loadLiveQuotes: vi.fn(async () => ({
    quotes: new Map([['AUROPHARMA', { price: 777.7, open: 775, high: 781, low: 760, changePct: -0.4 }],
                     ['MOIL', { price: 410, open: 412, high: 415, low: 405, changePct: -0.5 }]]),
    asOf: '2026-12-22T06:00:00.000Z', marketOpen: true,
  })),
}));
vi.mock('../latestComputedAt', () => ({ latestComputedAt: vi.fn(async () => PICK.computed_at), invalidateLatestComputedAt: vi.fn() }));
const fetchPlanEvents = vi.hoisted(() => vi.fn(async () => new Map([['AUROPHARMA', ['F&O expiry 29 Dec']]])));
vi.mock('../planEvents', () => ({ fetchPlanEvents, fetchRescaledSincePlan: vi.fn(async () => state.rescaled) }));
for (const m of ['../pythonRunner', '../cacheService', '../buyBookRisk']) vi.doMock(m, () => ({}));

const { createCallerFactory } = await import('../trpc');
const { commandCenterRouter } = await import('../routers/commandCenter.router');
const { circuitLock } = await import('../tradeFacts');
const { ROUND_TRIP_COST_PCT } = await import('../costs');

describe('circuitLock', () => {
  it('reads a one-price bar above the prior close as an upper lock and below it as a lower lock', () => {
    expect(circuitLock({ open: 800, high: 800, low: 800, close: 800, prev_close: 760 })).toBe('UPPER');
    expect(circuitLock({ open: 700, high: 700, low: 700, close: 700, prev_close: 740 })).toBe('LOWER');
    expect(circuitLock({ open: 790, high: 805, low: 785, close: 800, prev_close: 760 })).toBeNull();
    expect(circuitLock({ open: 800, high: 800, low: 800, close: 800, prev_close: null })).toBeNull();
  });
});

describe('getCommandCenter trade facts', () => {
  it('attaches the lock, surveillance, traded value, volatility, results date and plan checks to each pick', async () => {
    const out: any = await createCallerFactory(commandCenterRouter)({} as any).getCommandCenter({});
    const p = out.eodPicks[0];
    expect(p.tradeFacts).toEqual({
      circuitLock: 'UPPER', lastBarDate: '2026-12-19',
      onAsm: false, gsmStage: 0,
      medianTradedCr: 181.8, tradedSessions: 60, tradedAsOf: '2026-12-21',
      hv20: 27.58, hvDate: '2026-12-21',
      nextResultDate: '2027-02-10', resultSnapshotDate: '2026-12-21',
      rise: { date: '2026-12-21', stockPct: 5.2, marketPct: 0.5, liquid: true, recentResults: false, resultsReadTo: '2026-12-20' },
      delivery: { date: '2026-12-21', times: 6.2, movePct: 5.2 },
    });
    expect(p.liveCheck).toMatchObject({ state: 'STOP_HIT', invalidated: true });
    expect(p.planEvents).toEqual(['F&O expiry 29 Dec']);
    expect(p.eventRisk).toEqual([]);
    expect(out.roundTripCostPct).toBe(ROUND_TRIP_COST_PCT);
  });

  it('judges only long plans live: a Sell row has no plan to check', async () => {
    const out: any = await createCallerFactory(commandCenterRouter)({} as any).getCommandCenter({});
    expect(out.eodPicks.find((p: any) => p.symbol === 'MOIL').liveCheck).toBeNull();
  });

  it('counts bearish news from when the plan was published, not from the session it is for (AF-20261223-20)', async () => {
    state.news = [{ title: 'AUROPHARMA gets a warning letter', published_at: '2026-12-21T20:00:00.000Z', symbols_json: '["AUROPHARMA"]' }];
    const out: any = await createCallerFactory(commandCenterRouter)({} as any).getCommandCenter({});
    state.news = [];
    expect(out.eodPicks[0].eventRisk).toEqual(['AUROPHARMA gets a warning letter']);
  });

  it('leaves news and plan events out when their read failed, so the page cannot say "none" (AF-20261223-20)', async () => {
    state.failNews = true;
    fetchPlanEvents.mockRejectedValueOnce(new Error('events read failed'));
    const out: any = await createCallerFactory(commandCenterRouter)({} as any).getCommandCenter({});
    state.failNews = false;
    expect(out.eodPicks[0].eventRisk).toBeUndefined();
    expect(out.eodPicks[0].planEvents).toBeUndefined();
  });

  it('does not report a split as a stop hit (AF-20261223-20)', async () => {
    state.rescaled = new Set(['AUROPHARMA']);
    const out: any = await createCallerFactory(commandCenterRouter)({} as any).getCommandCenter({});
    state.rescaled = new Set();
    expect(out.eodPicks[0].liveCheck).toMatchObject({ state: 'PRICE_SCALE_CHANGED' });
  });
});
