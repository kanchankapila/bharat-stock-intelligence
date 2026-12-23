import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

// AF-20261206-01: the scan summed FII/DII sessions up to AND INCLUDING the signal date, while the grid
// writer (_flow_nets) and feature_engineering use only earlier sessions. One market-wide figure then
// held two values on the same date, depending on which writer made the row.
const SRC = readFileSync(join(__dirname, '..', 'technicalSignalsService.ts'), 'utf8');
const helper = SRC.slice(SRC.indexOf('async function getFiiDiiRolling'), SRC.indexOf('dii_3d_net:  dii3'));
const windows = helper.match(/FROM fii_dii_flow WHERE date\s*(<=|<)\s*\?/g) ?? [];

describe('scan FII/DII window', () => {
  it('uses only sessions before the signal date, like the other two writers', () => {
    expect(windows).toHaveLength(2);
    for (const w of windows) expect(w).toMatch(/date\s*<\s*\?/);
  });
});
