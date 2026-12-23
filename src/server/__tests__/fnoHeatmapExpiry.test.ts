import { afterEach, describe, expect, it, vi } from 'vitest';

// nt_fno_expiry's next stock expiry; NIFTY's weekly one (2026-12-22) is the wrong contract for a stock heatmap.
vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => [{ expiry: '2026-12-29' }]) }));
vi.mock('../stockMapping', () => ({ getStockMapping: vi.fn() }));
vi.mock('../optionChainService', () => ({ fetchOptionChain: vi.fn() }));

import { getTrendlyneFnoHeatmap } from '../fnoService';

afterEach(() => vi.unstubAllGlobals());

describe('F&O heatmap asks Trendlyne for the stock (monthly) expiry', () => {
  it('requests 29-Dec-2026, not the NIFTY weekly 22-Dec-2026 that returns an empty series', async () => {
    const urls: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      urls.push(String(url));
      if (String(url).includes('niftytrader')) {
        return { ok: true, json: async () => ({ resultData: [{ symbol_name: 'NIFTY', expiry_date: '2026-12-22T00:00:00' }] }) };
      }
      return { ok: true, json: async () => ({ all: { series: [{ code: 'LAURUSLABS' }] } }) };
    }));
    const out = await getTrendlyneFnoHeatmap();
    const tl = urls.find(u => u.includes('trendlyne.com'));
    expect(tl).toContain('/heatmap/29-dec-2026-near/');
    expect(out.data).toHaveLength(1);
  });
});
