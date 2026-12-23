import { z } from "zod";
import { dbGet, dbAll } from "../dbAsync";
import { fetchTechIndicators, fetchTechnicalTrends, fetchMCTechTrendsAllSegments } from "../marketData";
import { getCachedScan, runTechnicalScan } from "../technicalScanner";
import { getLatestRSIForSymbols, inferSetupDirection } from "../technicalSignalsService";
import { getSymbolFromMcsymbol } from "../stockMapping";
import { alphaQuant } from "../alphaQuantClient";
import { router, publicProcedure, adminProcedure } from "../trpc";
import { TRPCError } from "@trpc/server";
import { fetchWithCache } from "../cacheService";
import { LATEST_COMPLETE_TS_DATE_SQL, latestCompleteSignalDate, ML_RANK_PCT_SQL, mlRankPctFor, isListedEquitySql } from "../technicalSignalsDate";

// Next calendar day (UTC) as a 'YYYY-MM-DD' string, used to build a half-open [d, d+1) range
// for getTechnicalConfluenceSignals below -- extracted so month/year-boundary correctness is
// independently testable.
export function nextCalendarDayUTC(dateStr: string): string {
  const dNext = new Date(`${dateStr}T00:00:00Z`);
  dNext.setUTCDate(dNext.getUTCDate() + 1);
  return dNext.toISOString().slice(0, 10);
}

export const technicalsRouter = router({
  getTechnicalDetails: publicProcedure
    .input(z.object({ symbol: z.string(), dur: z.enum(['D', 'W', 'M']).optional() }))
    .query(async ({ input }) => fetchTechIndicators(input.symbol, input.dur)),

  getTechnicalScan: publicProcedure
    .input(z.object({ symbol: z.string(), forceRefresh: z.boolean().optional() }))
    .query(async ({ input }) => {
      if (!input.forceRefresh) {
        const cached = await getCachedScan(input.symbol);
        if (cached) return cached;
      }
      return runTechnicalScan(input.symbol);
    }),

  getTechnicalPredictions: publicProcedure
    .input(z.object({ symbol: z.string() }))
    .query(async ({ input }) => {
      // Fixed 2026-07-30 (Finding #106, full-stack audit): this used to read the legacy,
      // mostly-superseded technical_analysis_signals table, which has neither adx nor sma20/
      // sma50/sma200 nor win_probability -- 5 of 7 "Technical Signal Snapshot" tiles on
      // v4's StockIntelligencePage (including win_probability, the platform's central ML
      // output) silently never rendered. technical_signals is the actively-maintained
      // table with all of those columns. Use the latest complete grid: a newer partial
      // scan can have fresh prices but none of the slow financial or model features.
      const row = await dbGet<any>(
        `SELECT * FROM technical_signals WHERE symbol = ? AND date = ${LATEST_COMPLETE_TS_DATE_SQL} LIMIT 1`,
        [input.symbol]
      );
      if (!row) return null;
      // ponytail: technical_signals has no `patterns` column (nothing writes it), so this
      // used to always JSON.parse(undefined || '[]') into a permanently-empty array. Dropped
      // rather than fabricated -- add back once a writer actually populates it.
      return { ...row, mlRankPct: await mlRankPctFor(input.symbol) };
    }),

  runTechnicalSignalScan: adminProcedure
    .input(z.object({ minScore: z.number().min(1).max(10).optional() }).optional())
    .mutation(async ({ input }) => {
      const { runTechnicalSignalScan } = await import('../technicalSignalsService');
      runTechnicalSignalScan({ minScore: input?.minScore ?? 2 }).catch(console.error);
      return { triggered: true };
    }),

  getTechnicalSignalsStatus: publicProcedure
    .query(async () => {
      const { getTechnicalSignalsProgress, getSignalSummary } = await import('../technicalSignalsService');
      return { progress: getTechnicalSignalsProgress(), summary: await getSignalSummary() };
    }),

  getTechnicalSignals: publicProcedure
    .input(z.object({
      date:             z.string().optional(),
      minScore:         z.number().min(1).max(10).default(1),
      minWinProbability:z.number().min(0).max(1).default(0),
      limit:            z.number().min(1).max(200).default(100),
    }))
    .query(async ({ input }) => {
      const { getTechnicalSignalsForDate } = await import('../technicalSignalsService');
      const rows = await getTechnicalSignalsForDate(
        input.date,
        input.minScore,
        input.minWinProbability,
        input.limit,
      );
      return rows.map(r => ({
        ...r,
        signals: (() => { try { return JSON.parse((r.signals_json as string) ?? '[]'); } catch { return []; } })(),
      }));
    }),

  // Renamed from getUnifiedSignals (2026-08) -- despite the old name, this has never read the
  // unified_signals table. It reads technical_signals LEFT JOIN confluence_signals and computes
  // its own ad-hoc blend, unrelated to unified_signals or unified_recommendations. The blended
  // column is named confluence_composite_score (not unified_score) specifically to avoid
  // colliding with unified_recommendations.unified_score, the real canonical column
  // (AF-20260818-39) -- the 0.4/0.4/0.2 weighting itself is unchanged, this is a naming/
  // disclosure fix only; changing the weights needs verify-gate.mjs's backtest-evidence bar.
  getTechnicalConfluenceSignals: publicProcedure
    .input(z.object({
      date:          z.string().optional(),
      minUnified:    z.number().min(0).max(1).default(0.55),
      minConfluence: z.number().min(0).max(100).default(40),
      limit:         z.number().min(1).max(100).default(50),
    }))
    .query(async ({ input }) => {
      const d = input.date ?? await latestCompleteSignalDate();
      if (!d) return [];
      // Exclusive upper bound, computed in JS so the query below needs no in-SQL date
      // arithmetic and stays identical across both dialects.
      const dExclusive = nextCalendarDayUTC(d);
      const rows = await dbAll<any>(`
        WITH scored AS (
          SELECT
            ts.symbol, ns.name, ns.sector, ts.date::text AS signal_date, ts.signals_json,
            ts.signal_score, ts.win_probability,
            cs.confluence_score, cs.conviction_level,
            ts.cmp, ts.stop_loss, ts.targets,
            ts.nifty_regime, ts.entry_zone, ts.ai_insight,
            ts.computed_at,
            ROUND(
              0.4 * (ts.signal_score / 10.0)
              + 0.4 * COALESCE(ts.win_probability, 0.5)
              + 0.2 * (COALESCE(cs.confluence_score, 0) / 100.0),
              3
            ) AS confluence_composite_score,
            -- AF-20260827-09: disclosure only, not a weight/formula change (that needs
            -- verify-gate.mjs backtest evidence) -- lets the UI show reduced confidence when
            -- the composite above leaned on a COALESCE default instead of a real input.
            (ts.win_probability IS NULL OR cs.confluence_score IS NULL) AS confluence_composite_partial,
            mr."mlRankPct"
          FROM technical_signals ts
          LEFT JOIN nse_stocks ns ON ns.symbol = ts.symbol
          LEFT JOIN ${ML_RANK_PCT_SQL} mr ON mr.symbol = ts.symbol
          -- Was date(cs.computed_at) = ? -- wrapping confluence_signals' TimescaleDB
          -- partitioning column in date() defeats both the existing idx_csi_computed index and
          -- Timescale's own chunk-exclusion pruning (same bug class already fixed for
          -- ml.router.ts's getSignalReportCard). A half-open range on the bare column is
          -- sargable and lets Timescale skip every chunk outside [d, d+1).
          -- LATERAL + LIMIT 1, not a plain LEFT JOIN (AF-20260818-46): confluence_signals
          -- recomputes every ~30min year-round (confluence-compute, 24/7 cadence), so a plain
          -- join on the day range matched ~20 rows/symbol/day and fanned out into 20 duplicate
          -- output rows per symbol -- live-confirmed for BIL/RISHABH/RAYMOND, 08-17. This keeps
          -- the same sargable half-open range, just takes the latest row inside it per symbol.
          LEFT JOIN LATERAL (
            SELECT confluence_score, conviction_level
            FROM confluence_signals cs2
            WHERE cs2.symbol = ts.symbol AND cs2.computed_at >= ?::timestamptz AND cs2.computed_at < ?::timestamptz
            ORDER BY cs2.computed_at DESC
            LIMIT 1
          ) cs ON true
          WHERE ts.date = ?
            AND ${isListedEquitySql('ts.symbol')}
            AND COALESCE(cs.confluence_score, 0) >= ?
        )
        SELECT * FROM scored
        WHERE confluence_composite_score >= ?
        ORDER BY NULLIF(confluence_composite_score, 'NaN'::float8) DESC
      `, [d, dExclusive, d, input.minConfluence, input.minUnified]);
      // signal_score counts bearish patterns too, and a short setup has its stop above the price.
      // This is a buy list, so a row whose own patterns say short does not belong on it.
      return rows
        .filter(({ signals_json }) => {
          try { return inferSetupDirection(JSON.parse(signals_json || '[]')) === 'long'; } catch { return true; }
        })
        .slice(0, input.limit)
        .map(({ signals_json: _signals, ...row }) => row);
    }),

  getSignalDates: publicProcedure
    .query(async () => {
      const { getSignalDates } = await import('../technicalSignalsService');
      return await getSignalDates();
    }),

  getSectorSignalStats: publicProcedure
    .input(z.object({ date: z.string().optional() }).optional())
    .query(async ({ input }) => {
      const { getSectorSignalStats } = await import('../technicalSignalsService');
      return await getSectorSignalStats(input?.date);
    }),

  getSignalWinRates: publicProcedure
    .query(async () => {
      const { getWinRateStats } = await import('../signalOutcomesService');
      return await getWinRateStats();
    }),

  getSignalTypeStats: publicProcedure
    .input(z.object({ horizonDays: z.union([z.literal(5), z.literal(15)]).default(15) }).optional())
    .query(async ({ input }) => {
      const { getSignalTypeStats } = await import('../technicalSignalsService');
      return await getSignalTypeStats(input?.horizonDays ?? 15);
    }),

  computeSignalTypeStats: adminProcedure
    .mutation(async () => {
      const { computeSignalTypeStats } = await import('../technicalSignalsService');
      return await computeSignalTypeStats();
    }),

  // Was uncached -- a cold DB cache (getLatestRSIForSymbols) makes this fall back to fetching
  // RSI from MoneyControl live, in batches of 5, INLINE in the request handler; every concurrent
  // request paid that cost independently instead of one request per TTL window absorbing it.
  getTechnicalTrends: publicProcedure
    .input(z.object({
      type:  z.enum(['bullish', 'bearish', 'turning-bullish', 'turning-bearish']),
      index: z.string().optional(),
    }))
    .query(async ({ input }) => fetchWithCache(`tech:trends:${input.type}:${input.index ?? ''}`, async () => {
      const result = await fetchTechnicalTrends(input.type, input.index);
      if (result?.success === 1) {
        const list = result.data?.list || result.data?.tableDataList || [];
        const enrichedList = list.map((item: any) => {
          const symbol = getSymbolFromMcsymbol(item.scId);
          return {
            ...item,
            symbol: symbol || item.scId,
            shortName: symbol || item.scId,
            lastPrice: parseFloat(String(item.currPrice || '0').replace(/,/g, '')),
            percentChange: parseFloat(item.performance || '0'),
            trend: item.currTrend || '',
            stockId: item.scId,
          };
        });
        const symbols = enrichedList.map((item: any) => item.symbol);
        const rsiMap = await getLatestRSIForSymbols(symbols);

        // Fetch RSI from MC API only for symbols missing from DB cache.
        // Concurrency capped at 5 to avoid hammering MC (was unbounded Promise.all).
        const missing = symbols.filter(s => !rsiMap.get(s));
        const CONCURRENCY = 5;
        for (let i = 0; i < missing.length; i += CONCURRENCY) {
          await Promise.all(missing.slice(i, i + CONCURRENCY).map(async sym => {
            try {
              const tech = await fetchTechIndicators(sym);
              const rsiInd = tech?.data?.indicators?.find(
                (ind: any) => ind.displayName?.includes('RSI') || ind.id === 'RSI'
              );
              if (rsiInd) rsiMap.set(sym, parseFloat(String(rsiInd.value || '0')));
            } catch { /* leave as 0 */ }
          }));
        }

        const finalData = enrichedList.map((item: any) => ({
          ...item,
          rsi: rsiMap.get(item.symbol) || 0,
        }));
        if (result.data?.list) result.data.list = finalData;
        if (result.data?.tableDataList) result.data.tableDataList = finalData;
      }
      return result;
    }, 300)),

  getTechTrendsBySegment: publicProcedure
    .input(z.object({ type: z.enum(['bullish', 'bearish', 'turning-bullish', 'turning-bearish']) }))
    .query(async ({ input }) => {
      const result = await fetchMCTechTrendsAllSegments(input.type);
      for (const [seg, list] of Object.entries(result)) {
        result[seg] = (list as any[]).map((item: any) => {
          const symbol = getSymbolFromMcsymbol(item.scId);
          return {
            ...item,
            symbol: symbol || item.scId,
            lastPrice: parseFloat(String(item.currPrice || '0').replace(/,/g, '')),
            percentChange: parseFloat(item.performance || '0'),
            trend: item.currTrend || '',
            prevTrend: item.prevTrend || '',
            trendChangeDate: item.trendChngDate || '',
          };
        });
      }
      return result;
    }),

  // Proxies alphaquant :8002 per call. 60s cache absorbs page-remount re-requests; a hit is
  // never staler than the chart's own refresh cycle, and upstream errors are not cached
  // (fetchWithCache drops failed fetches).
  getTvTa: publicProcedure
    .input(z.object({ symbol: z.string(), exchange: z.string().optional().default('NSE') }))
    .query(({ input }) =>
      fetchWithCache(`tv:ta:${input.exchange}:${input.symbol}`, async () => {
        try {
          return await alphaQuant.getTvTa({ symbol: input.symbol, exchange: input.exchange });
        } catch (err: any) {
          throw new TRPCError({ code: 'INTERNAL_SERVER_ERROR', message: err.message });
        }
      }, 60)),
});
