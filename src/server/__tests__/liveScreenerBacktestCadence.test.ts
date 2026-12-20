import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { isFridayChain } from '../jobs/sync.jobs';

// AF-20261220-13: the optimizer (6.6 GB) and its two backtests reread the whole history, 42 minutes a night.
describe('live-screener optimizer and backtests run with the Friday chain only', () => {
  it.each([
    ['2026-12-17T16:30:00Z', false], // Thu 22:00 IST
    ['2026-12-18T16:30:00Z', true],  // Fri 22:00 IST
    ['2026-12-18T19:30:00Z', true],  // Sat 01:00 IST, the same chain past midnight
    ['2026-12-21T16:30:00Z', false], // Mon 22:00 IST
  ])('%s -> %s', (t, want) => expect(isFridayChain(new Date(t))).toBe(want));

  it('all three steps sit inside the guard and the daily resolver does not', () => {
    const src = readFileSync(resolve(__dirname, '../jobs/sync.jobs.ts'), 'utf-8').replace(/\r\n/g, '\n');
    const guarded = src.match(/\n  if \(isFridayChain\(\)\) \{\n([\s\S]*?)\n  \}/)?.[1] ?? '';
    expect(guarded.match(/runPython\('(live_screener_optimizer|backtest_live_screener)\.py'/g)).toHaveLength(3);
    expect(guarded).not.toContain('live_screener_resolver.py');
  });
});
