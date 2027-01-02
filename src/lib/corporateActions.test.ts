import { expect, it } from 'vitest';
import { actionTerms } from './corporateActions';

it('says what each holder gets', () => {
  expect(actionTerms({ amount: 2.5 })).toBe('₹2.50');
  expect(actionTerms({ nse_ratio: 5, ratio: null })).toBe('1 share becomes 5');
  expect(actionTerms({ ratio: 0.1 })).toBe('10 shares become 1');
  expect(actionTerms({ amount: null, ratio: null, nse_ratio: null })).toBe('—');
});
