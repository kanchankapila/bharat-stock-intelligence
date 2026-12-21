import { describe, it, expect } from 'vitest';
import { readFileSync } from 'fs';
import { join } from 'path';
import { isBseListing } from '../etMarketstats';

// AF-20261209-20: ET lists BSE rows (exchange id 47) whose symbols are not NSE tickers.
describe('ET Marketstats BSE rows', () => {
  it('recognises exchange id 47 as BSE and 50 as NSE', () => {
    expect(isBseListing({ assetExchangeId: '47' })).toBe(true);
    expect(isBseListing({ assetExchangeId: 47 })).toBe(true);
    expect(isBseListing({ assetExchangeId: '50' })).toBe(false);
    expect(isBseListing({})).toBe(false);
  });

  it('the sync skips BSE rows in both loops (membership set and stored rows)', () => {
    const src = readFileSync(join(__dirname, '..', 'etMarketstatsSync.ts'), 'utf8');
    expect(src.match(/isBseListing\(record\)/g)?.length).toBe(2);
  });

  it('a re-listed row takes the NSE exchange id, then leftover BSE rows are deleted', () => {
    const src = readFileSync(join(__dirname, '..', 'etMarketstatsSync.ts'), 'utf8');
    expect(src).toMatch(/exchange_id = excluded\.exchange_id/);
    expect(src).toMatch(/DELETE FROM et_marketstats_screener_stocks WHERE exchange_id = '47'/);
  });
});
