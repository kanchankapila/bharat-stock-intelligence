import { num } from './format';

type Quote = { price?: unknown; changePct?: unknown } | null | undefined;
type Stored = { livePrice?: unknown; cmp?: unknown; changePercent?: unknown; change_pct?: unknown } | null | undefined;

/** The live quote with its own change; without one, the price of the last scoring run, named as such. */
export function headlinePrice(quote: Quote, stored: Stored) {
  const live = num(quote?.price);
  if (live) return { label: 'LTP', price: live, change: num(quote?.changePct) };
  return {
    label: 'Last stored close',
    price: num(stored?.livePrice) ?? num(stored?.cmp),
    change: num(stored?.changePercent) ?? num(stored?.change_pct),
  };
}
