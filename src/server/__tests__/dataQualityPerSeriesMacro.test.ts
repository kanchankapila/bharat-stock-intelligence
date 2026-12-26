import { describe, it, expect, beforeEach } from 'vitest';

/**
 * Audit B-05 (2026-10-08): table-level freshness hid single-series holes.
 *  - macro-asset-prices-freshness reads MAX(date) over the whole table, so it passed through a
 *    22-day NULL ret_5d hole on US10Y/DXY/SP500 (08-06..09-04) -- the inputs the HMM reads.
 *  - market_breadth carried rows on 2026-10-02 (holiday) and 10-04 (Sunday) that the HMM ffills.
 * These run the checks' real SQL against the vitest throwaway schema.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityPerSeriesMacro.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS, NSE_SPECIAL_SESSIONS } = await import('../dataQualityChecks');

async function run(id: string) {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === id);
  expect(check, `check ${id} is registered`).toBeDefined();
  const row = await dbGet(check!.sql, check!.params ?? []);
  return check!.evaluate(row as Record<string, any> | undefined, new Date());
}

describe('macro-series-freshness (per series, not per table)', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".macro_asset_prices`);
  });

  async function seed(symbol: string, ret5NullForDays: number) {
    // 30 calendar days of rows up to yesterday; the last `ret5NullForDays` carry ret_5d NULL.
    await dbRun(
      `INSERT INTO "${SCHEMA}".macro_asset_prices (date, symbol, close, ret_5d)
       SELECT CURRENT_DATE - g, ?, 100, CASE WHEN g <= ? THEN NULL ELSE 0.5 END
       FROM generate_series(1, 30) g`,
      [symbol, ret5NullForDays],
    );
  }

  it('passes when every HMM series is fresh', async () => {
    for (const s of ['INDIAVIX', 'US10Y', 'DXY', 'SP500', 'RBI_REPO_RATE']) await seed(s, 0);
    expect((await run('macro-series-freshness')).status).toBe('pass');
  });

  it('WARNS on a 10-day NULL ret_5d run on DXY although the table MAX(date) is fresh', async () => {
    for (const s of ['INDIAVIX', 'US10Y', 'SP500', 'RBI_REPO_RATE']) await seed(s, 0);
    await seed('DXY', 10);
    const r = await run('macro-series-freshness');
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('DXY');
    // the table-level check cannot see it -- that is the blind spot this closes
    expect((await run('macro-asset-prices-freshness')).status).toBe('pass');
  });

  it('needs only a close for the repo rate, and fails when it has no row (AF-20261227-06)', async () => {
    for (const s of ['INDIAVIX', 'US10Y', 'DXY', 'SP500']) await seed(s, 0);
    const missing = await run('macro-series-freshness');
    expect(missing.status).toBe('fail');
    expect(missing.detail).toContain('RBI_REPO_RATE');
    await seed('RBI_REPO_RATE', 30);
    expect((await run('macro-series-freshness')).status).toBe('pass');
  });

  it('flags a series that is missing entirely', async () => {
    for (const s of ['INDIAVIX', 'US10Y', 'DXY']) await seed(s, 0);
    const r = await run('macro-series-freshness');
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('SP500');
  });
});

describe('market-breadth-trading-day', () => {
  // Most recent Sunday, and the Friday before it.
  const SUNDAY = `CURRENT_DATE - EXTRACT(ISODOW FROM CURRENT_DATE)::int`;
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".market_breadth`);
    await dbRun(`DELETE FROM "${SCHEMA}".market_holidays`);
    await dbRun(`INSERT INTO "${SCHEMA}".market_breadth (date, adv_decline_ratio)
                 VALUES (${SUNDAY} - 3, 0.5), (${SUNDAY} - 4, 0.4)`);
  });

  it('passes when every recent row is a session', async () => {
    expect((await run('market-breadth-trading-day')).status).toBe('pass');
  });

  it('warns on a Sunday row', async () => {
    await dbRun(`INSERT INTO "${SCHEMA}".market_breadth (date, adv_decline_ratio) VALUES (${SUNDAY}, 0.2219)`);
    expect((await run('market-breadth-trading-day')).status).toBe('warn');
  });

  it('accepts a row on a declared special session such as Muhurat Sunday', async () => {
    expect(NSE_SPECIAL_SESSIONS).toContain('2026-11-08');
    const sunday = (await dbGet<{ d: string }>(`SELECT (${SUNDAY})::text AS d`))!.d;
    await dbRun(`INSERT INTO "${SCHEMA}".market_breadth (date, adv_decline_ratio) VALUES (${SUNDAY}, 0.8)`);
    NSE_SPECIAL_SESSIONS.push(sunday);
    try {
      expect((await run('market-breadth-trading-day')).status).toBe('pass');
    } finally {
      NSE_SPECIAL_SESSIONS.pop();
    }
  });

  it('warns on a known NSE holiday row', async () => {
    await dbRun(`INSERT INTO "${SCHEMA}".market_holidays (date, exchange) VALUES (${SUNDAY} - 2, 'NSE')`);
    await dbRun(`INSERT INTO "${SCHEMA}".market_breadth (date, adv_decline_ratio) VALUES (${SUNDAY} - 2, 0.2219)`);
    expect((await run('market-breadth-trading-day')).status).toBe('warn');
  });

  // 2026-11-11: the pass detail was a fixed sentence, byte-identical on 200+ runs, so
  // dq-uninformative-checks correctly reported this check as reading a frozen input. The pass
  // detail must carry the population it judged, so a writer that stops writing changes it.
  it('pass detail names the judged row count and latest date, so it moves as rows land', async () => {
    const before = (await run('market-breadth-trading-day')).detail;
    await dbRun(`INSERT INTO "${SCHEMA}".market_breadth (date, adv_decline_ratio) VALUES (${SUNDAY} - 5, 0.6)`);
    const after = await run('market-breadth-trading-day');
    expect(after.status).toBe('pass');
    expect(after.detail).toContain('0 of 3');
    expect(after.detail).not.toBe(before);
  });
});

describe('dq-uninformative-checks (real SQL)', () => {
  beforeEach(async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".data_quality_history`);
    await dbRun(`DELETE FROM "${SCHEMA}".data_quality_results`);
  });

  // 2026-11-11: its verdict is derived from every OTHER check, so one genuinely stuck check
  // kept it warn on every run and it then listed itself as a second stuck check.
  it('does not count its own history as a stuck check', async () => {
    const now = Date.now();
    for (const id of ['dq-uninformative-checks', 'really-stuck']) {
      await dbRun(`INSERT INTO "${SCHEMA}".data_quality_results (check_id, status) VALUES (?, 'warn')`, [id]);
      for (let i = 0; i < 12; i++) {
        await dbRun(`INSERT INTO "${SCHEMA}".data_quality_history (check_id, status, detail, checked_at) VALUES (?, 'warn', 'x', ?)`,
          [id, now - i * 60_000]);
      }
    }
    const r = await run('dq-uninformative-checks');
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('1 check(s) have returned the SAME non-pass verdict');
    expect(r.detail).toContain('really-stuck');
    expect(r.detail).not.toMatch(/verdict on every one of their last 10\+ runs: [^.]*dq-uninformative-checks/);
  });
});

describe('bulk-endpoint-fetcher-coverage pre-open denominator, through the real SQL (AF-20261128-03)', () => {
  it('uses the source\'s own 45-day best, not a stock master that has outgrown it', async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".preopen_stock_snapshot`);
    await dbRun(`DELETE FROM "${SCHEMA}".nse_stocks`);
    await dbRun(`INSERT INTO "${SCHEMA}".nse_stocks (symbol, name) SELECT 'ZZ' || g, 'x' FROM generate_series(1, 30) g`);
    await dbRun(`INSERT INTO "${SCHEMA}".preopen_stock_snapshot (symbol, snapshot_date)
                 SELECT 'ZZ' || g, CURRENT_DATE FROM generate_series(1, 25) g`);
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'bulk-endpoint-fetcher-coverage')!;
    const row = await dbGet<Record<string, unknown>>(check.sql, check.params ?? []);
    expect(Number(row?.canon_universe)).toBe(30);
    expect(Number(row?.preopen_universe)).toBe(25);
    await dbRun(`DELETE FROM "${SCHEMA}".preopen_stock_snapshot`);
    await dbRun(`DELETE FROM "${SCHEMA}".nse_stocks`);
  });
});
