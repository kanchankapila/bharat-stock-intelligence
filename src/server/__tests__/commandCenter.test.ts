import { beforeAll, beforeEach, describe, expect, it } from 'vitest';

const { dbExec, dbRun, dbGet, dbAll } = await import('../dbAsync');
import { createCallerFactory } from '../trpc';

// Import router after DB is set up
const { appRouter } = await import('../router');
const createCaller = createCallerFactory(appRouter);
const caller = createCaller({} as any);
const { invalidateUrLatestAt } = await import('../routers/commandCenter.router');

// `information_schema.columns`, not SQLite's `PRAGMA table_info`. These two cases assert the
// real production shape now that the suite runs against a throwaway Postgres schema built from
// db/schema.postgres.sql -- previously they asserted db.ts's SQLite schema-of-record, which
// recurring-bugs.md records as "not authoritative" and which was measurably wrong for at least
// one table (timeframe_scores, fixed the same day this suite was converted).
const columnsOf = async (table: string) =>
  (await dbAll<{ column_name: string }>(
    `SELECT column_name FROM information_schema.columns
     WHERE table_schema = current_schema() AND table_name = ?`,
    [table],
  )).map(r => r.column_name);

describe('DB schema — unified_recommendations', () => {
  it('table exists with required columns', async () => {
    const cols = await columnsOf('unified_recommendations');
    for (const c of [
      'symbol', 'computed_at', 'regime', 'unified_score', 'conviction_level',
      'screener_stock_score', 'ml_score', 'confluence_score', 'technical_score', 'dl_score',
      'bullish_screener_count', 'bearish_screener_count', 'entry_zone_low', 'stop_loss',
      'target_1', 'risk_reward', 'timeframe', 'sector',
    ]) {
      expect(cols, `unified_recommendations.${c}`).toContain(c);
    }
  });

  it('screener_catalog table exists with required columns', async () => {
    const cols = await columnsOf('screener_catalog');
    for (const c of [
      'screener_id', 'source', 'screener_name', 'category', 'subcategory', 'signal_bias',
      'confidence', 'investment_horizon', 'score_0_100', 'tier', 'sub_mod', 'horiz_mult',
    ]) {
      expect(cols, `screener_catalog.${c}`).toContain(c);
    }
  });

  it('unique constraint on (symbol, computed_at)', async () => {
    await dbExec(`DELETE FROM unified_recommendations`);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level)
      VALUES ('TEST', '2026-06-01', 'BULL', 75.0, 'A_HIGH')`);
    // The upsert must be accepted, i.e. the (symbol, computed_at) constraint really exists --
    // ON CONFLICT raises "no unique or exclusion constraint matching" if it does not.
    await expect(dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level)
      VALUES ('TEST', '2026-06-01', 'BULL', 80.0, 'A_HIGH')
      ON CONFLICT (symbol, computed_at) DO UPDATE SET unified_score = excluded.unified_score`),
    ).resolves.toBeTruthy();
    const row = await dbGet<any>("SELECT unified_score FROM unified_recommendations WHERE symbol='TEST'");
    expect(row.unified_score).toBe(80.0);
  });
});

describe('getCommandCenter', () => {
  beforeEach(async () => {
    await dbExec(`DELETE FROM unified_recommendations`);
    await dbExec(`DELETE FROM market_regimes`);
  });

  it('returns empty eodPicks when no data', async () => {
    const result = await caller.getCommandCenter({});
    expect(result).toHaveProperty('eodPicks');
    expect(result).toHaveProperty('intradaySignals');
    expect(result).toHaveProperty('regime');
    expect(Array.isArray(result.eodPicks)).toBe(true);
  });

  it('filters by conviction level', async () => {
    await dbRun(`INSERT INTO market_regimes (date, regime, regime_prob) VALUES (CURRENT_DATE,'BULL',0.8)`);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level)
      VALUES ('ELITE_STOCK', CURRENT_DATE, 'BULL', 90.0, 'S_ELITE')`);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level)
      VALUES ('LOW_STOCK', CURRENT_DATE, 'BULL', 30.0, 'C_LOW')`);

    const elite = await caller.getCommandCenter({ conviction: 'S_ELITE' });
    expect(elite.eodPicks.length).toBe(1);
    expect(elite.eodPicks[0].symbol).toBe('ELITE_STOCK');
  });

  it('returns regime object with name and confidence', async () => {
    await dbRun(`INSERT INTO market_regimes (date, regime, regime_prob) VALUES (CURRENT_DATE,'BEAR',0.75)`);
    const result = await caller.getCommandCenter({});
    expect(result.regime.name).toBe('BEAR');
    expect(result.regime.confidence).toBe(0.75);
  });

  // V-12 (2026-10-08): with no market_regimes row the procedure used to invent BULL / 0.5 and
  // stamp updated_at = now, so an outage read as a confident bull market.
  it('reports UNKNOWN, not an invented BULL, when no regime row exists', async () => {
    const result = await caller.getCommandCenter({});
    expect(result.regime.name).toBe('UNKNOWN');
    expect(result.regime.confidence).toBeNull();
    expect(result.regime.updated_at).toBeNull();
  });

  // V-05 (2026-10-08): intraday cards printed technical_signals' RAW win_probability as "Win P"
  // (raw avg 0.553 vs calibrated 0.472). Only the calibrated value may leave the server.
  it('never returns the raw win_probability on intraday signals', async () => {
    const today = new Date().toISOString().slice(0, 10);
    await dbRun(`DELETE FROM technical_signals WHERE symbol = 'CC_INTRA'`);
    await dbRun(`INSERT INTO technical_signals (symbol, date, signal_score, win_probability, calibrated_win_probability)
      VALUES ('CC_INTRA', ?, 8, 0.9, 0.45)`, [today]);
    const result = await caller.getCommandCenter({});
    const sig = result.intradaySignals.find((s: any) => s.symbol === 'CC_INTRA');
    expect(sig).toBeDefined();
    expect(sig.win_probability).toBeUndefined();
    expect(sig.calibrated_win_probability).toBe(0.45);
  });

  // AF-20261001-06: this router's `horizon` enum is the screener catalog's vocabulary
  // (intraday/swing/long_term) while unified_recommendations.timeframe is written as the
  // ranker's canonical INTRADAY/SWING/POSITIONAL. The filter used to push the raw uppercased
  // value straight into `timeframe = ?`, so "Long term" matched only LONG_TERM rows and
  // silently missed every POSITIONAL row of the same concept -- the filter's contents depended
  // on which upstream source happened to supply each row's geometry.
  describe('horizon filter is canonicalised', () => {
    const ts = '2026-08-03T00:00:00.000Z';
    beforeEach(async () => {
      invalidateUrLatestAt();
      await dbRun(`INSERT INTO market_regimes (date, regime, regime_prob) VALUES (CURRENT_DATE,'BULL',0.8)`);
      const rows: [string, string][] = [
        ['POS_STOCK', 'POSITIONAL'],
        ['LONGTERM_STOCK', 'LONG_TERM'],
        ['SWING_STOCK', 'SWING'],
        ['INTRADAY_STOCK', 'INTRADAY'],
      ];
      for (const [symbol, tf] of rows) {
        await dbRun(`INSERT INTO unified_recommendations
          (symbol, computed_at, regime, unified_score, conviction_level, classification, timeframe)
          VALUES (?, ?, 'BULL', 70.0, 'A_HIGH', 'Buy', ?)`, [symbol, ts, tf]);
      }
    });

    it("'long_term' filter matches the canonical POSITIONAL rows", async () => {
      // The defect: the old exact match on 'LONG_TERM' returned the empty set for every row
      // the ranker writes as POSITIONAL — i.e. the filter showed nothing at all. Post-fix the
      // filter asks in canonical terms, so it returns them.
      const result = await caller.getCommandCenter({ horizon: 'long_term' });
      const symbols = result.eodPicks.map((p: any) => p.symbol);
      expect(symbols).toContain('POS_STOCK');
      expect(symbols).not.toContain('SWING_STOCK');
      expect(symbols).not.toContain('INTRADAY_STOCK');
    });

    it("'long_term' no longer matches the legacy LONG_TERM label", async () => {
      // Both halves of the fix matter. The write boundary now canonicalises LONG_TERM ->
      // POSITIONAL, so no newly written row carries it; a pre-existing one must not leak into
      // a POSITIONAL filter either, or the same concept would be double-counted in the bucket.
      // In production this is moot within one ranker run (every row is written in one pass);
      // it is pinned here because the two are independent fixes and either alone leaves a gap.
      const result = await caller.getCommandCenter({ horizon: 'long_term' });
      const symbols = result.eodPicks.map((p: any) => p.symbol);
      expect(symbols).not.toContain('LONGTERM_STOCK');
    });

    it("'swing' returns only swing rows", async () => {
      const result = await caller.getCommandCenter({ horizon: 'swing' });
      const symbols = result.eodPicks.map((p: any) => p.symbol);
      expect(symbols).toEqual(['SWING_STOCK']);
    });

    it('lists no same-day call under any filter, and still lists rows without a plan (AF-20270101-01)', async () => {
      await dbRun(`INSERT INTO unified_recommendations
        (symbol, computed_at, regime, unified_score, conviction_level, classification, timeframe)
        VALUES ('NO_PLAN', ?, 'BULL', 10.0, 'A_HIGH', 'Sell', NULL)`, [ts]);
      const all = (await caller.getCommandCenter({})).eodPicks.map((p: any) => p.symbol);
      expect(all).toEqual(expect.arrayContaining(['SWING_STOCK', 'POS_STOCK', 'NO_PLAN']));
      expect(all).not.toContain('INTRADAY_STOCK');
      const buys = (await caller.getBuyRecommendations({ conviction: 'ALL' })).picks.map((p: any) => p.symbol);
      expect(buys).toContain('SWING_STOCK');
      expect(buys).not.toContain('INTRADAY_STOCK');
    });
  });
});

describe('getBuyRecommendations', () => {
  beforeEach(async () => {
    await dbExec(`DELETE FROM unified_recommendations`);
    await dbExec(`DELETE FROM market_regimes`);
    // getBuyRecommendations resolves MAX(computed_at) through a 5-min module-level cache
    // shared with getCommandCenter -- without invalidating it here, a prior test's cached
    // timestamp leaks in and the WHERE ur.computed_at = ? filter matches nothing.
    invalidateUrLatestAt();
  });

  it('reports no regime, not an invented BULL, when no regime row exists', async () => {
    expect((await caller.getBuyRecommendations({})).regime).toBeNull();
  });

  // Regression test for a real bug found 2026-08-03: this endpoint had no classification
  // filter at all, so a "Buy Recommendations" page could (and on live data, did) surface
  // Sell/Strong Sell/Hold rows ranked above real Buy picks whenever their unified_score
  // happened to be higher -- unified_score is a magnitude, not a signed direction.
  it('never returns a Sell/Strong Sell/Hold row, regardless of how high its score is', async () => {
    const ts = '2026-08-03T00:00:00.000Z';
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('TOPSELL', ?, 'BULL', 99.0, 'S_ELITE', 'Sell')`, [ts]);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('REALBUY', ?, 'BULL', 50.0, 'A_HIGH', 'Buy')`, [ts]);

    const result = await caller.getBuyRecommendations({ conviction: 'ALL' });
    const symbols = result.picks.map((p: any) => p.symbol);
    expect(symbols).not.toContain('TOPSELL');
    expect(symbols).toContain('REALBUY');
  });

  it("maps the UI's long_term horizon to canonical POSITIONAL rows", async () => {
    const ts = '2026-10-15T00:00:00.000Z';
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification, timeframe)
      VALUES ('POSITIONAL_BUY', ?, 'BULL', 80.0, 'A_HIGH', 'Buy', 'POSITIONAL')`, [ts]);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification, timeframe)
      VALUES ('LEGACY_LABEL', ?, 'BULL', 90.0, 'A_HIGH', 'Buy', 'LONG_TERM')`, [ts]);

    const result = await caller.getBuyRecommendations({ conviction: 'ALL', horizon: 'long_term' });
    expect(result.picks.map((p: any) => p.symbol)).toEqual(['POSITIONAL_BUY']);
  });

  // 2026-10-08: the day's first partial technical scan (392 rows, all NULL win_probability) made
  // MAX(date) the join day, so every pick's confidence was blank all session.
  it('joins technical_signals on the latest COMPLETE day, not a newer partial one', async () => {
    const ts = '2026-08-03T00:00:00.000Z';
    await dbExec('DELETE FROM technical_signals');
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('JOINME', ?, 'BULL', 90.0, 'S_ELITE', 'Strong Buy')`, [ts]);
    const day = (n: number) => new Date(Date.now() - n * 86_400_000).toISOString().slice(0, 10);
    await dbRun(`INSERT INTO technical_signals (symbol, date, win_probability) VALUES ('JOINME', ?, 0.61)`, [day(1)]);
    for (let i = 0; i < 12; i++) {
      await dbRun(`INSERT INTO technical_signals (symbol, date) VALUES (?, ?)`, [`FILL${i}`, day(1)]);
    }
    await dbRun(`INSERT INTO technical_signals (symbol, date) VALUES ('JOINME', ?)`, [day(0)]);

    const result = await caller.getBuyRecommendations({ conviction: 'ALL' });
    const pick = result.picks.find((p: any) => p.symbol === 'JOINME') as any;
    expect(pick.win_probability).toBeCloseTo(0.61);
  });

  // AF-20261117-08: 22 of 9,495 Buys were published on a stock locked limit-up (entry unfillable).
  it('marks a Buy whose latest bar is locked at a circuit "do not enter", without dropping it', async () => {
    const ts = '2026-08-03T00:00:00.000Z';
    await dbExec(`DELETE FROM stock_ohlcv WHERE symbol IN ('LOCKUP', 'FLATDN', 'NORMAL')`);
    for (const sym of ['LOCKUP', 'FLATDN', 'NORMAL']) {
      await dbRun(`INSERT INTO unified_recommendations
        (symbol, computed_at, regime, unified_score, conviction_level, classification)
        VALUES (?, ?, 'BULL', 80.0, 'A_HIGH', 'Buy')`, [sym, ts]);
    }
    const day = (n: number) => new Date(Date.now() - n * 86_400_000).toISOString().slice(0, 10);
    const bars: Array<[string, number, number, number, number, number]> = [
      ['LOCKUP', 2, 100, 101, 99, 100], ['LOCKUP', 1, 120, 120, 120, 120], // one price, +20%
      ['FLATDN', 2, 100, 101, 99, 100], ['FLATDN', 1, 90, 90, 90, 90],     // locked limit-down
      ['NORMAL', 2, 100, 101, 99, 100], ['NORMAL', 1, 104, 110, 103, 110],
    ];
    for (const [sym, ago, o, h, l, c] of bars) {
      await dbRun(`INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, 1000)`,
        [sym, day(ago), o, h, l, c]);
    }
    const result = await caller.getBuyRecommendations({ conviction: 'ALL' });
    const flag = Object.fromEntries(result.picks.map((p: any) => [p.symbol, p.liveCheck?.state ?? null]));
    expect(flag).toEqual({ LOCKUP: 'AT_PRICE_BAND', FLATDN: 'AT_PRICE_BAND', NORMAL: null });
  });

  it('lists bearish news from the night between publication and the session (AF-20261222-60)', async () => {
    // Published Friday 22:30 IST for Monday: the headline is from Saturday, before Monday's date label begins.
    await dbExec(`DELETE FROM news_sentiment_items WHERE id = 'cc-night'`);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, generated_at, regime, unified_score, conviction_level, classification)
      VALUES ('NIGHTNEWS', '2026-12-21', '2026-12-18T17:00:00Z', 'BULL', 80.0, 'A_HIGH', 'Buy')`);
    await dbRun(`INSERT INTO news_sentiment_items (id, title, source, published_at, sentiment, impact, symbols_json)
      VALUES ('cc-night', 'NIGHTNEWS auditor resigns', 't', '2026-12-19T06:00:00Z', 'BEARISH', 'HIGH', '["NIGHTNEWS"]')`);
    const result = await caller.getBuyRecommendations({ conviction: 'ALL' });
    expect((result.picks[0] as any).eventRisk).toEqual(['NIGHTNEWS auditor resigns']);
  });

  it("'TOP' conviction (the default) includes S_ELITE and A_HIGH, excludes B_MEDIUM", async () => {
    const ts = '2026-08-03T00:00:00.000Z';
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('ELITE_BUY', ?, 'BULL', 90.0, 'S_ELITE', 'Strong Buy')`, [ts]);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('HIGH_BUY', ?, 'BULL', 80.0, 'A_HIGH', 'Buy')`, [ts]);
    await dbRun(`INSERT INTO unified_recommendations
      (symbol, computed_at, regime, unified_score, conviction_level, classification)
      VALUES ('MEDIUM_BUY', ?, 'BULL', 70.0, 'B_MEDIUM', 'Buy')`, [ts]);

    const result = await caller.getBuyRecommendations({ conviction: 'TOP' });
    const symbols = result.picks.map((p: any) => p.symbol);
    expect(symbols).toContain('ELITE_BUY');
    expect(symbols).toContain('HIGH_BUY');
    expect(symbols).not.toContain('MEDIUM_BUY');
  });
});

describe('getIntradayTopPicks', () => {
  beforeEach(async () => {
    await dbExec(`DELETE FROM intraday_recommendations`);
  });

  it('returns an explicit closed-gate state (not an empty/loading-looking list) when the emission gate is closed', async () => {
    const today = '2026-08-03';
    await dbRun(`INSERT INTO intraday_recommendations
      (symbol, computed_at, intraday_regime, intraday_score, conviction_level, classification, reasoning)
      VALUES ('GATEDSTOCK', ?, 'NEUTRAL', 70.0, 'A_HIGH', 'Hold',
              '2 bullish / 0 bearish intraday screeners (Hold); regime NEUTRAL; EMISSION GATED (engine''s trailing realised edge is not positive)')`, [today]);

    const result = await caller.getIntradayTopPicks();
    expect(result.gateOpen).toBe(false);
    expect(result.gateReason).toBeTruthy();
    expect(result.picks.length).toBe(0);
    expect(result.totalScored).toBe(1);
  });

  it('returns actionable picks when the gate is open', async () => {
    const today = '2026-08-03';
    await dbRun(`INSERT INTO intraday_recommendations
      (symbol, computed_at, intraday_regime, intraday_score, conviction_level, classification, reasoning)
      VALUES ('OPENSTOCK', ?, 'RISK_ON', 85.0, 'S_ELITE', 'Strong Buy',
              '3 bullish / 0 bearish intraday screeners (Strong Buy); regime RISK_ON')`, [today]);

    const result = await caller.getIntradayTopPicks();
    expect(result.gateOpen).toBe(true);
    expect(result.gateReason).toBeNull();
    expect(result.picks.map((p: any) => p.symbol)).toContain('OPENSTOCK');
  });

  it('returns a null gate state (not false) when nothing has been scored yet', async () => {
    const result = await caller.getIntradayTopPicks();
    expect(result.gateOpen).toBeNull();
    expect(result.picks).toEqual([]);
    expect(result.totalScored).toBe(0);
  });
});
