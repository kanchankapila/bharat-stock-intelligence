import { expect, it } from 'vitest';
import { indexLevel } from './TradeDecisionCockpit';

// getAllIndices (MoneyControl) sends value/changePer as text with commas, and names the bank
// index "NIFTY BANK"; the cockpit read lastPrice/pChange and matched /bank.?nifty/, so all three
// index tiles showed a dash on 2026-12-25 while the ticker above them had the levels.
const payload = { data: { indiceList: [{ name: 'Key Indices', list: [
  { name: 'NIFTY 50', value: '25,280.40', change: '-245.60', changePer: '-0.96' },
  { name: 'NIFTY BANK', value: '62,977.10', change: '-13.40', changePer: '-0.02' },
] }, { name: 'Other', list: [{ name: 'SENSEX', value: '82,179.20', changePer: '-0.95' }] }] } };

it('reads each index level and change from the MoneyControl payload', () => {
  expect(indexLevel(payload, 'NIFTY 50')).toEqual({ v: 25280.4, pct: -0.96 });
  expect(indexLevel(payload, 'NIFTY BANK')).toEqual({ v: 62977.1, pct: -0.02 });
  expect(indexLevel(payload, 'SENSEX')).toEqual({ v: 82179.2, pct: -0.95 });
});

it('reports a missing index or an unparseable value as absent, never zero', () => {
  expect(indexLevel(payload, 'NIFTY IT')).toEqual({ v: null, pct: null });
  expect(indexLevel({ data: { indiceList: [{ list: [{ name: 'SENSEX', value: '-', changePer: '' }] }] } }, 'SENSEX'))
    .toEqual({ v: null, pct: null });
  expect(indexLevel(undefined, 'SENSEX')).toEqual({ v: null, pct: null });
});
