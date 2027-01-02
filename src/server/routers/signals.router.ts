import { z } from "zod";
import { dbGet, dbAll, dbRun } from "../dbAsync";
import { enqueueAISignals, getAIQueueStats } from "../queues";
import { invalidateAISignalCache } from "../signals";
import { MAX_SIGNAL_BATCH } from "../../lib/signalBatch";
import { router, publicProcedure, protectedProcedure, adminProcedure, expensiveAdminProcedure } from "../trpc";

/** ISO timestamp `days` ago — used instead of SQLite datetime('now','-N days') so the
 *  same query runs on both SQLite and Postgres (a parameterised interval isn't portable). */
const daysAgoIso = (days: number) => new Date(Date.now() - days * 86_400_000).toISOString();

/** Cluster A collapsed the legacy `signals` table into `unified_signals` (snake_case columns).
 *  The signal UI still reads the old contract (type/entry/target/stopLoss/confidence/createdAt),
 *  so alias the unified columns back to it at the boundary instead of churning every consumer.
 *  camelCase aliases are double-quoted so PG preserves the casing (portability rule #1). */
const UNIFIED_SIGNAL_SELECT = `
  SELECT id, symbol, signal_source AS source,
         signal_type AS type, entry_price AS entry, target_price AS target,
         stop_loss AS "stopLoss", confidence_score AS confidence,
         reasoning, status, signal_generated_at AS "createdAt"
  FROM unified_signals`;

export const signalsRouter = router({
  getSignals: publicProcedure
    .input(z.object({ limit: z.number().optional().default(5) }))
    .query(async ({ input }) => {
      return dbAll(`${UNIFIED_SIGNAL_SELECT} ORDER BY signal_generated_at DESC LIMIT ?`, [input.limit]);
    }),

  // Writes directly into unified_signals (the platform's canonical signal table, read by
  // every signal UI/backtest downstream) — gated to admin, not a per-user resource.
  saveSignal: adminProcedure
    .input(z.object({
      symbol: z.string(),
      type: z.enum(['BUY', 'SELL', 'HOLD']),
      entry: z.number(),
      target: z.number(),
      stopLoss: z.number(),
      confidence: z.number(),
      reasoning: z.string(),
    }))
    .mutation(async ({ input }) => {
      const { upsertUnifiedSignal } = await import('../signals');
      await upsertUnifiedSignal('platform', {
        symbol: input.symbol,
        signalDate: new Date().toISOString().split('T')[0],
        signalType: input.type,
        entryPrice: input.entry,
        targetPrice: input.target,
        stopLoss: input.stopLoss,
        confidenceScore: input.confidence,
        reasoning: input.reasoning,
      });
      return { success: true };
    }),

  // Capped at MAX_SIGNAL_BATCH: every element becomes a BullMQ AI-queue job (an LLM call each).
  // The only caller is the AI Signals REFRESH button in DashboardPage.tsx (route `/` and
  // `/dashboard`, V1Routes.tsx), which sends buildSignalBatch(stocks) -- the top movers of a
  // ~2,400-name live universe, NOT "tens of symbols". It must stay <= this cap or zod rejects
  // every click (the component now shows the error). Admin-only since 2026-10-25 (the 2026-08-07 auto-trigger on
  // mount was removed because anonymous visitors could fan out LLM calls; 0d199a7f).
  enqueueSignals: expensiveAdminProcedure
    .input(z.array(z.object({
      symbol:    z.string().max(32),
      stockData: z.record(z.string(), z.unknown()),
    })).max(MAX_SIGNAL_BATCH))
    .mutation(async ({ input }) => enqueueAISignals(input)),

  getQueueStats: publicProcedure
    .query(async () => getAIQueueStats()),

  getSignalHistory: publicProcedure
    .input(z.object({ symbol: z.string() }))
    .query(async ({ input }) => {
      return dbAll(`${UNIFIED_SIGNAL_SELECT} WHERE symbol = ? ORDER BY signal_generated_at DESC`, [input.symbol]);
    }),

  getAccuracyMetrics: publicProcedure
    .query(async () => {
      // One row per side, read from the geometry (target above stop = LONG, below = SHORT), as the resolver grades it.
      // Without levels the resolver holds a LONG, so a Buy or Bullish row without them is one.
      // A call counts once per source: a row whose source gave the same label on the symbol in its previous session is the
      // same call. Repeats are found BEFORE wrongly levelled rows are dropped, or each dropped row would start a "new" call.
      // Left out: sources that stopped in August 2026, and rows graded against their own label (AF-20261226-31).
      // Headline = net profit rate: resolved trades with return_pct > 0, NEUTRAL included. return_pct is already
      // direction-signed and net of the round trip (outcome_resolver), so a SHORT wins when the price falls.
      // The label rate is WIN/(WIN+LOSS+STOP_LOSS), a volatility-threshold label, kept as a diagnostic.
      // win_definition.py (net_profit_rate, win_rate) mirrors this SQL; test_win_definition.py runs both.
      const HORIZON = 15;
      const rows = await dbAll<any>(`
        WITH sessions AS (
          SELECT id, symbol, signal_source, UPPER(signal_type) AS label, target_price, stop_loss,
                 DENSE_RANK() OVER (PARTITION BY signal_source ORDER BY signal_date::date) AS n
          FROM unified_signals
          WHERE signal_source NOT IN ('AI', 'SCREENER_SURFACING', 'platform')
        ), calls AS (
          SELECT s.*,
                 CASE WHEN s.target_price > s.stop_loss THEN 'LONG' WHEN s.target_price < s.stop_loss THEN 'SHORT'
                      WHEN (s.target_price IS NULL OR s.stop_loss IS NULL) AND s.label IN ('BUY', 'BULLISH') THEN 'LONG' END AS side,
                 n - LAG(n) OVER (PARTITION BY signal_source, symbol, label ORDER BY n, id) AS gap
          FROM sessions s
        )
        SELECT
          s.side,
          COUNT(*) AS total,
          COUNT(*) FILTER (WHERE o.outcome IN ('WIN','LOSS','STOP_LOSS','NEUTRAL') AND o.return_pct IS NOT NULL) AS resolved,
          COUNT(*) FILTER (WHERE o.outcome IN ('WIN','LOSS','STOP_LOSS','NEUTRAL') AND o.return_pct > 0) AS profitable,
          SUM(CASE WHEN o.outcome = 'WIN' THEN 1 ELSE 0 END) AS label_wins,
          SUM(CASE WHEN o.outcome IN ('WIN','LOSS','STOP_LOSS') THEN 1 ELSE 0 END) AS decisive,
          SUM(CASE WHEN o.outcome = 'NEUTRAL' THEN 1 ELSE 0 END) AS neutral,
          AVG(o.return_pct) FILTER (WHERE o.outcome IN ('WIN','LOSS','STOP_LOSS','NEUTRAL')) AS avg_ret,
          AVG(o.return_pct) FILTER (WHERE o.outcome IN ('WIN','LOSS','STOP_LOSS','NEUTRAL') AND o.return_pct > 0) AS avg_win,
          AVG(o.return_pct) FILTER (WHERE o.outcome IN ('WIN','LOSS','STOP_LOSS','NEUTRAL') AND o.return_pct <= 0) AS avg_loss,
          MAX(o.check_date) AS as_of
        FROM unified_signal_outcomes o
        JOIN calls s ON s.id = o.unified_signal_id
        WHERE o.horizon_days = ? AND (s.gap IS NULL OR s.gap > 1)
          AND ((s.side = 'LONG' AND s.label NOT IN ('SELL', 'BEARISH', 'HOLD', 'NEUTRAL'))
            OR (s.side = 'SHORT' AND s.label NOT IN ('BUY', 'BULLISH', 'HOLD', 'NEUTRAL')))
        GROUP BY 1
      `, [HORIZON]);
      const num = (v: unknown) => (v == null ? null : Number(v));
      const side = (name: 'LONG' | 'SHORT') => {
        const r = rows.find(x => x.side === name) ?? {};
        const resolved = Number(r.resolved) || 0, profitable = Number(r.profitable) || 0;
        const decisive = Number(r.decisive) || 0;
        return {
          side: name,
          totalSignals: Number(r.total) || 0,
          resolvedSignals: resolved,
          profitableSignals: profitable,
          netProfitRate: resolved > 0 ? (profitable / resolved) * 100 : null,
          avgNetReturnPct: num(r.avg_ret),
          avgWinPct: num(r.avg_win),
          avgLossPct: num(r.avg_loss),
          labelWins: Number(r.label_wins) || 0,
          decisiveSignals: decisive,
          neutralSignals: Number(r.neutral) || 0,
          labelWinRate: decisive > 0 ? (Number(r.label_wins || 0) / decisive) * 100 : null,
          asOf: r.as_of ?? null,
        };
      };
      return { horizonDays: HORIZON, long: side('LONG'), short: side('SHORT') };
    }),

  getPortfolioSignalAlignment: publicProcedure
    .input(z.object({
      signalId: z.number(),
      signalSymbol: z.string(),
      portfolio: z.array(z.object({
        symbol: z.string(),
        weight: z.number(),
        quantity: z.number(),
        avgCost: z.number(),
        currentPrice: z.number(),
      })),
    }))
    .query(async ({ input }) => {
      const { correlationService } = await import('../correlationService');
      // analyzeSignalPortfolioAlignment WRITES signal_portfolio_correlation (storeCorrelation,
      // one row per holding) -- the three reads below all SELECT from that same table for this
      // signalId, so they must run AFTER it completes, not concurrently with it. Was
      // `Promise.all([analyze, getPortfolioAlignmentScore])`: on any signalId never correlated
      // before, the score read raced the write and always returned the "no rows yet" neutral
      // default (50) on a signal's first-ever lookup, only reflecting real data on a second
      // call for the same signalId. Found 2026-08-14 wiring this procedure into its first UI
      // consumer -- never caught because nothing had ever exercised this path before.
      const correlations = await correlationService.analyzeSignalPortfolioAlignment(input.signalId, input.signalSymbol, input.portfolio);
      const [alignmentScore, hedges, concentrationRisk] = await Promise.all([
        correlationService.getPortfolioAlignmentScore(input.signalId),
        correlationService.getHedgeRecommendations(input.signalId),
        correlationService.getConcentrationRisk(input.signalId),
      ]);
      return {
        correlations, alignmentScore, hedges, concentrationRisk,
        recommendation: {
          alignmentLevel: alignmentScore > 70 ? 'high' : alignmentScore > 40 ? 'moderate' : 'low',
          isHedge: hedges.length > 0,
          riskLevel: concentrationRisk > 2 ? 'high' : concentrationRisk > 0 ? 'moderate' : 'low',
        },
      };
    }),

  getSignalCorrelationMetrics: publicProcedure
    .input(z.object({ signalId: z.number() }))
    .query(async ({ input }) => {
      const metrics = await dbAll<Record<string, unknown>>(`
        SELECT portfolio_symbol, correlation_score, co_movement_pct,
               hedge_potential, momentum_alignment, weight
        FROM signal_portfolio_correlation
        WHERE signal_id = ?
        ORDER BY ABS(correlation_score) DESC
      `, [input.signalId]);
      const avgCorrelation = metrics.length
        ? metrics.reduce((s, m) => s + (m.correlation_score as number), 0) / metrics.length : 0;
      return {
        metrics,
        stats: {
          avgCorrelation: parseFloat(avgCorrelation.toFixed(4)),
          positiveCorr: metrics.filter(m => (m.correlation_score as number) > 0.3).length,
          negativeCorr: metrics.filter(m => (m.correlation_score as number) < -0.3).length,
          totalHoldings: metrics.length,
        },
      };
    }),

  getSignalTracking: publicProcedure
    .input(z.object({ days: z.number().default(30), limit: z.number().int().min(1).max(20000).optional() }).optional())
    .query(async ({ input }) => {
      const days = input?.days ?? 30;
      // `limit` keeps the newest N rows (AF-20261217-09): without it the window is returned whole, 31.6 MB for 30 days.
      const limit = input?.limit;
      // Latest close per signal symbol. Was `WHERE (symbol, date) IN (SELECT symbol, MAX(date)
      // FROM stock_ohlcv GROUP BY symbol)` (full GROUP BY + re-scan), then a ROW_NUMBER()
      // window CTE -- both scanned the ENTIRE 42M-row stock_ohlcv hypertable (live-verified
      // 2026-09-03: 2.8s/call). A per-symbol LATERAL LIMIT 1 over the (symbol, date DESC)
      // index returns bit-identical closes (A/B diffed live, zero differences on every shared
      // symbol) in ~90ms.
      return dbAll(`
        SELECT
          us.id,
          us.symbol,
          us.signal_source,
          us.signal_type,
          us.entry_price,
          us.target_price,
          us.stop_loss,
          us.confidence_score,
          us.status,
          us.signal_generated_at,
          us.reasoning,
          lp.close AS current_price,
          ROUND(COALESCE(100.0 * (lp.close - us.entry_price) / NULLIF(us.entry_price, 0), 0.0), 2) AS growth_pct
        FROM unified_signals us
        LEFT JOIN LATERAL (
          SELECT o.close FROM stock_ohlcv o WHERE o.symbol = us.symbol ORDER BY o.date DESC LIMIT 1
        ) lp ON true
        WHERE us.signal_generated_at >= ?
        ORDER BY us.signal_generated_at DESC
        ${limit ? 'LIMIT ?' : ''}
      `, limit ? [daysAgoIso(days), limit] : [daysAgoIso(days)]);
    }),

  setAISignalMinConfidence: adminProcedure
    .input(z.object({ confidence: z.number().min(0).max(100) }))
    .mutation(async ({ input }) => {
      await dbRun(
        `INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, CURRENT_TIMESTAMP)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"`,
        ['ai_signal_min_confidence', String(input.confidence)],
      );
      invalidateAISignalCache();
      return { success: true };
    }),
});
