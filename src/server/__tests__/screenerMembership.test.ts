import { afterAll, beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * AF-20261231-06: four vendor syncs record the same fact, a stock joining or leaving a list. This runs the four
 * real syncs against the throwaway schema, with only the vendor download faked, and reads the rows back. It was
 * written against the four separate copies of that step and passed on them, so it holds the shared step to the
 * rows they wrote.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('screenerMembership.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}

// One MoneyControl id for all four: provider ids overlap, so every case also runs beside other providers' rows.
const LIST = '146';
const download = vi.hoisted(() => ({ symbols: [] as string[] }));

vi.mock('../lib/async', async (orig) => ({ ...(await orig<object>()), delay: async () => {} }));
vi.mock('../mcApiService', () => ({
  mcFetchJson: async (url: string) => (url.endsWith(`scanId=${LIST}`)
    ? { success: 1, data: { list: { scannerName: 'Test List', scannerDetails: download.symbols.map(s => ({ stkId: `mc-${s}` })) } } }
    : { success: 0 }),
}));
vi.mock('../stockMapping', async (orig) => ({
  ...(await orig<object>()),
  getSymbolFromMcsymbol: (id: string) => id.replace(/^mc-/, ''),
}));
vi.mock('../etnow', () => ({
  fetchETnowScreener: async (id: string) => ({ dataList: id === LIST ? download.symbols.map(s => ({ assetSymbol: s, assetName: s })) : [] }),
}));
vi.mock('../etMarketstats', async (orig) => ({
  ...(await orig<object>()),
  getEtMarketstatsScreenerDefs: async () => [{ screenerKey: LIST, label: 'Test List' }],
  fetchEtMarketstatsAllPages: async () => ({ dataList: download.symbols.map(s => ({ assetSymbol: s, assetName: s, assetExchangeId: '50', data: [] })) }),
}));

const { dbAll, dbRun } = await import('../dbAsync');
const { syncEtMarketstatsScreeners } = await import('../etMarketstatsSync');
const { syncETnowScreeners } = await import('../etnowScreenerSync');
const { syncMoneyControlScreeners } = await import('../moneycontrolScreener');
const { saveScreenerStocksToDB } = await import('../trendlyneScreener');

const trendlyneId = (symbol: string) => String([...symbol].reduce((n, c) => n * 31 + c.charCodeAt(0), 7) % 1_000_000_007);

const PROVIDERS = [
  { source: 'et_marketstats', sync: () => syncEtMarketstatsScreeners(), keepsHistoryLog: false, emptyDownloadClosesAll: false,
    stored: `SELECT count(*)::int AS n FROM et_marketstats_screener_stocks WHERE screener_key = ?` },
  { source: 'etnow', sync: () => syncETnowScreeners(), keepsHistoryLog: false, emptyDownloadClosesAll: false,
    stored: `SELECT count(*)::int AS n FROM etnow_screener_stocks WHERE screener_id = ?` },
  { source: 'moneycontrol', sync: () => syncMoneyControlScreeners(), keepsHistoryLog: true, emptyDownloadClosesAll: true,
    stored: `SELECT count(*)::int AS n FROM moneycontrol_screener_stocks WHERE scan_id = ?` },
  { source: 'trendlyne', keepsHistoryLog: true, emptyDownloadClosesAll: true,
    sync: () => saveScreenerStocksToDB(LIST, download.symbols.map(s => ({ stockId: trendlyneId(s), name: s, symbol: s }))),
    stored: `SELECT count(*)::int AS n FROM trendlyne_screener_stocks WHERE screener_id = ?` },
] as const;

const wipe = async () => {
  for (const sql of [
    `DELETE FROM screener_appearances WHERE screener_id = ?`, `DELETE FROM screener_history_log WHERE screener_id = ?`,
    `DELETE FROM et_marketstats_screener_stocks WHERE screener_key = ?`, `DELETE FROM etnow_screener_stocks WHERE screener_id = ?`,
    `DELETE FROM moneycontrol_screener_stocks WHERE scan_id = ?`, `DELETE FROM trendlyne_screener_stocks WHERE screener_id = ?`,
    `DELETE FROM etnow_screeners WHERE screener_id = ?`, `DELETE FROM moneycontrol_screeners WHERE scan_id = ?`,
    `DELETE FROM screener_master WHERE scan_id = ?`,
  ]) await dbRun(sql, [LIST]);
};

/** One line per episode: "SYMBOL joined left". A dash means still on the list. */
const appearances = async (source: string) => (await dbAll<{ line: string }>(
  `SELECT symbol || ' ' || to_char(appeared_date AT TIME ZONE 'UTC', 'MM-DD') || ' '
          || COALESCE(to_char(exited_date AT TIME ZONE 'UTC', 'MM-DD'), '-') AS line
     FROM screener_appearances WHERE screener_id = ? AND source = ? ORDER BY symbol, appeared_date`, [LIST, source])).map(r => r.line);
const historyLog = async (source: string) => (await dbAll<{ line: string }>(
  `SELECT symbol || ' ' || to_char(entry_date, 'MM-DD') || ' ' || COALESCE(to_char(exit_date, 'MM-DD'), '-') AS line
     FROM screener_history_log WHERE screener_id = ? AND source = ? ORDER BY symbol, entry_date`, [LIST, source])).map(r => r.line);

afterAll(async () => { vi.useRealTimers(); await wipe(); });

describe.each(PROVIDERS)('$source records who joined and left a list', (p) => {
  const syncOn = async (day: string, symbols: string[], time = '06:00:00') => {
    vi.setSystemTime(new Date(`2026-${day}T${time}.000Z`));
    download.symbols = symbols;
    await p.sync();
  };
  const expectEpisodes = async (lines: string[]) => {
    expect(await appearances(p.source)).toEqual(lines);
    expect(await historyLog(p.source)).toEqual(p.keepsHistoryLog ? lines : []);
  };

  beforeEach(async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    await wipe();
    await dbRun(`INSERT INTO etnow_screeners (screener_id, screener_name) VALUES (?, 'Test List')`, [LIST]);
  });

  it('opens an episode for a new member, closes a leaver, and leaves a staying member alone', async () => {
    await syncOn('12-01', ['TSTA', 'TSTB']);
    await expectEpisodes(['TSTA 12-01 -', 'TSTB 12-01 -']);
    await syncOn('12-02', ['TSTB', 'TSTC']);
    await expectEpisodes(['TSTA 12-01 12-02', 'TSTB 12-01 -', 'TSTC 12-02 -']);
    await syncOn('12-03', ['TSTB', 'TSTC']);
    await expectEpisodes(['TSTA 12-01 12-02', 'TSTB 12-01 -', 'TSTC 12-02 -']);
    await syncOn('12-04', ['TSTA', 'TSTB', 'TSTC']);
    await expectEpisodes(['TSTA 12-01 12-02', 'TSTA 12-04 -', 'TSTB 12-01 -', 'TSTC 12-02 -']);
  });

  it('stores the time the sync saw the stock, not only the date', async () => {
    await syncOn('12-01', ['TSTA'], '07:41:05');
    const [row] = await dbAll<{ at: string }>(
      `SELECT to_char(appeared_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') AS at FROM screener_appearances WHERE screener_id = ? AND source = ?`,
      [LIST, p.source]);
    expect(row.at).toBe('2026-12-01 07:41:05');
  });

  it("never opens or closes another provider's episode for the same list id and stock", async () => {
    const others = PROVIDERS.map(o => o.source).filter(s => s !== p.source);
    for (const s of others) {
      await dbRun(`INSERT INTO screener_appearances (screener_id, source, symbol, appeared_date) VALUES (?, ?, 'TSTA', '2026-11-20T00:00:00Z')`, [LIST, s]);
      await dbRun(`INSERT INTO screener_history_log (symbol, screener_id, entry_date, source) VALUES ('TSTA', ?, '2026-11-20', ?)`, [LIST, s]);
    }
    await syncOn('12-01', ['TSTA']);
    await expectEpisodes(['TSTA 12-01 -']);
    await syncOn('12-02', ['TSTB']);
    await expectEpisodes(['TSTA 12-01 12-02', 'TSTB 12-02 -']);
    for (const s of others) {
      expect(await appearances(s)).toEqual(['TSTA 11-20 -']);
      expect(await historyLog(s)).toEqual(['TSTA 11-20 -']);
    }
  });

  it('records exits on a short download even though the stored member rows are kept', async () => {
    const all = Array.from({ length: 12 }, (_, i) => `TST${String.fromCharCode(65 + i)}`);
    await syncOn('12-01', all);
    await syncOn('12-02', all.slice(0, 2));
    await expectEpisodes(all.map((s, i) => `${s} 12-01 ${i < 2 ? '-' : '12-02'}`));
    expect((await dbAll<{ n: number }>(p.stored, [LIST]))[0].n).toBe(12);
  });

  // AF-20261231-14: the kept rows used to raise the bar for the next download, so a list with daily turnover only grew.
  it('removes the kept rows once a second download confirms the shorter list', async () => {
    const all = Array.from({ length: 24 }, (_, i) => `TST${String.fromCharCode(65 + i)}`);
    await syncOn('12-01', all.slice(0, 12));
    await syncOn('12-02', all.slice(12, 14));
    await syncOn('12-03', all.slice(13, 16));
    expect((await dbAll<{ n: number }>(p.stored, [LIST]))[0].n).toBe(3);
  });

  it('keeps the stored rows through repeated empty downloads, and clears them when the list has members again', async () => {
    await syncOn('12-01', ['TSTA', 'TSTB']);
    await syncOn('12-02', []);
    await syncOn('12-03', []);
    expect((await dbAll<{ n: number }>(p.stored, [LIST]))[0].n).toBe(2);
    await syncOn('12-04', ['TSTB', 'TSTC']);
    expect((await dbAll<{ n: number }>(p.stored, [LIST]))[0].n).toBe(2);
  });

  it(p.emptyDownloadClosesAll ? 'closes every episode on an empty download' : 'records nothing on an empty download', async () => {
    await syncOn('12-01', ['TSTA', 'TSTB']);
    await syncOn('12-02', []);
    const left = p.emptyDownloadClosesAll ? '12-02' : '-';
    await expectEpisodes([`TSTA 12-01 ${left}`, `TSTB 12-01 ${left}`]);
  });

  // The day is part of the key, so a same-day return cannot open a second episode; the next day's sync does.
  // AF-20270102-06: MoneyControl answers "no stocks" for a full list on a bad day and serves the same stocks the next.
  // An emptied Trendlyne list is real: the next download holds other stocks.
  it(p.source === 'trendlyne' ? 'closes a list of ten on an empty download' : 'keeps a list of ten open through an empty download', async () => {
    const ten = Array.from({ length: 10 }, (_, i) => `TST${String.fromCharCode(65 + i)}`);
    await syncOn('12-01', ten);
    await syncOn('12-02', []);
    await expectEpisodes(ten.map(s => `${s} 12-01 ${p.source === 'trendlyne' ? '12-02' : '-'}`));
    if (p.source === 'trendlyne') return;
    await syncOn('12-03', ten.slice(1));
    await expectEpisodes(ten.map((s, i) => `${s} 12-01 ${i === 0 ? '12-03' : '-'}`));
  });

  it('keeps a stock that leaves and returns on one day closed until the next day', async () => {
    await syncOn('12-01', ['TSTA', 'TSTB']);
    await syncOn('12-01', ['TSTB'], '08:00:00');
    await syncOn('12-01', ['TSTA', 'TSTB'], '10:00:00');
    await expectEpisodes(['TSTA 12-01 12-01', 'TSTB 12-01 -']);
    await syncOn('12-02', ['TSTA', 'TSTB']);
    await expectEpisodes(['TSTA 12-01 12-01', 'TSTA 12-02 -', 'TSTB 12-01 -']);
  });
});

it('trendlyne counts a row whose id is not a number as a member, though it stores no stock row for it', async () => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-12-01T06:00:00.000Z'));
  await wipe();
  await saveScreenerStocksToDB(LIST, [{ stockId: 'TSTA', name: 'A', symbol: 'TSTA' }]);
  expect(await appearances('trendlyne')).toEqual(['TSTA 12-01 -']);
  expect((await dbAll<{ n: number }>(PROVIDERS[3].stored, [LIST]))[0].n).toBe(0);
});
