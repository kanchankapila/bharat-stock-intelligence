import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const dbAll = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbAll, dbGet: vi.fn(), dbRun: vi.fn(), dbTransaction: vi.fn() }));
vi.mock('../niftytraderService', () => ({ getNiftyTraderHeaders: async () => ({}) }));

import { fetchLiveMarketScreener } from '../marketIntelService';

const payload = { result: 1, resultData: [{ symbol_name: 'SPLT', change_per: -94 }, { symbol_name: 'OK', change_per: -2 }] };
const names = async () => (await fetchLiveMarketScreener({ todayGapDown: true })).resultData.map((r: any) => r.symbol_name);

describe('live market screener on a split or bonus ex-date (AF-20261223-33)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(payload))));
    dbAll.mockReset();
    // Friday 2027-01-08
    dbAll.mockImplementation(async (_sql: string, params: string[]) =>
      params.includes('2027-01-08') ? [{ symbol: 'SPLT', action_type: 'split', event_date: '2027-01-08' }] : []);
  });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it.each([
    ['during the ex-date session', '2027-01-08T05:00:00Z'],
    ['on the Saturday after, which still shows Friday', '2027-01-09T06:00:00Z'],
    ['on Monday before the open', '2027-01-11T02:00:00Z'],
  ])('leaves the stock out %s', async (_label, now) => {
    vi.setSystemTime(new Date(now));
    expect(await names()).toEqual(['OK']);
  });

  it('keeps it in the next session', async () => {
    vi.setSystemTime(new Date('2027-01-11T05:00:00Z'));
    expect(await names()).toEqual(['SPLT', 'OK']);
  });

  it('shows the full list when the ex-date lookup fails', async () => {
    vi.setSystemTime(new Date('2027-01-08T05:00:00Z'));
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    dbAll.mockRejectedValue(new Error('db down'));
    expect(await names()).toEqual(['SPLT', 'OK']);
  });
});
