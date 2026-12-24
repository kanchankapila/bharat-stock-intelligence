import { describe, expect, it } from 'vitest';
import { fieldLabel, fieldValue } from './fieldLabel';

describe('fieldLabel', () => {
  it.each([
    ['t0_deliveryPercentage', 'Delivery %'],
    ['t0_5ema', '5-day EMA'],
    ['t0_rsi', 'RSI'],
    ['_200_day_sma_above', '200-day SMA above'],
    ['ema5_sma20_cross_below', '5-day EMA 20-day SMA cross below'],
    ['new_50_days_high_above', 'New 50 days high above'],
    ['atr_inc_3', 'ATR rising 3'],
    ['todayNR7', 'Today NR7'],
    ['higherHighHigherLow', 'Higher high higher low'],
  ])('%s reads as "%s"', (key, label) => expect(fieldLabel(key)).toBe(label));
});

describe('fieldValue', () => {
  it('shows a stored midnight timestamp as its calendar day', () => {
    expect(fieldValue('2026-12-24T00:00:00')).toBe('24 Dec 2026');
  });
  it('keeps zero as zero and a vendor dash as a dash', () => {
    expect(fieldValue(0)).toBe('0');
    expect(fieldValue('-')).toBe('—');
  });
});
