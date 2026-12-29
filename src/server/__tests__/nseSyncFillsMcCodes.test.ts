import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';

// AF-20261130-04: nothing ever gave a newly admitted stock a MoneyControl code.
describe('weekly NSE sync fills missing MoneyControl codes', () => {
  const src = readFileSync('src/server/jobs/sync.jobs.ts', 'utf8');
  const step = src.indexOf("runPython('../../scripts/sync_mc_scid_map.py', ['--nse-only']");

  it('runs the backfill after the stock-list sync, which writes NULL over empty codes', () => {
    expect(step).toBeGreaterThan(src.indexOf("T.runQuiet('stock-mapping-sync'"));
  });

  it('runs it as a tracked step, so a failure degrades the job', () => {
    expect(src.slice(step - 80, step)).toContain("T.run('mc-code-backfill'");
  });

  // AF-20261228-24: ET, Tickertape and MarketsMojo codes came only from hand-filled lists.
  it('looks up the other vendor codes after the list sync and before the mapping audit', () => {
    const vendor = src.indexOf("T.run('vendor-code-backfill', () => runPython('../../scripts/fill_vendor_codes.py'");
    expect(vendor).toBeGreaterThan(src.indexOf("T.runQuiet('stock-mapping-sync'"));
    expect(vendor).toBeLessThan(src.indexOf("T.run('ticker-mapping-audit'"));
  });
});
