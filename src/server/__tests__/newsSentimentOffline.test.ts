import { describe, it, expect, vi, afterEach } from 'vitest';

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => undefined), dbAll: vi.fn(async () => []), dbRun: vi.fn(async () => {}),
  dbTransaction: vi.fn(async () => {}),
}));
vi.mock('../pythonRunner', () => ({ runPython: vi.fn(async () => ({ stdout: '[]', stderr: '' })) }));

const { runNewsSentimentCycle } = await import('../newsSentimentService');

// AF-20261228-02: with no internet from 03:46 to 07:50 on 2026-12-28, sixteen cycles collected nothing and were
// recorded as successes, because each feed turns its own error into an empty list.
describe('news cycle with no connection', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('fails when no source returned anything', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('fetch failed'); }));
    await expect(runNewsSentimentCycle()).rejects.toThrow(/no news source/i);
  });
});
