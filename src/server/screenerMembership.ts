import { dbAll, dbTransaction } from './dbAsync';
import { rowGroups, bulkUpsert } from './dbBulk';
import { looksLikeFailedScrape, MIN_ROWS_FOR_SHRINK_CHECK } from './screenerSyncGuard';

export type ScreenerSource = 'et_marketstats' | 'etnow' | 'moneycontrol' | 'trendlyne';

const KEEPS_HISTORY_LOG: ReadonlySet<ScreenerSource> = new Set(['moneycontrol', 'trendlyne']);

/**
 * Whether a download is too short to trust, so the stored member rows of the list must stay. Call it before
 * recordScreenerMembership.
 *
 * It is compared with the members of the last download, never with the stored rows: rows kept after one short
 * download raised that count, so a list whose members change daily stayed blocked and only grew (AF-20261231-14).
 * recordScreenerMembership closes the leavers of a short download too, so a second one like it is believed.
 */
export async function keepsStoredMembers(source: ScreenerSource, screenerId: string, storedCount: number, incomingCount: number): Promise<boolean> {
  if (storedCount === 0) return false;
  let keep = incomingCount === 0;
  if (!keep) {
    const open = await dbAll(
      `SELECT DISTINCT symbol FROM screener_appearances WHERE screener_id = ? AND exited_date IS NULL AND source = ?`,
      [screenerId, source]);
    keep = looksLikeFailedScrape(open.length, incomingCount);
  }
  if (keep) console.warn(`[${source}] ${screenerId}: ${incomingCount} incoming, ${storedCount} stored: looks like a failed scrape; keeping stored rows`);
  return keep;
}

/**
 * Record which stocks joined and left one vendor list, given everyone the vendor returned this time. The only
 * writer of new episodes and exits, for all four vendors (AF-20261231-06).
 *
 * Every statement names the source: vendors reuse each other's list ids (AF-20261120-06). Both tables are written in
 * one transaction, because the next sync finds members through screener_appearances alone, so a stop between the
 * two left history rows open for good (AF-20261224-62).
 *
 * `current` is what the vendor sent, not what the stock table holds: a short download keeps the stored rows but
 * still records the exits. Whether an empty download gets here is each sync's own rule.
 *
 * An empty download of a MoneyControl list with ten or more members is a vendor fault, so nobody left: on 2026-12-30
 * 82 such lists came back empty and 99% of their stocks were served again the next day, which stored 27,533 false
 * exits and as many false entries (AF-20270102-06). Not so for Trendlyne: its emptied lists return with other stocks.
 */
export async function recordScreenerMembership(source: ScreenerSource, screenerId: string, current: ReadonlySet<string>): Promise<void> {
  const open = new Set(
    (await dbAll<{ symbol: string }>(`SELECT symbol FROM screener_appearances WHERE screener_id = ? AND exited_date IS NULL AND source = ?`,
      [screenerId, source])).map(r => r.symbol).filter(Boolean));
  if (source === 'moneycontrol' && current.size === 0 && open.size >= MIN_ROWS_FOR_SHRINK_CHECK) {
    console.warn(`[MC screener] ${screenerId}: empty download for a list of ${open.size}; no exits recorded`);
    return;
  }
  const entered = [...current].filter(s => !open.has(s));
  const exited = [...open].filter(s => !current.has(s));
  if (entered.length === 0 && exited.length === 0) return;

  // appeared_date is part of the key and date-only; appeared_at is the one instant this sync saw them all.
  const appearedAt = new Date().toISOString();
  const today = appearedAt.slice(0, 10);
  const leavers = exited.map(() => '?').join(',');

  await dbTransaction(async (tx) => {
    await bulkUpsert(tx, entered.map(s => [screenerId, source, s, today, appearedAt]), 5, (n) =>
      `INSERT OR IGNORE INTO screener_appearances (screener_id, source, symbol, appeared_date, appeared_at) VALUES ${rowGroups(n, 5)}`);
    if (exited.length > 0) {
      await tx.run(`UPDATE screener_appearances SET exited_date = ? WHERE screener_id = ? AND symbol IN (${leavers}) AND exited_date IS NULL AND source = ?`,
        [today, screenerId, ...exited, source]);
    }
    if (!KEEPS_HISTORY_LOG.has(source)) return;
    await bulkUpsert(tx, entered.map(s => [s, screenerId, today, source]), 4, (n) =>
      `INSERT OR IGNORE INTO screener_history_log (symbol, screener_id, entry_date, source) VALUES ${rowGroups(n, 4)}`);
    if (exited.length > 0) {
      await tx.run(`UPDATE screener_history_log SET exit_date = ? WHERE screener_id = ? AND symbol IN (${leavers}) AND exit_date IS NULL AND source = ?`,
        [today, screenerId, ...exited, source]);
    }
  });
}
