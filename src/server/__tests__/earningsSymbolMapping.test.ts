import { describe, it, expect, vi } from 'vitest';

// AF-20261130-04: MoneyControl's code went out as `symbol`. Of 3,001 codes in the shocker feed,
// 25 are some other company's NSE symbol (BEL is BLS E-Services, BSE is Reliance Infra).
const quarter = [['Revenue', '10', '9', '11'], ['Net Profit', '2', '1', '100']];
const rapid = (scId: string) => ['30/07/26', `Co ${scId}`, '', '1,234.50', '1.0', quarter, scId, 'N', 'S'];
const feeds: Record<string, unknown> = {
  'price-shockers': { data: { list: [
    ['BEL', 'N', 'BLS E-Services', '30/07/26', '1,234.50', '-2.00', '1,773.51', '', ''],
    ['BSE', 'N', 'Reliance Infra', '30/07/26', '10.00', '1.00', '', '', ''],
  ] } },
  'rapid-results': { data: { list: [rapid('AAA'), rapid('BBB')] } },
  'actual-estimate': { data: { list: [['BEL', 'BLS E-Services', '', '10', '1', '', '', 'x', '', [['EPS', '2', '1']]]] } },
  'get-earnings-data': { data: { list: [{ scId: 'BEL', stockName: 'BLS E-Services', date: '2026-11-30' }] } },
};

vi.mock('../mcApiService', () => ({
  mcFetchJson: vi.fn(async (url: string) => {
    const key = Object.keys(feeds).find(k => url.includes(`/${k}?`));
    return key ? feeds[key] : null;
  }),
}));
vi.mock('../niftytraderService', () => ({ getNiftyTraderHeaders: vi.fn() }));
vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => [{ mcsymbol: 'BEL', symbol: 'BLSE' }]) }));

import { fetchEarningsAll } from '../marketIntelService';

describe('earnings feeds carry the NSE symbol, never the MoneyControl code', () => {
  it('maps a known code and leaves an unknown one without a symbol', async () => {
    const out: any = await fetchEarningsAll('2026-11-30');
    const [bel, bse] = out.priceShockers.data.list;
    expect(bel).toMatchObject({ symbol: 'BLSE', scId: 'BEL' });
    expect(bse.symbol).toBeNull();
    expect(out.actualEstimate.data.list[0]).toMatchObject({ symbol: 'BLSE', scId: 'BEL' });
    expect(out.rapidBP.data.list[0]).toMatchObject({ symbol: 'BLSE', scId: 'BEL' });
    expect(out.calendar.data.resultCalendar[0]).toMatchObject({ symbol: 'BLSE', scId: 'BEL' });
  });

  it('keeps every unmapped result row instead of merging them under one empty symbol', async () => {
    const out: any = await fetchEarningsAll('2026-11-30');
    expect(out.earningsData.data.list.map((r: any) => r.scId)).toEqual(['AAA', 'BBB']);
    expect(out.earningsData.data.list[0].ltp).toBe(1234.5);
  });

  it('gives the desk page its change, price and since-result fields as numbers', async () => {
    const out: any = await fetchEarningsAll('2026-11-30');
    const [bel, bse] = out.priceShockers.data.list;
    expect(bel).toMatchObject({ changePercent: -2, currentPrice: 1234.5, gainSinceResult: 1773.51 });
    // undefined, not null: the page's Number(null) would print 0.
    expect(bse.gainSinceResult).toBeUndefined();
  });
});
