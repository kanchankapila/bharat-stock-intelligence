import { afterEach, describe, expect, it, vi } from 'vitest';

const dbAll = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbAll }));

import { fetchGlobalMarketData } from '../globalMarketService';

describe('fetchGlobalMarketData', () => {
  afterEach(() => { vi.unstubAllGlobals(); dbAll.mockReset(); });

  it('uses the working Moneycontrol feed and maps its response to the stable contract', async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      json: async () => ({
        success: 1,
        data: [{
          name: 'Nikkei 225', symbol: 'JP;N225', ltp: '64,711.00', chg: '635.58',
          chgper: '0.99', market_state: 'closed', updatedDate: '21 Oct, 2026',
          market_time: '11:30 AM',
        }],
      }),
    }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(fetchGlobalMarketData()).resolves.toEqual([{
      country: 'Japan',
      symbol: 'JP;N225',
      current_price: '64,711.00',
      change_value: '635.58',
      change_per: '0.99',
      market_status: false,
      created_at: '21 Oct, 2026',
      timestamp: '11:30 AM',
    }]);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('api.moneycontrol.com/mcapi/v1/premarket/get-global-marketdata?section=mi'),
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });

  it('falls back to the stored global-index snapshot when the live feed returns an HTTP error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 400, statusText: '' })));
    dbAll.mockResolvedValue([
      { symbol: 'NIKKEI', close: 59670, ret_1d: 0.53, date: '2026-12-10' },
      { symbol: 'NASDAQ', close: 24063.38, ret_1d: 0.16, date: '2026-12-10' },
    ]);

    const rows = await fetchGlobalMarketData();

    expect(rows.map(r => [r.country, r.change_per])).toEqual([['Japan', '0.53'], ['US', '0.16']]);
  });

  it('returns an empty list when both the feed and the stored snapshot are unavailable', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 400, statusText: '' })));
    dbAll.mockRejectedValue(new Error('db down'));
    await expect(fetchGlobalMarketData()).resolves.toEqual([]);
  });
});
