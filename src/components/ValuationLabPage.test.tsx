import { describe, expect, it } from 'vitest';
import { buildScreenerPayload, RESULT_COLUMNS } from './ValuationLabPage';

// Regression test for the Valuation Lab rule builder (#9): runScreener zod-validates criterion
// ids against SCREENER_CRITERIA_COLUMNS, so the payload MUST carry the whitelisted column id
// (rule.column), never the human-readable label (rule.label) -- a label would be rejected
// outright, and the UI shows both strings side by side, which is exactly how the wrong field
// could get wired in unnoticed.
type TestRule = {
  rowKey: string;
  column: string;
  label: string;
  operator: 'gt' | 'lt' | 'eq' | 'gte' | 'lte';
  value: string;
};

const rule = (over: Partial<TestRule>): TestRule => ({
  rowKey: 'k',
  column: 'trailing_pe',
  label: 'Trailing P/E',
  operator: 'lt',
  value: '25',
  ...over,
});

describe('buildScreenerPayload', () => {
  it('sends the column id, never the human label', () => {
    const [payload] = buildScreenerPayload([rule({})]);
    expect(payload.id).toBe('trailing_pe');
    expect(payload.id).not.toBe('Trailing P/E');
  });
  it('coerces the string threshold into a number', () => {
    expect(buildScreenerPayload([rule({ value: '12.75' })])[0].value).toBe(12.75);
    expect(buildScreenerPayload([rule({ value: '25' })])[0].value).toBe(25);
  });
  it('passes each supported operator through unchanged', () => {
    const ops = ['gt', 'lt', 'eq', 'gte', 'lte'] as const;
    const payloads = buildScreenerPayload(ops.map(operator => rule({ operator })));
    expect(payloads.map(p => p.operator)).toEqual(['gt', 'lt', 'eq', 'gte', 'lte']);
  });
  it('preserves rule order and maps one payload entry per rule', () => {
    const rules = [
      rule({ rowKey: '1', column: 'trailing_pe', label: 'Trailing P/E' }),
      rule({ rowKey: '2', column: 'debt_to_equity', label: 'D/E' }),
      rule({ rowKey: '3', column: 'return_on_equity', label: 'ROE' }),
    ];
    const payloads = buildScreenerPayload(rules);
    expect(payloads).toHaveLength(3);
    expect(payloads.map(p => p.id)).toEqual(['trailing_pe', 'debt_to_equity', 'return_on_equity']);
  });
  it('sends a D/E ratio in the unit the table stores, a percent', () => {
    expect(buildScreenerPayload([rule({ column: 'debt_to_equity', value: '1.5' })])[0].value).toBe(150);
    expect(buildScreenerPayload([rule({ column: 'trailing_pe', value: '1.5' })])[0].value).toBe(1.5);
  });
  // quant_scores.return_on_equity is a fraction (TCS 0.456); '15' meant 15% and matched nothing.
  it('sends an ROE percent in the unit the table stores, a fraction', () => {
    expect(buildScreenerPayload([rule({ column: 'return_on_equity', value: '15' })])[0].value).toBeCloseTo(0.15);
  });
});

describe('RESULT_COLUMNS', () => {
  it('shows ROE as a percent of the stored fraction', () => {
    const roe = RESULT_COLUMNS.find(c => c.key === 'return_on_equity')!;
    expect(roe.render!({ return_on_equity: 0.12880999 })).toBe('12.88%');
  });
});

describe('score column names', () => {
  // Each name says what the number is made of: valuation_score is P/E plus ROE, debt and sales growth;
  // rank_quality is price behaviour only; piotroski_f_score is our own checklist, not the F-score.
  it('names the three scores by what they measure', () => {
    const label = Object.fromEntries(RESULT_COLUMNS.map(c => [c.key, c.label]));
    expect([label.valuation_score, label.rank_quality, label.piotroski_f_score])
      .toEqual(['Business & P/E', 'Price record', 'Checklist (of 8)']);
  });
});
