import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => []), dbRun: vi.fn(), dbGet: vi.fn() }));
const { fetchMcEarningsForecast, fetchMcHitsMisses } = await import('../mcApiService');

const done = (date: string, actual: string) => ({ date, actual });
const coming = { date: 'Mar 2028', actual: '' };
const answer = (eps: unknown[], extra = {}) => ({ success: 1, data: { eps, ...extra } });
function vendor(c: unknown, s: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url.slice(-1));
    const body = url.endsWith('C') ? c : s;
    return body ? new Response(JSON.stringify(body), { headers: { 'content-type': 'application/json' } }) : new Response(null, { status: 204 });
  }));
  return asked;
}
afterEach(() => vi.unstubAllGlobals());

// MoneyControl: financialType C = consolidated, S = standalone (AF-20261229-17). Shapes as answered on 2026-12-29.
describe('MoneyControl estimates basis', () => {
  it('uses consolidated figures when both are current', async () => {
    vendor(answer([coming, done('Mar 2026', '60')]), answer([coming, done('Mar 2026', '32')]));
    expect(await fetchMcEarningsForecast('RI')).toMatchObject({ basis: 'C', eps: [coming, done('Mar 2026', '60')] });
  });
  it('uses standalone when consolidated has a profit forecast but no EPS (HDFC Bank)', async () => {
    vendor(answer([], { netProfit: [{ date: 'Mar 2028', avg: '92526', actual: '' }] }), answer([coming, done('Mar 2026', '48')]));
    expect(await fetchMcEarningsForecast('HDF01')).toMatchObject({ basis: 'S', eps: [coming, done('Mar 2026', '48')] });
  });
  it('goes by the newest completed year, not by a forecast year (SBI)', async () => {
    vendor(answer([coming, done('Mar 2024', '75')]), answer([coming, done('Mar 2026', '90')]));
    expect((await fetchMcEarningsForecast('SBI'))?.basis).toBe('S');
  });
  it('names the only basis there is, and gives nothing when there is none', async () => {
    vendor(null, answer([coming]));
    expect((await fetchMcEarningsForecast('X'))?.basis).toBe('S');
    vendor(null, null);
    expect(await fetchMcEarningsForecast('Y')).toBeNull();
  });
  it('asks for the other estimates on the basis it is given', async () => {
    const asked = vendor(answer([]), answer([]));
    await fetchMcHitsMisses('HDF01', 'HDFCBANK', 'S');
    expect(asked).toEqual(['S']);
  });
});
