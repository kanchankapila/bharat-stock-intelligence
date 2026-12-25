import { expect, it, vi } from 'vitest';

const fetchSectorPerformance = vi.hoisted(() => vi.fn());
vi.mock('../marketData', async (original) => ({ ...(await original<object>()), fetchSectorPerformance }));

import { marketRouter } from '../routers/market.router';

it('returns the worst sectors as well as the best, with no invented stock count', async () => {
  fetchSectorPerformance.mockImplementation(async (o: any) => ({
    success: 1,
    data: o?.type === 'under'
      ? [{ sector: 'Realty', mcapPerChange: '-2.4' }, { sector: 'Media', mcapPerChange: '0.1' }]
      : [{ sector: 'Pharma', mcapPerChange: '1.2' }, { sector: 'Media', mcapPerChange: '0.1' }, { sector: 'Blank' }],
  }));
  expect(await marketRouter.createCaller({} as any).getSectorPerformance({ section: 'sector' })).toEqual([
    { name: 'Pharma', change: 1.2, stocks: null },
    { name: 'Media', change: 0.1, stocks: null },
    { name: 'Realty', change: -2.4, stocks: null },
  ]);
});
