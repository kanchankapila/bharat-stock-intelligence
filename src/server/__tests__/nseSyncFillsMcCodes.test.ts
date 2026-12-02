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
});
