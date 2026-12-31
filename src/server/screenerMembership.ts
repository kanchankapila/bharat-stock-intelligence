import { dbAll, dbTransaction } from './dbAsync';
import { rowGroups, bulkUpsert } from './dbBulk';

export type ScreenerSource = 'et_marketstats' | 'etnow' | 'moneycontrol' | 'trendlyne';

const KEEPS_HISTORY_LOG: ReadonlySet<ScreenerSource> = new Set(['moneycontrol', 'trendlyne']);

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
 */
export async function recordScreenerMembership(source: ScreenerSource, screenerId: string, current: ReadonlySet<string>): Promise<void> {
  const open = new Set(
    (await dbAll<{ symbol: string }>(`SELECT symbol FROM screener_appearances WHERE screener_id = ? AND exited_date IS NULL AND source = ?`,
      [screenerId, source])).map(r => r.symbol).filter(Boolean));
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
