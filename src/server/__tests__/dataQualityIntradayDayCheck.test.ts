import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

// AF-20261224-92: the 15-minute bars went unchecked against the exchange for months while freshness stayed green.
describe('intraday-day-check', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'intraday-day-check')!;
  const at = (traded: number, verified: number, bad: number) =>
    check.evaluate({ traded, verified, bad, day: '2026-12-23' }, new Date());

  it('fails when the nightly step has not checked a session', () => {
    const r = at(4765, 3812, 0);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('953 unchecked');
  });

  it('warns on a few bad names and passes when nearly all are verified', () => {
    expect(at(4765, 4700, 65).status).toBe('warn');
    expect(at(4765, 4760, 5).status).toBe('pass');
  });

  it('does not read an empty exchange file as healthy', () => {
    expect(at(0, 0, 0).status).toBe('fail');
  });
});
