import { describe, it, expect } from 'vitest';
import { readFileSync } from 'fs';
import { join } from 'path';

// AF-20261212-07: names the weekly master sync admits ACTIVE had no bar for the latest session until the
// next evening's reconcile, so ohlcv-bhavcopy-coverage (critical) read warn for them.
describe('nse-sync reconciles newly admitted names', () => {
  const src = readFileSync(join(__dirname, '..', 'jobs', 'sync.jobs.ts'), 'utf8');
  const body = src.slice(src.indexOf('async function processNSESync'));

  it('runs a fill-only bhavcopy reconcile right after the equity master step', () => {
    const master = body.indexOf("'nse-equity-master'");
    const rec = body.indexOf("'reconcile-newly-admitted'");
    expect(master).toBeGreaterThan(-1);
    expect(rec).toBeGreaterThan(master);
    const stepLine = body.slice(rec, body.indexOf('\n', rec));
    expect(stepLine).toContain("'reconcile_stock_ohlcv_from_bhavcopy.py'");
    expect(stepLine).toContain("'--overwrite=false'");
  });
});
