import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { scoreSignals } from '../technicalSignalsService';

// AF-20261221-14: the scan read signal_type_weights rows filed under sector 'Unknown', a group of 3 stocks by
// 2026-12-22, and applied those frozen weights to every stock's published technical score.
describe('technical score carries no learned pattern weight', () => {
  it('ignores a learned weight even when one is passed', () => {
    const score = scoreSignals as (...args: unknown[]) => number;
    const setup = [{ type: 'GOLDEN_CROSS', strength: 'HIGH', detail: '' }];
    expect(score(setup, new Map(), 'BULL', null, 0, new Map([['GOLDEN_CROSS', 0.3]]))).toBe(5);
  });

  it('never queries signal_type_weights', () => {
    const src = readFileSync(fileURLToPath(new URL('../technicalSignalsService.ts', import.meta.url)), 'utf8');
    expect(src).not.toMatch(/FROM\s+signal_type_weights/);
  });
});
