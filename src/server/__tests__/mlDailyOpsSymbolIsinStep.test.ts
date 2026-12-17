import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');

// AF-20261213-08: the survivorship fill admits a delisted symbol only when nse_symbol_isin says it is an
// equity, and rejects one with no ISIN row. The table was filled by hand, so a name delisted after the last
// run silently dropped out of every breakout_classifier training window.
describe('ml-daily-ops keeps nse_symbol_isin fresh for the classifier that reads it', () => {
  const isin = src.indexOf("runPython('nse_symbol_isin_fetcher.py', ['--recent']");
  const train = src.indexOf("T.run('breakout-classifier-train'");

  it('runs the fetcher in --recent mode', () => {
    expect(isin, 'nse_symbol_isin_fetcher.py --recent is not scheduled in queues.ts').toBeGreaterThan(-1);
  });

  it('runs it before breakout_classifier trains', () => {
    expect(train).toBeGreaterThan(-1);
    expect(isin).toBeGreaterThan(-1);
    expect(isin).toBeLessThan(train);
  });

  it('is non-fatal: a failed refresh is recorded but does not stop the chain', () => {
    const call = src.slice(isin, src.indexOf(';', isin));
    expect(call).toMatch(/\.catch\(e => T\.fail\('nse_symbol_isin'/);
  });
});
