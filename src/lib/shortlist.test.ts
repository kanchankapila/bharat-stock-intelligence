import { describe, expect, it } from 'vitest';
import { ordinal, plainRating, rankLabel, recordLine, type ShortlistRecord } from './shortlist';

const record = (over: Partial<ShortlistRecord>): ShortlistRecord => ({ since: '2027-01-01', as_of: '2027-01-08', session_no: 5, result: -0.4, own_return: 0.1,
  average_stock: 0.5, random_middle: -0.2, closed: 2, made_money: 1, open: 8, not_bought: 0, status: 'TOO_EARLY', ...over });

describe('Shortlist wording', () => {
  it('writes ranks as people say them', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 112, 946, 1001].map(ordinal)).toEqual(['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '112th', '946th', '1,001st']);
    expect(rankLabel(3, 946)).toBe('3rd of 946');
    expect(rankLabel(null, 946)).toBe('Not ranked');
  });
  it('drops "Strong" from a shown label and nothing else', () => {
    expect(['Strong Buy', 'Strong Sell', 'Buy', 'Hold', null].map(plainRating)).toEqual(['Buy', 'Sell', 'Buy', 'Hold', null]);
  });
  it('never gives the result without the verdict and the random lists', () => {
    expect(recordLine(null)).toMatch(/^No result yet/);
    expect(recordLine(record({}))).toBe('Too early to judge. After 5 sessions it is −0.40% against the average stock, after costs; the middle random list is −0.20%.');
    expect(recordLine(record({ status: 'REMOVE' }))).toMatch(/^Halfway check failed/);
  });
});
