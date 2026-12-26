import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../niftytraderService', () => ({ getNiftyTraderHeaders: async () => ({}) }));

import { fetchIndexSpot } from '../marketData';

const reply = (resultData: Record<string, unknown>) =>
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ result: 1, resultData }) })));

afterEach(() => vi.unstubAllGlobals());

describe('fetchIndexSpot day range (AF-20261025-26)', () => {
  it('passes the provider day low and high through', async () => {
    reply({ last_trade_price: 25280.4, change_value: 1, change_per: 0.1, high: 25496.25, low: 25253, close: 25295.45 });
    expect(await fetchIndexSpot('NIFTY')).toMatchObject({ value: 25280.4, dayLow: 25253, dayHigh: 25496.25 });
  });

  it('gives null, never 0, when the provider sends no range', async () => {
    reply({ last_trade_price: 25280.4, change_value: 1, change_per: 0.1, high: 0 });
    expect(await fetchIndexSpot('NIFTY')).toMatchObject({ dayLow: null, dayHigh: null });
  });
});
