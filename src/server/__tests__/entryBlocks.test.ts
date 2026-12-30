import pg from 'pg';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';

/** Real SQL against the vitest throwaway schema: no new position at a price band, or for five sessions after a bonus or split. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('entryBlocks.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const mockLive = vi.hoisted(() => vi.fn());
vi.mock('../liveQuotes', () => ({ loadLiveQuotes: mockLive }));

// A private copy of the tables: other test files empty nse_stocks, stock_ohlcv and unified_recommendations while this one runs.
const shared = process.env.VITEST_PG_SCHEMA, own = `${shared}_eb`;
const admin = new pg.Client({ connectionString: process.env.VITEST_PG_URL });
await admin.connect();
await admin.query(`CREATE SCHEMA "${own}";
  DO $$ DECLARE t text; BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = '${shared}' LOOP
      EXECUTE format('CREATE TABLE %I.%I (LIKE %I.%I INCLUDING ALL)', '${own}', t, '${shared}', t);
    END LOOP;
  END $$;
  INSERT INTO "${own}".__vitest_meta SELECT * FROM "${shared}".__vitest_meta`);   // lets globalSetup reap it after a crash
process.env.VITEST_PG_SCHEMA = own;
afterAll(async () => {
  await admin.query(`DROP SCHEMA "${own}" CASCADE`);
  await admin.end();
});

const { dbRun } = await import('../dbAsync');
const { fetchCircuitLocks } = await import('../tradeFacts');
const { fetchEntryBlocks } = await import('../planGuard');
const { createCallerFactory } = await import('../trpc');
const { commandCenterRouter } = await import('../routers/commandCenter.router');
const { fetchLongTermPicks } = await import('../telegramRecommendations');

const day = (n: number) => new Date(Date.now() - n * 86_400_000).toISOString().slice(0, 10);
const closed = { quotes: new Map(), asOf: null, marketOpen: false };
const live = (q: object) => ({ asOf: new Date().toISOString(), marketOpen: true, quotes: new Map([['EBUPPER', { symbol: 'EBUPPER', price: 105, open: 105, high: 106, low: 104, prevClose: 105, ...q }]]) }) as any;

beforeAll(async () => {
  mockLive.mockResolvedValue(closed);
  const at = new Date().toISOString();
  for (const s of ['EBUPPER', 'EBLOWER', 'EBFNO', 'EBNORMAL', 'EBNOBAND', 'EBBONUS', 'EBSPLIT', 'EBOLD', 'EBOTHER']) {
    await dbRun(`INSERT INTO nse_stocks (symbol, name, fno_eligible) VALUES (?, ?, ?)`, [s, s, s === 'EBFNO' ? 1 : 0]);
    await dbRun(`INSERT INTO unified_recommendations (symbol, computed_at, generated_at, regime, unified_score, conviction_level, classification, timeframe, valid_until,
                   entry_zone_low, entry_zone_high, stop_loss, target_1)
                 VALUES (?, ?, ?, 'BULL', 80, 'A_HIGH', 'Buy', 'SWING', ?, 90, 110, 50, 200)`, [s, day(0), at, new Date(Date.now() + 5 * 86_400_000).toISOString()]);
  }
  const bar = async (s: string, ago: number, h: number, l: number, c: number) =>
    dbRun(`INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, 1000)`, [s, day(ago), 100, h, l, c]);
  const band = async (s: string) => dbRun(`INSERT INTO mc_pricefeed_daily (symbol, date, upper_circuit, lower_circuit) VALUES (?, ?, 105, 95)`, [s, day(1)]);
  for (const [s, c] of [['EBUPPER', 105], ['EBLOWER', 95], ['EBFNO', 105], ['EBNORMAL', 103], ['EBNOBAND', 105]] as const) {
    await bar(s, 2, 101, 99, 100);
    await bar(s, 1, Math.max(c, 101), Math.min(c, 99), c);   // traded in a range, then closed at the band
    if (s !== 'EBNOBAND') await band(s);
  }
  for (let i = 1; i <= 12; i++) await dbRun(`INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('NIFTY50', ?, 1, 1, 1, 1, 1)`, [day(i)]);
  const filed = async (s: string, category: string, ago: number) => dbRun(
    `INSERT INTO nse_corporate_announcements (seq_id, symbol, category, summary, announced_at, disseminated_at) VALUES (?, ?, ?, 'x', ?, ?)`,
    [`${s}-${ago}`, s, category, `${day(ago)}T06:00:00Z`, `${day(ago)}T06:00:00Z`]);
  await filed('EBBONUS', 'Bonus', 5);                       // sessions 4, 3, 2 and 1 days ago: four completed since
  await filed('EBOLD', 'Bonus', 6);                         // five completed since
  await filed('EBOLD', 'Bonus', 1);                         // a follow-up filing does not start the wait again
  await filed('EBOTHER', 'Record Date', 1);
  await dbRun(`INSERT INTO stock_corporate_action_history (symbol, action_type, event_key, announce_date) VALUES
                 ('EBSPLIT', 'split', 'k', ?), ('EBOTHER', 'dividend', 'k', ?)`, [day(2), day(2)]);
});

const ALL = ['EBUPPER', 'EBLOWER', 'EBFNO', 'EBNORMAL', 'EBNOBAND', 'EBBONUS', 'EBSPLIT', 'EBOLD', 'EBOTHER'];

describe('fetchCircuitLocks', () => {
  it('reads a close at the exchange band as locked even when the day traded in a range', async () => {
    const locks = await fetchCircuitLocks(ALL);
    const lock = (s: string) => locks.get(s)?.lock;
    expect([lock('EBUPPER'), lock('EBLOWER'), lock('EBNORMAL')]).toEqual(['UPPER', 'LOWER', null]);
    expect(lock('EBFNO')).toBeNull();      // futures stocks have no fixed band: the exchange widens it during the day
    expect(lock('EBNOBAND')).toBeNull();
  });
});

describe('fetchEntryBlocks', () => {
  it('blocks band closes and bonus or split announcers, and nothing else', async () => {
    const got = await fetchEntryBlocks(ALL, closed as any);
    expect(Object.fromEntries([...got].map(([s, b]) => [s, b.state]).sort())).toEqual({
      EBBONUS: 'BONUS_OR_SPLIT_ANNOUNCED', EBLOWER: 'AT_PRICE_BAND', EBSPLIT: 'BONUS_OR_SPLIT_ANNOUNCED', EBUPPER: 'AT_PRICE_BAND',
    });
    expect([...got.values()].every((b) => b.invalidated && b.label.startsWith('Do not enter'))).toBe(true);
  });

  it('goes by the live price once the session is on', async () => {
    expect((await fetchEntryBlocks(['EBUPPER'], live({ changePct: 1 }))).size).toBe(0);
    expect((await fetchEntryBlocks(['EBUPPER'], live({ changePct: 4.98 }))).get('EBUPPER')?.state).toBe('AT_PRICE_BAND');
    expect((await fetchEntryBlocks(['EBUPPER'], live({ changePct: null }))).get('EBUPPER')?.state).toBe('AT_PRICE_BAND');
  });
});

describe('where a Buy is shown', () => {
  it('both pages carry the block and keep the ranking and the label', async () => {
    const api = createCallerFactory(commandCenterRouter)({} as any);
    const best = (await api.getBuyRecommendations({ conviction: 'ALL' })).picks as any[];
    const alpha = ((await api.getCommandCenter({})) as any).eodPicks as any[];
    for (const picks of [best, alpha]) {
      const p = picks.find((x) => x.symbol === 'EBUPPER');
      expect(p).toMatchObject({ classification: 'Buy', unified_score: 80, liveCheck: { state: 'AT_PRICE_BAND', invalidated: true } });
      expect(picks.find((x) => x.symbol === 'EBNORMAL').liveCheck).toBeNull();
    }
  });

  it('the Telegram pick says so', async () => {
    const picks = await fetchLongTermPicks(50);
    expect(picks.find((p) => p.symbol === 'EBBONUS')?.executionWarning).toMatch(/^Do not enter/);
    expect(picks.find((p) => p.symbol === 'EBNORMAL')?.executionWarning).toBeNull();
  });
});
