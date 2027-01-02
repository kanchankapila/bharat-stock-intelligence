export const MIN_ROWS_FOR_SHRINK_CHECK = 10;
export const MIN_RETAINED_FRACTION = 0.5;

/** IST trading date a membership row was observed on. */
export function observedSession(now: number = Date.now()): string {
  return new Date(now + 5.5 * 3600_000).toISOString().slice(0, 10);
}

/**
 * True when a scrape looks failed rather than real: nothing came back for a screener that had
 * members, or far fewer than the last download had (count its members, not the stored rows:
 * keepsStoredMembers). The caller must keep the prior rows and skip the delete.
 * Kept rows carry their old observed_session, so intraday scoring (which reads only today's
 * session) ignores them while long-horizon scoring still sees them.
 */
export function looksLikeFailedScrape(existingCount: number, incomingCount: number): boolean {
  if (existingCount <= 0) return false;
  if (incomingCount === 0) return true;
  return existingCount >= MIN_ROWS_FOR_SHRINK_CHECK && incomingCount < existingCount * MIN_RETAINED_FRACTION;
}
