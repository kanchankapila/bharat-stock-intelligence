import { describe, it, expect } from 'vitest';
import { readFileSync } from 'fs';
import { join } from 'path';

// 2026-12-13: ml-ensemble-train was killed at its 90 min budget. A standalone re-run the same day took 77.6 min
// (16:05:55 -> 17:23:29, exit 0), so 90 min left 16% headroom while neighbouring training steps carry ~2x their
// measurement. Pin a floor of 1.5x the measured run so a revert to the old number fails here, not in the Sunday chain.
describe('ml-ensemble-train budget keeps headroom over the measured standalone run', () => {
  const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');
  const MEASURED_MIN = 77.6;

  it('is at least 1.5x the measured 77.6 min', () => {
    const m = src.match(/runPython\('ml_ensemble\.py', \['--train', '--tune', '--score', '--label', 'triple_barrier'\], (\d+) \* 60_000\)/);
    expect(m, 'ml-ensemble-train runPython call not found').not.toBeNull();
    expect(Number(m![1])).toBeGreaterThanOrEqual(MEASURED_MIN * 1.5);
  });
});
