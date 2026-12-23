import { isNseMarketOpen } from '../../lib/timeFormat';

export type Freshness = 'fresh' | 'stale' | 'error' | 'unknown';

const istDate = (d: Date) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(d);

/**
 * A nightly product (the ranker) is judged by sessions missed, not minutes: weekdays strictly
 * between its date and today (IST). 0 = current, 1 = missed one session, 2+ = broken.
 * ponytail: weekends only, no NSE holiday calendar, so the day after a holiday reads one session behind.
 */
export function rankerFreshness(value: string | null | undefined, now: Date = new Date()): { state: Freshness; behind: number | null } {
  const d = value ? String(value).slice(0, 10) : '';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return { state: 'unknown', behind: null };
  const today = istDate(now);
  let behind = 0;
  const c = new Date(`${d}T00:00:00Z`);
  for (c.setUTCDate(c.getUTCDate() + 1); c.toISOString().slice(0, 10) < today; c.setUTCDate(c.getUTCDate() + 1)) {
    const dow = c.getUTCDay();
    if (dow !== 0 && dow !== 6) behind++;
  }
  return { state: behind === 0 ? 'fresh' : behind === 1 ? 'stale' : 'error', behind };
}

/** Live prices: age matters only while the cash session is open; a closed market's last print is current. */
export function livePriceFreshness(asOf: string | null | undefined, marketOpen: boolean | null | undefined, now: Date = new Date()): Freshness {
  const t = asOf ? new Date(asOf).getTime() : NaN;
  if (!Number.isFinite(t)) return 'unknown';
  if (!(marketOpen ?? isNseMarketOpen(now))) return 'fresh';
  const min = (now.getTime() - t) / 60_000;
  return min <= 5 ? 'fresh' : min <= 30 ? 'stale' : 'error';
}
