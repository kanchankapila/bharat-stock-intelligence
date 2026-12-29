import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => []), dbRun: vi.fn(), dbGet: vi.fn() }));
const { fetchMcEarningsForecast } = await import('../mcApiService');

const year = new Date().getFullYear();
const answer = (date: string | null, actual = '1') => (date ? { success: 1, data: { eps: [{ date, actual }] } } : null);
function vendor(c: unknown, s: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const basis = url.slice(-1); asked.push(basis);
    const body = basis === 'C' ? c : s;
    return body ? new Response(JSON.stringify(body), { headers: { 'content-type': 'application/json' } }) : new Response(null, { status: 204 });
  }));
  return asked;
}
afterEach(() => vi.unstubAllGlobals());

// MoneyControl: financialType C = consolidated, S = standalone (AF-20261229-17).
describe('MoneyControl estimates basis', () => {
  it('uses consolidated figures alone when they are current', async () => {
    const asked = vendor(answer(`Mar ${year + 1}`), answer(`Mar ${year + 1}`, '2'));
    expect((await fetchMcEarningsForecast('RI') as any).eps[0].actual).toBe('1');
    expect(asked).toEqual(['C']);
  });
  it('uses standalone figures when there are no consolidated ones, or they stopped years ago', async () => {
    vendor(answer(null), answer(`Mar ${year + 1}`, '2'));
    expect((await fetchMcEarningsForecast('HDF01') as any).eps[0].actual).toBe('2');
    vendor(answer('Mar 2021'), answer(`Mar ${year + 1}`, '2'));
    expect((await fetchMcEarningsForecast('SBI') as any).eps[0].actual).toBe('2');
  });
  it('keeps old consolidated figures when there is nothing newer', async () => {
    vendor(answer('Mar 2021'), answer(null));
    expect((await fetchMcEarningsForecast('X') as any).eps[0].actual).toBe('1');
  });
});
