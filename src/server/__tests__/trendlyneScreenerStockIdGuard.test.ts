import { readFileSync } from 'node:fs';
import { vi, test, expect, beforeEach } from 'vitest';

// 2026-08-09 live audit: trendlyne_screener_stocks' PK is (screener_id, stock_id), and Trendlyne's
// own API declares stock_id as {"type":"number"} -- live-verified real values are plain integers
// (e.g. 59, 2999). 57,307 of 112,595 rows (50.9%) had a NON-numeric stock_id (often the resolved
// NSE symbol itself, e.g. "ALLCARGO") landing as a SEPARATE row instead of updating the real
// numeric-ID one, silently doubling every screener-count-based signal downstream. This test pins
// saveScreenerStocksToDB's guard: a non-numeric stockId must never be upserted.

const dbAllMock = vi.fn();
const dbTransactionMock = vi.fn();
const dbRunMock = vi.fn();
const loadLiveQuotesMock = vi.fn();

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(),
  dbAll: dbAllMock,
  dbRun: dbRunMock,
  dbTransaction: dbTransactionMock,
}));
vi.mock('../stockMapping', () => ({
  getStockMapping: vi.fn((q: string) => (/^\d+$/.test(q) ? { symbol: 'REALSYM' } : undefined)),
  getStockMappingByTLId: vi.fn().mockReturnValue(undefined),
  getStockMappingByName: vi.fn().mockReturnValue(undefined),
}));
vi.mock('../liveQuotes', () => ({ loadLiveQuotes: loadLiveQuotesMock }));

const { saveScreenerStocksToDB } = await import('../trendlyneScreener');

function makeTx() {
  const all = vi.fn().mockResolvedValue([]); // no pre-existing rows to remove
  const run = vi.fn().mockResolvedValue(undefined);
  return { all, run };
}

beforeEach(() => {
  dbAllMock.mockReset().mockResolvedValue([]); // screener_appearances snapshot
  dbRunMock.mockReset();
  dbTransactionMock.mockReset();
  loadLiveQuotesMock.mockReset().mockResolvedValue({ quotes: new Map(), asOf: null, marketOpen: null });
});

test('a non-numeric stockId (e.g. the NSE symbol itself) is never upserted', async () => {
  const tx = makeTx();
  dbTransactionMock.mockImplementation(async (cb: any) => cb(tx));

  await saveScreenerStocksToDB('cci-overbought', [
    { stockId: '59', name: 'Allcargo Logistics Ltd.' },   // valid: purely numeric
    { stockId: 'ALLCARGO', name: 'Allcargo Logistics Ltd.' }, // invalid: the symbol itself
  ]);

  // Only the INSERT/upsert into trendlyne_screener_stocks itself is in scope here (the
  // screener_appearances/history diff-patch calls elsewhere are a separate concern) --
  // exactly one such call, and it carries the real numeric stockId, never the symbol.
  const upsertCalls = tx.run.mock.calls.filter((c: any[]) => String(c[0]).includes('INSERT INTO trendlyne_screener_stocks'));
  expect(upsertCalls).toHaveLength(1);
  expect(upsertCalls[0][1]).toEqual(['cci-overbought', '59', 'REALSYM', expect.any(String), expect.any(String), expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/)]);
  expect(tx.run.mock.calls.some((c: any[]) => c[1]?.includes('ALLCARGO'))).toBe(false);
});

test('an all-invalid batch upserts nothing but does not throw', async () => {
  const tx = makeTx();
  dbTransactionMock.mockImplementation(async (cb: any) => cb(tx));

  await expect(
    saveScreenerStocksToDB('some-screener', [
      { stockId: 'FOO', name: 'Foo Ltd.' },
      { stockId: 'BAR-1', name: 'Bar Ltd.' },
    ])
  ).resolves.not.toThrow();

  expect(tx.run).not.toHaveBeenCalled();
});

test('a stale non-numeric row already in the DB is removed on the next sync', async () => {
  const tx = makeTx();
  // Simulate a prior bad row (stock_id='ALLCARGO') plus a good one (stock_id='59') already stored.
  tx.all.mockResolvedValue([{ stock_id: 'ALLCARGO' }, { stock_id: '59' }]);
  dbTransactionMock.mockImplementation(async (cb: any) => cb(tx));

  await saveScreenerStocksToDB('cci-overbought', [
    { stockId: '59', name: 'Allcargo Logistics Ltd.' },
  ]);

  const deleteCalls = tx.run.mock.calls.filter((c: any[]) => String(c[0]).includes('DELETE'));
  expect(deleteCalls.some((c: any[]) => c[1][1] === 'ALLCARGO')).toBe(true);
});

// AF-20261119-04: getStockMapping resolves a Trendlyne id only through stocklist.ts (2,000 names),
// so 40,196 of 81,488 numeric-id rows were stored with symbol NULL and only the (now removed)
// symbol-keyed duplicates from trendlyne_screener_discovery.py carried those members. Every
// screener row carries the exchange's own NSEcode; it is the symbol.
test('the row\'s own NSE symbol is stored, not a stocklist lookup that misses unmapped ids', async () => {
  const tx = makeTx();
  dbTransactionMock.mockImplementation(async (cb: any) => cb(tx));

  await saveScreenerStocksToDB('adx-mild', [{ stockId: '2106579', name: 'JG Chemicals Ltd.', symbol: 'JGCHEM' }]);

  const upsert = tx.run.mock.calls.find((c: any[]) => String(c[0]).includes('INSERT INTO trendlyne_screener_stocks'));
  expect(upsert![1]).toEqual(['adx-mild', '2106579', 'JGCHEM',   expect.any(String), expect.any(String), expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/)]);
});

test('fetchTrendlyneScreenerData takes the symbol from the NSEcode column', async () => {
  const { fetchTrendlyneScreenerData } = await import('../trendlyneScreener');
  const headers = ['get_full_name', 'NSEcode', 'stock_id', 'currentPrice'].map(unique_name => ({ unique_name }));
  const body = { head: { status: '0' }, body: { screenObj: { title: 'ADX' }, tableHeaders: headers,
    tableData: [['JG Chemicals Ltd.', 'JGCHEM', 2106579, 412.5], ['Bse Only Ltd.', '', 99, 10]] } };
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  try {
    const res = await fetchTrendlyneScreenerData('756513', 'ADX', 0, true);
    expect(res.data.map(s => [s.stockId, s.symbol])).toEqual([['2106579', 'JGCHEM'], ['99', undefined]]);
  } finally {
    fetchSpy.mockRestore();
  }
});

test('screener performance keeps missing movement blank, uses live 1D, and preserves provider 5D', async () => {
  const { fetchTrendlyneScreenerData } = await import('../trendlyneScreener');
  const headers = ['get_full_name', 'NSEcode', 'stock_id', 'currentPrice', 'pReturn1D', 'pPercentChange', 'pReturn1W', 'pReturn5D', 'pReturn1M']
    .map(unique_name => ({ unique_name }));
  const body = { head: { status: '0' }, body: { screenObj: { title: 'ADX' }, tableHeaders: headers,
    tableData: [
      ['JG Chemicals Ltd.', 'JGCHEM', 2106579, 412.5, '1.2', '', '-2.1', '3.25', '5.4'],
      ['Second Ltd.', 'NEWSYM', 100, 10, '0.85', '', '1.1', '1.4', '4.2'],
      ['Third Ltd.', 'BLANKSYM', 101, 20, '', '', '', '', ''],
    ] } };
  loadLiveQuotesMock.mockResolvedValue({
    quotes: new Map([['JGCHEM', { symbol: 'JGCHEM', price: 415, changePct: 1.7 }]]),
    asOf: '2026-11-20T06:00:00.000Z', marketOpen: true,
  });
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  try {
    const res = await fetchTrendlyneScreenerData('756513', 'ADX', 0, true);
    expect(res.data.map(s => [s.ltp, s.changePercent, s.return_1d, s.return_1w, s.return_5d, s.return_1m])).toEqual([
      [415, 1.7, 1.2, -2.1, 3.25, 5.4],
      [10, 0.85, 0.85, 1.1, 1.4, 4.2],
      [20, null, null, undefined, null, undefined],
    ]);
  } finally {
    fetchSpy.mockRestore();
  }
});

test('a canonically mapped id keeps our symbol when Trendlyne\'s NSEcode differs (LTM vs LTIM)', async () => {
  const { fetchTrendlyneScreenerData } = await import('../trendlyneScreener');
  const { getStockMappingByTLId } = await import('../stockMapping');
  vi.mocked(getStockMappingByTLId).mockImplementation((id: string) => (id === '4596' ? { symbol: 'LTIM' } as any : undefined));
  const headers = ['get_full_name', 'NSEcode', 'stock_id'].map(unique_name => ({ unique_name }));
  const body = { head: { status: '0' }, body: { screenObj: { title: 'X' }, tableHeaders: headers,
    tableData: [['LTIMindtree Ltd.', 'LTM', 4596]] } };
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  try {
    const res = await fetchTrendlyneScreenerData('1', 'X', 0, true);
    expect(res.data[0].symbol).toBe('LTIM');
  } finally {
    fetchSpy.mockRestore();
    vi.mocked(getStockMappingByTLId).mockReturnValue(undefined);
  }
});

// AF-20261224-62: the exit was written to screener_appearances first and to screener_history_log in a
// second step. A restart between the two on 2026-12-22 left 71 history rows open for good, because the
// next sync no longer saw those stocks as members.
test('an exit is written to both screener tables in one transaction', async () => {
  const txs: ReturnType<typeof makeTx>[] = [];
  dbTransactionMock.mockImplementation(async (cb: any) => { const tx = makeTx(); txs.push(tx); return cb(tx); });
  dbAllMock.mockResolvedValue([{ symbol: 'GONE' }]);

  await saveScreenerStocksToDB('some-screener', [{ stockId: '59', name: 'Allcargo Logistics Ltd.' }]);

  const exits = (calls: any[][]) => calls.map((c) => String(c[0]))
    .filter((q) => /UPDATE screener_(appearances|history_log)/.test(q));
  expect(exits(dbRunMock.mock.calls)).toEqual([]);
  expect(txs.map((tx) => exits(tx.run.mock.calls).length).filter(Boolean)).toEqual([2]);
});

test('the MoneyControl sync writes both exit updates through its transaction', () => {
  const src = readFileSync(new URL('../moneycontrolScreener.ts', import.meta.url), 'utf8');
  expect(src).not.toMatch(/dbRun\(\s*`UPDATE screener_(appearances|history_log)/);
  expect(src.match(/tx\.run\(\s*`UPDATE screener_(appearances|history_log)/g)).toHaveLength(2);
});
