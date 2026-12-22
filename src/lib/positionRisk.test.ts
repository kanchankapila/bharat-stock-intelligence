import { describe, expect, it } from 'vitest';
import { positionRisk } from './positionRisk';

const base = { portfolio: 500_000, riskPct: 2, entry: 1000, stop: 950, target: 1150 };

describe('positionRisk', () => {
  it('sizes from the rupees at risk', () => {
    expect(positionRisk(base)).toEqual({
      shares: 200, cost: 200_000, riskAmount: 10_000, profitAtTarget: 30_000, cappedByCash: false,
    });
  });

  it('uses the real per-share risk below one rupee', () => {
    const r = positionRisk({ ...base, entry: 20, stop: 19.5, target: 22 })!;
    expect(r.shares).toBe(20_000);
    expect(r.riskAmount).toBe(10_000);
  });

  it('never buys more than the cash available, and says so', () => {
    const r = positionRisk({ ...base, stop: 995 })!;
    expect(r).toMatchObject({ shares: 500, cost: 500_000, riskAmount: 2_500, cappedByCash: true });
  });

  it.each([1000, 1050, 0, NaN])('gives no size when the stop (%s) is not a valid stop below the entry', (stop) => {
    expect(positionRisk({ ...base, stop })).toBeNull();
  });
});
