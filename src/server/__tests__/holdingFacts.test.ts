import { beforeEach, describe, expect, it, vi } from 'vitest';

// The portfolio page showed only a hand-written note, which went stale at the next result (owner, 2027-01-01).
const state = { fail: false, holdings: [] as any[] };
const FACT_ROWS = {
  status: [{ symbol: 'AAA', core: true, rating: 'Strong Buy', rank: 3, of: 900, ranked_for: '2026-12-31' }],
  results: [{ symbol: 'AAA', period_end: '2026-09-30', filed_at: '2026-10-30T12:00:00Z', revenue: 1200, pat: 130, revenue_ago: 1000, pat_ago: 90, newest_filed: '2026-09-30', newest_filed_at: '2026-10-30T12:00:00Z' }],
  levels: [{ symbol: 'AAA', avg50: 100, low: 80, high: 150, sessions: 250 }],
};
vi.mock('../dbAsync', () => ({
  dbRun: vi.fn(),
  dbAll: vi.fn(async (sql: string) => {
    if (sql.includes('FROM portfolio_holdings')) return state.holdings;
    if (state.fail) throw new Error('read failed');
    if (sql.includes('core_universe')) return FACT_ROWS.status;
    if (sql.includes('nse_filing_financials')) return FACT_ROWS.results;
    if (sql.includes('FROM stock_ohlcv')) return FACT_ROWS.levels;
    return [];
  }),
}));
vi.mock('../session', async (real) => ({ ...(await real<object>()), verifySession: vi.fn(async () => ({ uid: 'u1', isAdmin: false })) }));
vi.mock('../liveStockData', () => ({ fetchStockDataWithCache: vi.fn(async (s: string) => (s === 'NOQ' ? null : { price: 110, sector: 'X', name: s })) }));
vi.mock('../liveQuotes', () => ({ loadLiveQuotes: vi.fn(async () => ({ quotes: new Map(), marketOpen: false })) }));
vi.mock('../planGuard', () => ({ fetchEntryBlocks: vi.fn(async () => new Map()) }));
vi.mock('../tradeFacts', async (real) => ({ ...(await real<object>()), fetchTradeFacts: vi.fn(async () => new Map([['AAA', { nextResultDate: '2027-01-22', lastBarDate: '2026-12-31' }]])) }));

const { holdingStatus } = await import('../holdingFacts');
const { portfolioRouter } = await import('../routers/portfolio.router');
const { createCallerFactory } = await import('../trpc');

const base = {
  core: true as boolean | null, rating: 'Strong Buy' as string | null, rank: 3 as number | null, of: 900 as number | null, rankedFor: '2026-12-31' as string | null,
  results: { periodEnd: '2026-09-30', filedAt: '2026-10-30T12:00:00Z', revenue: 1200, pat: 130, revenueAgo: 1000 as number | null, patAgo: 90 as number | null } as any,
  newestFiled: '2026-09-30' as string | null, newestFiledAt: '2026-10-30T12:00:00Z' as string | null, barDate: '2026-12-31' as string | null, nextResultDate: '2027-01-22' as string | null,
  levels: { avg50: 100, low: 80, high: 150 } as any, block: null as string | null,
};
const ctx = { price: 110 as number | null, weightPct: 8 as number | null, notedAt: '2026-11-15T00:00:00Z', today: '2027-01-01' };
const say = (f: Partial<typeof base> = {}, c: Partial<typeof ctx> = {}) => holdingStatus({ ...base, ...f }, { ...ctx, ...c });

describe('holdingStatus', () => {
  it('states results, rating and price levels, and has nothing against a holding inside every rule', () => {
    const s = say();
    expect(s.facts.join(' ')).toBe('Results to Sep 2026, filed 30 Oct 2026: sales ₹1,200 cr (₹1,000 cr a year ago), profit ₹130 cr (₹90 cr a year ago). Next results expected 22 Jan 2027. '
      + 'System rating: Buy, 3rd of 900, for 31 Dec 2026. No proven edge. '
      + 'Price is above its 50-day average (₹100.00), 38% above its 52-week low (₹80.00) and 27% below its high (₹150.00).');
    expect(s.against).toEqual([]);
    expect(s.newResultsSinceNote).toBe(false);
  });
  it('words a loss against a loss as amounts, never a growth figure', () => {
    expect(say({ results: { ...base.results, pat: -600, patAgo: -550 } }).facts[0]).toContain('loss ₹600 cr (loss ₹550 cr a year ago)');
  });
  it('does not compare across statement bases', () => {
    expect(say({ results: { ...base.results, revenueAgo: null, patAgo: null } }).facts[0])
      .toContain('sales ₹1,200 cr, profit ₹130 cr; no like-for-like figure from a year ago');
  });
  it('says results are out when the filing is not read yet, and that the note is older', () => {
    const unread = { newestFiled: '2026-12-31', newestFiledAt: '2027-01-20T12:00:00Z' };
    expect(say(unread).facts[0]).toContain('Results to Dec 2026 are out; their figures are not read yet.');
    expect(say(unread).newResultsSinceNote).toBe(true);
    expect(say(unread, { notedAt: '2027-01-21T00:00:00Z' }).newResultsSinceNote).toBe(false); // a filing can stay unread
  });
  it('flags a note written before the latest results', () => {
    expect(say({}, { notedAt: '2026-10-01T00:00:00Z' }).newResultsSinceNote).toBe(true);
  });
  it('lists each rule that stands against adding', () => {
    expect(say({ core: false, rating: null, rank: null, block: 'At price band (lower side)' }, { weightPct: 28.4, today: '2027-01-10' }).against).toEqual([
      'It is 28% of these holdings (cash not counted); our limit for one stock is 10% of all your capital.',
      'It is outside our tradeable list (₹5 cr traded a day, ₹15 a share, not on an exchange watch list).',
      'At price band (lower side).',
      'Results are expected on 22 Jan 2027, and a stop-loss does not protect against a gap.',
    ]);
    expect(say({ rating: 'Hold' }).against).toEqual(['Our system rates it Hold, not Buy.']);
  });
  it('names what could not be checked instead of passing it', () => {
    const s = say({ core: null, rankedFor: null, rating: null, rank: null, results: null, newestFiled: null, newestFiledAt: null, barDate: null, nextResultDate: null, levels: null }, { weightPct: null, price: null });
    expect(s.unchecked).toEqual(['share of holdings', 'results', 'tradeable list and rating', 'price band', 'next results date', 'price levels']);
  });
});

describe('getPortfolioInsights', () => {
  const caller = () => createCallerFactory(portfolioRouter)({ uid: 'u1' } as any);
  const lot = (id: number, symbol: string) => ({ id, symbol, quantity: 10, buyPrice: 100, buyDate: '2026-12-01', sellPrice: null, sellDate: null, notes: 'n', updatedAt: '2026-10-01T00:00:00Z' });
  beforeEach(() => { state.fail = false; });

  it('attaches a fresh status to each open holding and adds up lots of one stock', async () => {
    state.holdings = [lot(1, 'AAA'), lot(2, 'AAA'), lot(3, 'BBB')];
    const { openHoldings } = await caller().getPortfolioInsights();
    expect(openHoldings[0].status!.facts[0]).toContain('sales ₹1,200 cr');
    expect(openHoldings[0].status!.against[0]).toContain('67% of these holdings');
    expect(openHoldings[0].status!.newResultsSinceNote).toBe(true);
  });
  it('leaves the share unknown when one holding has no price', async () => {
    state.holdings = [lot(1, 'AAA'), lot(2, 'NOQ')];
    expect((await caller().getPortfolioInsights()).openHoldings[0].status!.unchecked).toContain('share of holdings');
  });
  it('still returns the holdings when the fact reads fail', async () => {
    state.fail = true; state.holdings = [lot(1, 'AAA')];
    const { openHoldings } = await caller().getPortfolioInsights();
    expect(openHoldings[0].currentValue).toBe(1100);
    expect(openHoldings[0].status!.unchecked).toContain('results');
  });
});
