import { dbGet, dbAll, dbRun, dbTransaction } from './dbAsync';
import { fetchETnowScreener } from './etnow';
import { getSymbolFromMcsymbol } from './stockMapping';
import { rowGroups, bulkUpsert } from './dbBulk';
import { delay } from './lib/async';
import { looksLikeFailedScrape, observedSession } from './screenerSyncGuard';
import { recordScreenerMembership } from './screenerMembership';

export async function getETnowStockCount(): Promise<number> {
  try {
    return ((await dbGet<{ n: number }>('SELECT COUNT(*) as n FROM etnow_screener_stocks')) as { n: number }).n;
  } catch {
    return 0;
  }
}

/**
 * Sync ETNow screeners data and populate etnow_screener_stocks table.
 * Fetches stocks for each ETNow screener and inserts them into the DB.
 * Follows the pattern from moneycontrolScreener.ts and trendlyneScreener.ts.
 */
export async function syncETnowScreeners(timeframeFilter?: 'intraday' | 'long_term'): Promise<void> {
  console.log(`🔄 Starting ETNow screener synchronization (filter: ${timeframeFilter || 'all'})...`);

  let screeners = await dbAll<{ screener_id: string; screener_name: string; query_condition: string | null }>(`
    SELECT screener_id, screener_name, query_condition FROM etnow_screeners
  `);

  if (screeners.length === 0) {
    console.log('[SYNC] etnow_screeners is empty — seeding definitions with initEtnowScreeners()...');
    const { initEtnowScreeners } = await import('./etnow');
    await initEtnowScreeners();
    screeners = await dbAll<{ screener_id: string; screener_name: string; query_condition: string | null }>(`
      SELECT screener_id, screener_name, query_condition FROM etnow_screeners
    `);
  }

  if (timeframeFilter) {
    const { isIntradayScreener } = await import('./trendlyneScreener');
    screeners = screeners.filter(s => {
      const isIntraday = isIntradayScreener(s.screener_name);
      return timeframeFilter === 'intraday' ? isIntraday : !isIntraday;
    });
  }

  if (screeners.length === 0) {
    console.warn('⚠️  No ETNow screeners found in database even after seeding.');
    return;
  }

  console.log(`📊 Fetching data for ${screeners.length} ETNow screeners...`);

  const STOCK_COLS = 6;
  const buildStockUpsertSql = (n: number) => `
    INSERT INTO etnow_screener_stocks (screener_id, symbol, stock_name, first_seen, last_seen, observed_session)
    VALUES ${rowGroups(n, STOCK_COLS)}
    ON CONFLICT(screener_id, symbol) DO UPDATE SET
      stock_name = excluded.stock_name,
      last_seen  = excluded.last_seen,
      observed_session = excluded.observed_session
  `;

  for (const screener of screeners) {
    try {
      console.log(`  📍 Fetching: ${screener.screener_name} (ID: ${screener.screener_id})`);

      // Parse the stored query_condition (double-encoded JSON) to extract the actual filter string
      let queryCondition = '';
      if (screener.query_condition) {
        try {
          const outer = JSON.parse(screener.query_condition);
          const inner = typeof outer === 'string' ? JSON.parse(outer) : outer;
          queryCondition = inner?.queryCondition ?? '';
        } catch { /* fall back to empty string */ }
      }

      // Fetch screener data from ETNow API
      const response = await fetchETnowScreener(screener.screener_id, queryCondition);
      
      // Handle actual API response format: { dataList, message, statusCode, unixDateTime }
      const records = response.dataList || 
                      response.searchResult?.searchData?.records || 
                      response.data?.records ||
                      [];

      if (records.length === 0) {
        console.warn(`    ⚠️  No records returned for ${screener.screener_name}`);
        continue;
      }

      console.log(`    ✅ Fetched ${records.length} records`);

      // Upsert stocks, remove exits
      const today = new Date().toISOString().slice(0, 10);
      const currentSymbols = new Set<string>();
      const incomingSymbols = new Set<string>();

      for (const record of records) {
        const stockName = record.assetName || record.name || record.companyName || record.stock_name || record.shortName || '';
        const rawSymbol = record.assetSymbol || record.stkId || record.symbol || record.code || record.nseid || '';
        if (rawSymbol) {
          const nseSymbol = rawSymbol.replace(/-NSE$/i, '').replace(/EQ$/i, '').replace(/BE$/i, '').trim();
          if (nseSymbol) incomingSymbols.add(nseSymbol);
        }
      }

      await dbTransaction(async (tx) => {
        // Remove exits — one statement; the diff is bounded by a single screener's membership
        const existing = await tx.all<{ symbol: string }>(`SELECT symbol FROM etnow_screener_stocks WHERE screener_id = ?`,
          [screener.screener_id]);
        const toRemove = looksLikeFailedScrape(existing.length, incomingSymbols.size)
          ? []
          : existing.filter(r => !incomingSymbols.has(r.symbol));
        if (existing.length && looksLikeFailedScrape(existing.length, incomingSymbols.size)) {
          console.warn(`[ETNow] ${screener.screener_id}: ${incomingSymbols.size} incoming vs ${existing.length} stored looks like a failed scrape; keeping stored rows`);
        }
        if (toRemove.length) {
          await tx.run(
            `DELETE FROM etnow_screener_stocks WHERE screener_id = ? AND symbol IN (${toRemove.map(() => '?').join(',')})`,
            [screener.screener_id, ...toRemove.map(r => r.symbol)]
          );
        }
        // Upsert current — single multi-row statement. Deduped by symbol (a later duplicate
        // row overwrites an earlier one, matching the sequential per-row upserts) because
        // Postgres rejects an ON CONFLICT DO UPDATE that touches the same row twice.
        const rowsBySymbol = new Map<string, unknown[]>();
        for (const record of records) {
          const stockName = record.assetName || record.name || record.companyName || record.stock_name || record.shortName || '';
          const rawSymbol = record.assetSymbol || record.stkId || record.symbol || record.code || record.nseid || '';
          if (rawSymbol) {
            const nseSymbol = rawSymbol.replace(/-NSE$/i, '').replace(/EQ$/i, '').replace(/BE$/i, '').trim();
            if (nseSymbol) {
              rowsBySymbol.set(nseSymbol, [screener.screener_id, nseSymbol, stockName, today, today, observedSession()]);
              currentSymbols.add(nseSymbol);
            }
          }
        }
        await bulkUpsert(tx, [...rowsBySymbol.values()], STOCK_COLS, buildStockUpsertSql);
      });

      // Update screener_master sync time. PK is (source, scan_id) -- scope to ETnow or this
      // would also touch MoneyControl's row for a colliding scan_id (2026-08-04 memory).
      await dbRun(`UPDATE screener_master SET last_updated = ?, stocks_synced_at = ? WHERE scan_id = ? AND source = 'ETnow'`,
        [today, today, screener.screener_id]);

      await recordScreenerMembership('etnow', screener.screener_id, currentSymbols);

      // Small delay to avoid rate limiting
      await delay(800);
    } catch (error) {
      console.error(`  ❌ Error fetching ${screener.screener_name}:`, error instanceof Error ? error.message : error);
      continue;
    }
  }

  console.log('✅ ETNow screener synchronization complete.');
}

/**
 * Get all ETNow screeners containing a specific stock
 */
export async function findEtScreenersByStock(symbol: string): Promise<Array<{
  screener_id: string;
  screener_name: string;
}>> {
  try {
    if (!symbol) return [];

    return await dbAll<{
      screener_id: string;
      screener_name: string;
    }>(`
      SELECT es.screener_id, es.screener_name
      FROM etnow_screeners es
      JOIN etnow_screener_stocks ess ON es.screener_id = ess.screener_id
      WHERE ess.symbol = ?
    `, [symbol]);
  } catch (error) {
    console.error(`❌ Error finding ETNow screeners for ${symbol}:`, error);
    return [];
  }
}

/**
 * Get all stocks from a specific ETNow screener
 */
export async function getETnowScreenerStocks(screenerId: string): Promise<Array<{
  symbol: string;
  stock_name: string;
}>> {
  try {
    return await dbAll<{
      symbol: string;
      stock_name: string;
    }>(`
      SELECT symbol, stock_name
      FROM etnow_screener_stocks
      WHERE screener_id = ?
      ORDER BY symbol
    `, [screenerId]);
  } catch (error) {
    console.error(`❌ Error fetching stocks for ETNow screener ${screenerId}:`, error);
    return [];
  }
}
