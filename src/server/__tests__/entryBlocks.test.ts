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
const { shortlistPicks, shortlistNote } = await import('../telegramRecommendations');
const { fetchShortlist, shortlistIsUpToDate } = await import('../shortlist');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');
const { dbGet } = await import('../dbAsync');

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

});

/** The Shortlist (AF-20261231-03): what shortlist.py stored, read back for the pages and the message. */
describe('fetchShortlist', () => {
  const place = (symbol: string, over: object = {}) => ({ symbol, timeframe: 'SWING', sector: 'IT', joined: day(0), stop: 50, target: 200,
    priced_on: day(1), anchor: 103, score: 80, rank: 1, of: 9, left: null, reason: null, ...over });
  const store = (session: string, places: object[]) => dbRun(
    `INSERT INTO app_settings (key, value) VALUES ('shortlist', ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value`, [JSON.stringify({ session, places })]);
  const at = async (symbol: string) => (await fetchShortlist()).places.find((p) => p.symbol === symbol)!;

  it('says there is no list before the first one is made', async () => {
    expect(await fetchShortlist()).toMatchObject({ session: null, rankedFor: day(0), upToDate: false, places: [] });
    expect(await shortlistIsUpToDate()).toBe(false);
  });

  it('shows the stocks still on it, tells new from running, and counts sessions and the move since joining', async () => {
    await store(day(0), [place('EBNORMAL', { joined: day(2), priced_on: day(3), anchor: 100 }), place('EBOTHER'), place('EBLOWER', { left: day(1), reason: 'stop' })]);
    const list = await fetchShortlist();
    expect(list.upToDate).toBe(true);
    expect(list.places.map((p) => p.symbol)).toEqual(['EBNORMAL', 'EBOTHER']);
    expect(list.places[0]).toMatchObject({ isNew: false, day: 3, days: 5, stop: 50, target: 200, of: 9, notes: [] });
    expect(list.places[0].sinceJoinedPct).toBeCloseTo(3, 6);          // opened at 100 two sessions ago, last closed at 103
    expect(list.places[1]).toMatchObject({ isNew: true, day: 1, sinceJoinedPct: null });
  });

  it('moves the stop and the target with a split', async () => {
    await store(day(0), [place('EBFNO', { joined: day(1), priced_on: day(2), anchor: 200, stop: 160, target: 260 })]);
    expect(await at('EBFNO')).toMatchObject({ stop: 80, target: 130 });
  });

  it('keeps a stock that is no longer a Buy or may not be entered now, and says so on the page and in the message', async () => {
    await store(day(0), [place('EBBONUS'), place('EBNOBAND', { joined: day(1) })]);
    await dbRun(`UPDATE unified_recommendations SET classification = 'Hold' WHERE symbol = 'EBNOBAND'`);
    const list = await fetchShortlist();
    await dbRun(`UPDATE unified_recommendations SET classification = 'Buy' WHERE symbol = 'EBNOBAND'`);
    expect(list.places[0].notes[0]).toMatch(/^Do not enter/);
    expect(list.places[1].notes).toEqual([expect.stringMatching(/^No longer ranked a Buy \(\d\w\w of 9\)$/)]);
    const picks = shortlistPicks(list);
    expect(picks.map((p) => p.symbol)).toEqual(['EBBONUS', 'EBNOBAND']);
    expect(picks[0]).toMatchObject({ running: null, executionWarning: expect.stringMatching(/^Do not enter/) });
    expect(picks[1]).toMatchObject({ running: { day: 2, days: 5 }, executionWarning: expect.stringMatching(/^No longer ranked a Buy/) });
  });

  it('is not up to date once a newer ranking exists, and the message says which list it shows', async () => {
    await store(day(1), [place('EBNORMAL', { joined: day(1) })]);
    const list = await fetchShortlist();
    expect(list.upToDate).toBe(false);
    expect(await shortlistIsUpToDate()).toBe(false);
    expect(shortlistNote(list)).toBe(`The Shortlist was not updated for ${day(0)}. Below is the list made for ${day(1)}.`);
    expect(shortlistNote({ ...list, upToDate: true })).toBeNull();
  });

  it('the health check fails when the list is behind a settled ranking', async () => {
    const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'shortlist-freshness')!;
    const status = async () => check.evaluate(await dbGet(check.sql) as any, new Date()).status;
    const settled = (hours: number) => dbRun(`UPDATE unified_recommendations SET generated_at = ?`, [new Date(Date.now() - hours * 3_600_000).toISOString()]);
    await store(day(0), []);
    expect(await status()).toBe('pass');
    await store(day(1), []);
    await settled(1);
    expect(await status()).toBe('pass');          // the list is made a minute after the ranking
    await settled(3);
    expect(await status()).toBe('fail');
    await dbRun(`DELETE FROM app_settings WHERE key = 'shortlist'`);
    expect(await status()).toBe('warn');
  });

  it('the page route returns the same stocks', async () => {
    await store(day(0), [place('EBNORMAL'), place('EBOTHER')]);
    const got = await createCallerFactory(commandCenterRouter)({} as any).getShortlist();
    expect(got.places.map((p) => p.symbol)).toEqual(['EBNORMAL', 'EBOTHER']);
    expect(got).not.toHaveProperty('sameDay');
  });
});
