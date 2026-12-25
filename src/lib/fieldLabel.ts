const EXACT: Record<string, string> = {
  t0_deliveryPercentage: 'Delivery %', t0_20avgVolume: '20-day average volume', t0_date: 'Date', _52week_range: '52-week range',
  market_cap: 'Market cap (₹ cr)', stock_pe: 'P/E', gap_up_down: 'Opening gap', engul_fing_bullish: 'Bullish engulfing', engul_fing_bearish: 'Bearish engulfing',
};
const ACRONYM = /^(?:rsi|macd|cci|mfi|atr|bb|sma|ema|nr\d|roe|pe|pb|vwap|adx|eps|obv|orb)$/i;

/** A NiftyTrader field or filter name ("_20_day_sma_above", "t0_50sma") in words a person can read. */
export function fieldLabel(key: string): string {
  if (EXACT[key]) return EXACT[key];
  const words = key
    .replace(/^t0_/, '')
    .replace(/([a-z])([A-Z])/g, '$1_$2')
    .replace(/(\d)(sma|ema)\b/gi, '$1-day_$2')
    .replace(/\b(sma|ema)(\d+)/gi, '$2-day_$1')
    .replace(/_(sma|ema)(\d+)/gi, '_$2-day_$1')
    .replace(/(\d+)_day_/g, '$1-day_')
    .split('_').filter(Boolean)
    .map(w => (ACRONYM.test(w) ? w.toUpperCase() : w.toLowerCase()));
  const text = words.join(' ').replace(/\binc\b/, 'rising').replace(/\bdec\b/, 'falling');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function fieldValue(value: unknown): string {
  if (typeof value === 'number') return value.toLocaleString('en-IN', { maximumFractionDigits: 2 });
  const text = String(value);
  if (/^\d{4}-\d{2}-\d{2}T/.test(text)) return new Date(text.slice(0, 10)).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  return text === '-' ? '—' : text.replace(' ~ ', ' to ');
}
