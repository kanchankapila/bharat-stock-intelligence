import { expect, it, vi } from 'vitest';

const isMarketOpen = vi.hoisted(() => vi.fn());
vi.mock('../marketStatusService', async (original) => ({ ...(await original<object>()), isMarketOpen }));

import { indicesRouter } from '../routers/indices.router';

it('getMarketSession reports the exchange status, not the weekday clock', async () => {
  const caller = indicesRouter.createCaller({} as any);
  isMarketOpen.mockResolvedValueOnce(false);
  expect(await caller.getMarketSession()).toEqual({ isOpen: false });
  isMarketOpen.mockResolvedValueOnce(true);
  expect(await caller.getMarketSession()).toEqual({ isOpen: true });
});
