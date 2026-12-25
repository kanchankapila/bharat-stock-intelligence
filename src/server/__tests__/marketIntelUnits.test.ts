import { describe, it, expect, vi } from 'vitest';

const quarter = (growth: string) => [['Revenue', '2,529', '1,036', '144'], ['Net Profit', '517', '4', growth]];
const rapid = (scId: string, growth: string) => ['October 23, 2026', `Co ${scId}`, '', '577.20', '3.06', quarter(growth), scId, 'N', 'C'];
const large = [{ sc_id: 'BE03', sc_comp: 'BSE', dealValue: 282.39, tradedPrice: 424.85, quantity: 100 }];
const all = [{ sc_id: 'MJL', sc_comp: 'M', tradedPer: '2.31', dealValue: '16.06', tradedPrice: 7.07 }];

vi.mock('../mcApiService', () => ({
  mcFetchJson: vi.fn(async (url: string) => {
    if (url.includes('/rapid-results?')) return { data: { list: [rapid('A', '12,825'), rapid('B', '-40'), rapid('C', '')] } };
    if (url.includes('/deals/list?')) return { data: url.includes('dealType=') ? large : all };
    if (url.includes('/deals/insight?')) return { data: { topInvestor: [{ sc_id: 'NF07', symbol: 'NETWORK18', dealValue: 3558.62, deal_price: 22.65 }], topInsider: [{ symbol: '543276', deal_price: 1 }, { symbol: '999999', deal_price: 1 }] } };
    return null;
  }),
}));
vi.mock('../niftytraderService', () => ({ getNiftyTraderHeaders: vi.fn() }));
vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async (sql: string) => sql.includes('scripcode') ? [{ code: '543276', symbol: 'CRAFTSMAN' }] : [{ code: 'BE03', symbol: 'BSE' }]) }));

const { fetchDealsAll, fetchEarningsAll } = await import('../marketIntelService');

describe('MoneyControl result growth', () => {
  it('reads "12,825" as 12,825%, not 12%, and gives nothing for a blank', async () => {
    const [a, b, c] = ((await fetchEarningsAll('2026-12-24')) as any).earningsData.data.list;
    expect(a).toMatchObject({ netProfitGrowth: 12825, resultStatus: 'beat' });
    expect(b).toMatchObject({ netProfitGrowth: -40, resultStatus: 'miss' });
    expect(c.netProfitGrowth).toBeUndefined();
    expect(c.resultStatus).toBeNull();
  });
});

describe('MoneyControl deals', () => {
  it('never reports a price change the vendor did not send, or the share traded as one', async () => {
    const d: any = await fetchDealsAll();
    expect(d.largeDeal.data.list[0]).not.toHaveProperty('pChange');
    expect(d.largeDeal.data.list[0].pctOfCompany).toBeNull();
    expect(d.all.data.list[0].pctOfCompany).toBe(2.31);
  });

  it('turns a BSE scrip code into the NSE symbol, or no symbol', async () => {
    const d: any = await fetchDealsAll();
    expect(d.insiderBuy.data.list.map((x: any) => x.symbol)).toEqual(['CRAFTSMAN', null]);
  });

  it('links to the NSE symbol, never the MoneyControl code', async () => {
    const d: any = await fetchDealsAll();
    expect(d.largeDeal.data.list[0].symbol).toBe('BSE');
    expect(d.investorBuy.data.list[0].symbol).toBe('NETWORK18');
    expect(d.all.data.list[0].symbol).toBeNull();
  });
});
