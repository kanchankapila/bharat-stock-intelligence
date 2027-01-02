import { describe, it, expect } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';

// AF-20270101-09: the stock page data of TradeBrains is behind a bot challenge; the call and what only it fills are gone.
describe('TradeBrains stock page data', () => {
  const read = (f: string) => readFileSync(f, 'utf8');

  it('is no longer requested', () => {
    expect(existsSync('src/server/tradebrainsService.ts')).toBe(false);
    expect(read('src/server/routers/stocks.router.ts')).not.toMatch(/tradebrains/i);
  });

  it('has no block left on the stock pages, and growth comes from our stored figures', () => {
    const panel = read('src/components/MCStockInfoPanel.tsx');
    expect(panel).not.toMatch(/tradebrains|\btb\b/i);
    expect(panel).toContain('growthFigures(fundamentals)');
    expect(read('src/components/V1FundamentalInsights.tsx')).not.toMatch(/tradebrains|trade brains/i);
  });
});
