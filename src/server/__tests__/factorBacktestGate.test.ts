import { describe, expect, it } from 'vitest';
import { withFactorBacktestSlot } from '../factorBacktestGate';

describe('withFactorBacktestSlot', () => {
  it('serializes factor-backtest callers', async () => {
    let active = 0;
    let peak = 0;
    const run = () => withFactorBacktestSlot(async () => {
      active += 1;
      peak = Math.max(peak, active);
      await new Promise(resolve => setTimeout(resolve, 5));
      active -= 1;
    });

    await Promise.all([run(), run(), run()]);
    expect(peak).toBe(1);
  });

  it('releases the slot after a failed run', async () => {
    await expect(withFactorBacktestSlot(async () => {
      throw new Error('test failure');
    })).rejects.toThrow('test failure');

    await expect(withFactorBacktestSlot(async () => 'completed')).resolves.toBe('completed');
  });
});
