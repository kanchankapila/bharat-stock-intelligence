import { z } from "zod";
import { dbGet, dbAll } from "../dbAsync";
import {
  fetchAllIndianIndices,
  fetchGlobalIndices,
  fetchSectorPerformance,
  fetchSectorAdvanceDecline,
  fetchSectorStocks,
  fetchHistoricalOHLC,
  fetchMarketMap,
} from "../marketData";
import { fetchSectorTechnicalTrends } from "../sectorApiService";
import { fetchStockDataWithCache, getOrRefreshAllStocks } from "../liveStockData";
import { getLatestIntradayBreadth } from "../intradayBreadth";
import { fetchTopMovers } from "../topMoversService";
import { naiveUtcIso } from "../recPlanAlerts";
import { fetchNiftyTraderBreakouts } from "../marketData";
import { fetchGlobalMarketData } from "../globalMarketService";
import { generateStockAnalysis } from "../../services/aiService";
import { router, publicProcedure, adminProcedure } from "../trpc";
import { runPython } from "../pythonRunner";
import { fetchWithCache } from "../cacheService";

export const marketRouter = router({
  getMarketBreadth: publicProcedure
    .query(async () => {
      const breadth = await dbGet<any>(`
        SELECT * FROM market_breadth
        ORDER BY date DESC
        LIMIT 1
      `);
      return breadth;
    }),

  // getFiiDiiFlow lives in ml.router.ts (accepts {days}, returns the recent-history array
  // every real caller shares one cache entry over) -- this router must not redeclare it,
  // mergeRouters() throws "Duplicate key" if two routers export the same procedure name.
  //
  // getMarketRegime lives in dl.router.ts (accepts an optional {date} for point-in-time
  // lookback and parses the JSON feature columns) -- same reasoning, don't redeclare it here.

    getEconomicCalendar: publicProcedure
    .query(async () => {
      const events = await dbAll<any>(`
        SELECT * FROM eco_calendar
        WHERE event_date >= (date('now'))::date   -- native DATE vs translated TEXT (2026-12-04)
        ORDER BY event_date, event_time
        LIMIT 10
      `);
      return events;
    }),

    // These upstream-fetching procedures (getGlobalMarketData/getMarketOverview/getTopMovers/
    // getBreakouts/getSectorPerformance below) previously called their live MoneyControl/
    // NiftyTrader/ET fetch functions directly with no caching -- every dashboard load AND every
    // poll tick from every concurrent browser tab was a synchronous round-trip to a third-party
    // API. At any real concurrency this both inflates request latency to the upstream's latency
    // and risks the upstream rate-limiting/banning this app. fetchWithCache already implements
    // Redis/in-memory fallback + in-flight de-dup (cache-stampede protection) -- these just
    // weren't calling it. TTLs are short enough that a fresh page load is never more than one
    // interval stale, matching how often the frontend already polls these.
    getGlobalMarketData: publicProcedure
    .query(async () => fetchWithCache('market:global-data', () => fetchGlobalMarketData(), 30)),

  getLiveStocks: publicProcedure
    .query(async () => getOrRefreshAllStocks()),

  // Live intraday breadth nowcast + the daily HMM regime it refines. The daily regime is EOD and
  // slow; `riskTilt` reacts within one 5-min refresh so the UI can show "SIDEWAYS · RISK_OFF".
  //
  // The capture behind `breadth` runs off the Node process's own setInterval (liveStockData.ts),
  // not a BullMQ job with catch-up -- a restart or a slow refresh cycle can leave it hours old
  // with no signal of that (observed: a full-day outage and hours-old reads reaching consumers
  // as if live -- see intraday_regime.py's matching staleness guard). `isStale` lets any
  // consumer (UI, ranker) refuse to treat old numbers as current instead of trusting them blind.
  getIntradayBreadth: publicProcedure
    .query(async () => {
      const [breadth, regimeRow] = await Promise.all([
        getLatestIntradayBreadth(),
        dbGet(`SELECT value FROM app_settings WHERE key = 'current_nifty_regime'`),
      ]);
      const snapshotAt = (breadth as { snapshot_at?: string } | null)?.snapshot_at;
      const ageMin = snapshotAt ? (Date.now() - new Date(snapshotAt).getTime()) / 60_000 : null;
      const isStale = ageMin === null || ageMin > 20;
      return {
        breadth,
        dailyRegime: (regimeRow as { value?: string } | undefined)?.value ?? null,
        isStale,
        ageMinutes: ageMin === null ? null : Math.round(ageMin),
      };
    }),

  // Intraday ranking (separate from positional getTopRatedStocks / unified_recommendations).
  // `isStale` guards against a missed/failed intraday_ranker.py cycle (every 15 min in market
  // hours) silently presenting yesterday's or an hours-old batch as if it were fresh.
  getIntradayRecommendations: publicProcedure
    .input(z.object({ limit: z.number().min(1).max(200).default(50) }).optional())
    .query(async ({ input }) => {
      const limit = input?.limit ?? 50;
      // `computed_at` is a DATE (the per-day upsert key, ON CONFLICT(symbol, computed_at) --
      // intentional, see intraday_ranker.py) so it can't tell a run from 5 min ago apart from
      // one from market open 7 hours ago. `computed_ts` (set to CURRENT_TIMESTAMP on every
      // write) is the actual last-run instant and is what staleness must be measured against.
      const [rows, latest] = await Promise.all([
        dbAll(
          `SELECT symbol, intraday_regime, intraday_score, conviction_level, classification,
                  screener_score, breakout_score, bullish_count, bearish_count,
                  cmp, entry_price, stop_loss, target_1, risk_reward, position_size_pct, reasoning
           FROM intraday_recommendations
           WHERE computed_at = (SELECT MAX(computed_at) FROM intraday_recommendations)
           ORDER BY intraday_score DESC LIMIT ?`,
          [limit],
        ),
        // Naive TIMESTAMP columns are now parsed as UTC globally (see pgClient.ts's TIMESTAMP
        // type-parser override) so this no longer needs a ::text + manual 'Z'-append workaround.
        dbGet(`SELECT MAX(computed_ts) as t FROM intraday_recommendations`),
      ]);
      const computedAtRaw = (latest as { t?: string | Date } | undefined)?.t ?? null;
      const computedAtDate = computedAtRaw ? new Date(computedAtRaw) : null;
      const ageMin = computedAtDate ? (Date.now() - computedAtDate.getTime()) / 60_000 : null;
      return {
        rows,
        computedAt: computedAtDate ? computedAtDate.toISOString() : null,
        isStale: ageMin === null || ageMin > 30,
        ageMinutes: ageMin === null ? null : Math.round(ageMin),
      };
    }),

  // The ranker's emission gate publishes Hold while its trailing realised edge is not positive, so
  // intraday_recommendations then holds no picks. The latest history cycle keeps the raw (pre-gate) calls.
  getIntradayRankerPicks: publicProcedure.query(async () => {
    const [gateRow, latest] = await Promise.all([
      dbGet<{ value: string }>(`SELECT value FROM app_settings WHERE key = 'intraday_emission_gate_status'`),
      dbGet<{ c: string }>(`SELECT MAX(cycle_at) AS c FROM intraday_recommendations_history
                             WHERE computed_at = (SELECT MAX(computed_at) FROM intraday_recommendations_history)`),
    ]);
    let gate: unknown = null;
    try { gate = gateRow?.value ? JSON.parse(gateRow.value) : null; } catch { gate = null; }
    const picks = latest?.c
      ? await dbAll(
          `SELECT symbol, classification, intraday_score, cmp, entry_price, stop_loss, target_1
             FROM intraday_recommendations_history
            WHERE cycle_at = ? AND classification IN ('Buy', 'Strong Buy')
            ORDER BY intraday_score DESC`,
          [latest.c],
        )
      : [];
    return { gate, cycleAt: naiveUtcIso(latest?.c), picks };
  }),

  // Intraday paper-trade accuracy (from intraday_recommendation_outcomes).
  getIntradayAccuracy: publicProcedure
    .input(z.object({ days: z.number().min(1).max(365).default(30) }).optional())
    .query(async ({ input }) => {
      const days = input?.days ?? 30;
      const cutoff = new Date(Date.now() - days * 864e5).toISOString().slice(0, 10);
      const overall = await dbGet(
        `SELECT COUNT(*) AS total,
                SUM(CASE WHEN outcome='WIN'  THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN outcome='LOSS' THEN 1 ELSE 0 END) AS losses,
                AVG(pnl_pct) AS avg_pnl, SUM(pnl_pct) AS total_pnl
         FROM intraday_recommendation_outcomes WHERE computed_at >= ?`,
        [cutoff],
      );
      const byDay = await dbAll(
        `SELECT computed_at AS date, COUNT(*) AS n,
                SUM(CASE WHEN outcome='WIN' THEN 1 ELSE 0 END) AS wins,
                AVG(pnl_pct) AS avg_pnl
         FROM intraday_recommendation_outcomes WHERE computed_at >= ?
         GROUP BY computed_at ORDER BY computed_at DESC LIMIT 30`,
        [cutoff],
      );
      const byDirection = await dbAll(
        `SELECT direction, COUNT(*) AS n,
                AVG(CASE WHEN pnl_pct > 0 THEN 1.0 ELSE 0.0 END) AS win_rate,
                AVG(pnl_pct) AS avg_pnl
         FROM intraday_recommendation_outcomes WHERE computed_at >= ?
         GROUP BY direction ORDER BY direction`,
        [cutoff],
      );
      return { overall, byDay, byDirection };
    }),

  getLiveStockQuote: publicProcedure
    .input(z.object({ symbol: z.string() }))
    .query(async ({ input }) => {
      const data = await fetchStockDataWithCache(input.symbol);
      if (!data) throw new Error(`Failed to fetch live data for ${input.symbol}`);
      return data;
    }),

  getLiveQuotesBatch: publicProcedure
    .input(z.array(z.string()))
    .query(async ({ input }) => {
      if (!input || input.length === 0) return [];
      const results = await Promise.all(input.map(sym => fetchStockDataWithCache(sym)));
      return results.filter(Boolean);
    }),

  // Recent daily closes per symbol, for lightweight sparklines (watchlist cards, etc).
  // DB-only (stock_ohlcv), no external fetch -- cheap enough to call for a whole watchlist grid.
  getRecentCloseSeries: publicProcedure
    .input(z.object({ symbols: z.array(z.string()).max(60), days: z.number().min(2).max(60).default(15) }))
    .query(async ({ input }) => {
      const { symbols, days } = input;
      if (symbols.length === 0) return {};
      const placeholders = symbols.map(() => '?').join(',');
      const rows = await dbAll<{ symbol: string; date: string; close: number }>(`
        SELECT symbol, date, close FROM (
          SELECT symbol, date, close,
                 ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
          FROM stock_ohlcv
          WHERE symbol IN (${placeholders}) AND (is_suspect IS NULL OR is_suspect = 0) AND close IS NOT NULL
        ) t WHERE rn <= ?
        ORDER BY symbol ASC, date ASC
      `, [...symbols, days]);
      const bySymbol: Record<string, number[]> = {};
      for (const r of rows) {
        (bySymbol[r.symbol] ??= []).push(r.close);
      }
      return bySymbol;
    }),

  getStocks: publicProcedure
    .input(z.object({ limit: z.number().optional().default(10), sector: z.string().optional() }))
    .query(async ({ input }) => {
      const all = await getOrRefreshAllStocks();
      const filtered = input.sector ? all.filter((s: any) => s.sector === input.sector) : all;
      return filtered.slice(0, input.limit);
    }),

  getMarketOverview: publicProcedure
    .query(async () => fetchWithCache('market:overview', async () => {
      const { getIndexByName } = await import('../indexMapping');
      const { fetchIndexSpot } = await import('../marketData');
      const id = (name: string) => getIndexByName(name)?.id || null;

      // Primary: 3 distinct NiftyTrader per-index URLs, fetched in parallel -- so a 5s poll
      // distributes load across 3 endpoints instead of one shared MoneyControl "all indices"
      // call. Falls back to the single combined MC call below only if any of the 3 fail.
      try {
        const [n50, bnk, sx] = await Promise.all([
          fetchIndexSpot('NIFTY'),
          fetchIndexSpot('NIFTY BANK'),
          fetchIndexSpot('sensex', 'bse'),
        ]);
        return {
          nifty50:   { indId: id('NIFTY 50'),   ...n50 },
          sensex:    { indId: id('SENSEX'),     ...sx  },
          bankNifty: { indId: id('NIFTY BANK'), ...bnk },
        };
      } catch (e) { console.warn('[MARKET OVERVIEW] NiftyTrader per-index fetch unavailable, falling back to MC:', (e as Error)?.message || e); }


      const parse = (s: unknown) => parseFloat(String(s ?? '0').replace(/,/g, '')) || 0;
      const extractId = (name: string, url: string) => {
        const m = url?.match(/-(\d+)\.html$/);
        if (m) return m[1];
        return id(name);
      };
      try {
        const data = await fetchAllIndianIndices();
        if (data?.success === 1) {
          const keyList: any[] = data.data?.indiceList?.[0]?.list ?? [];
          const find = (name: string) => keyList.find((i: any) => i.name === name);
          const n50 = find('NIFTY 50');
          const sx  = find('SENSEX');
          const bnk = find('NIFTY BANK');
          if (n50 && sx && bnk) {
            return {
              nifty50:   { indId: extractId('NIFTY 50', n50.url),    value: parse(n50.value),  change: parse(n50.change),  changePct: parse(n50.changePer), dayLow: null, dayHigh: null  },
              sensex:    { indId: extractId('SENSEX', sx.url),        value: parse(sx.value),   change: parse(sx.change),   changePct: parse(sx.changePer), dayLow: null, dayHigh: null   },
              bankNifty: { indId: extractId('NIFTY BANK', bnk.url),  value: parse(bnk.value),  change: parse(bnk.change),  changePct: parse(bnk.changePer), dayLow: null, dayHigh: null  },
            };
          }
        }
      } catch (e) { console.error(e); }
      return {
        nifty50:   { indId: '9',  value: null, change: null, changePct: null, dayLow: null, dayHigh: null, stale: true },
        sensex:    { indId: '4',  value: null, change: null, changePct: null, dayLow: null, dayHigh: null, stale: true },
        bankNifty: { indId: '23', value: null, change: null, changePct: null, dayLow: null, dayHigh: null, stale: true },
      };
    }, 5)),

  getTopMovers: publicProcedure
    .query(async () => fetchWithCache('market:top-movers', () => fetchTopMovers(), 60)),

  getBreakouts: publicProcedure
    .query(async () => fetchWithCache('market:breakouts', () => fetchNiftyTraderBreakouts(), 60)),

  getEarlyHoursPredictions: publicProcedure
    .input(z.object({ date: z.string().optional() }).optional())
    .query(async ({ input }) => {
      let targetDate = input?.date;
      if (!targetDate) {
        const row = await dbGet<{ date: string }>(
          'SELECT MAX(date) as date FROM early_hours_predictions'
        );
        targetDate = row?.date;
      }
      if (!targetDate) return [];
      
      const rows = await dbAll<any>(
        'SELECT * FROM early_hours_predictions WHERE date = ? ORDER BY score DESC',
        [targetDate]
      );
      
      return rows.map((r: any) => ({
        symbol: r.symbol,
        date: r.date,
        score: r.score,
        iepGapPct: r.iep_gap_pct,
        preopenImbalance: r.preopen_imbalance,
        deliverySpikePct: r.delivery_spike_pct,
        hasCorporateAction: r.has_corporate_action === 1,
        corporateActionTitle: r.corporate_action_title,
        breakoutSignals: r.breakout_signals ? r.breakout_signals.split(',') : [],
        reasons: JSON.parse(r.reasons_json || '[]'),
        computedAt: r.computed_at,
      }));
    }),

  // High-flyer retrospective: yesterday's recall report + learned precursor lifts +
  // today's fresh-setup candidate watchlist (see high_flyer_retrospective.py).
  getHighFlyerReport: publicProcedure
    .query(async () => {
      const stats = await dbGet<any>(
        'SELECT date, universe_n, flyer_n, recall_json FROM high_flyer_daily_stats ORDER BY date DESC LIMIT 1'
      );
      const lifts = await dbGet<{ value: string }>(
        "SELECT value FROM app_settings WHERE key = 'high_flyer_precursor_lift'"
      );
      const edgeRow = await dbGet<{ value: string }>(
        "SELECT value FROM app_settings WHERE key = 'high_flyer_candidate_edge'"
      );
      const candidateEdge = edgeRow ? JSON.parse(edgeRow.value || '{}') : { is_edge: false };
      const candidates = await dbAll<any>(
        `SELECT date, symbol, score, precursors FROM high_flyer_candidates
         WHERE date = (SELECT MAX(date) FROM high_flyer_candidates) ORDER BY score DESC`
      );
      const flyers = stats ? await dbAll<any>(
        `SELECT symbol, return_pct, volume_ratio, new_52w_high, predicted_by, precursors
         FROM high_flyer_retrospective WHERE date = ? ORDER BY return_pct DESC LIMIT 50`,
        [stats.date]
      ) : [];
      return {
        date: stats?.date ?? null,
        universeN: stats?.universe_n ?? 0,
        flyerN: stats?.flyer_n ?? 0,
        recall: stats ? JSON.parse(stats.recall_json || '{}') : {},
        lifts: lifts ? JSON.parse(lifts.value || '{}') : {},
        // Keep measuring the shadow list in Postgres, but never publish names as a
        // bullish watchlist until next-open, cost-aware forward evidence passes.
        candidates: candidateEdge.is_edge === true ? candidates : [],
        shadowCandidateCount: candidates.length,
        candidateEdge,
        flyers,
      };
    }),

  // Go/no-go return-alpha backtest status for any of this platform's forward-return
  // classifiers (scripts/{flyer,breakout}_return_alpha_backtest.py --persist). Research
  // status only, keyed off app_settings.`${modelKey}_backtest` -- a good purged-CV AUC is
  // classification skill, not proof of tradeable edge (see each script's own docstring).
  // Never treat this as a trading signal in the frontend; z.enum whitelists modelKey so a
  // client can't probe arbitrary app_settings rows via this passthrough.
  getModelBacktestStatus: publicProcedure
    .input(z.object({ modelKey: z.enum(['flyer_classifier', 'breakout_classifier']) }))
    .query(async ({ input }) => {
      const row = await dbGet<{ value: string }>(
        'SELECT value FROM app_settings WHERE key = ?',
        [`${input.modelKey}_backtest`]
      );
      return row ? JSON.parse(row.value || '{}') : null;
    }),

  // screener_combo_finder.py's reverse-engineered screener-combination result: which
  // precursor screens (gap up/down, open=high/low, top gainers/losers, NiftyTrader live
  // filters, EOD screener categories) best predict which stocks make a big move the next
  // session. Tier 1 (deep OHLCV history, real statistical power) is the validated result;
  // Tier 2 (live/EOD screener membership, only ~3-4 weeks of history) is explicitly
  // low_data and must never be shown as if it were equally reliable.
  getScreenerComboFinderStatus: publicProcedure
    .input(z.object({ tier: z.union([z.literal(1), z.literal(2)]) }))
    .query(async ({ input }) => {
      const row = await dbGet<{ value: string }>(
        'SELECT value FROM app_settings WHERE key = ?',
        [`screener_combo_finder_tier${input.tier}`]
      );
      return row ? JSON.parse(row.value || '{}') : null;
    }),

  refreshEarlyHoursSpotter: adminProcedure
    .mutation(async () => {
      console.log('[TRPC] Running preopen_fetcher.py manually...');
      await runPython('preopen_fetcher.py', [], 60_000);
      console.log('[TRPC] Running early_hours_predictor.py manually...');
      await runPython('early_hours_predictor.py', [], 60_000);
      return { success: true };
    }),

  getSectorPerformance: publicProcedure
    .input(z.object({
      indexId: z.string().optional(),
      dur:     z.enum(['1d', '5d', '1m', '3m', '6m', '1y']).optional(),
      type:    z.enum(['top', 'under']).optional(),
      section: z.enum(['sector', 'industry']).optional(),
      limit:   z.number().optional(),
    }).optional())
    .query(async ({ input }) => {
      const cacheKey = `market:sector-perf:${JSON.stringify(input ?? {})}`;
      return fetchWithCache(cacheKey, async () => {
        // The vendor's list is either the best or the worst sectors; without a type, show both ends.
        const lists = await Promise.all((input?.type || input?.indexId ? [input] : [{ ...input, type: 'top' as const }, { ...input, type: 'under' as const }]).map(o => fetchSectorPerformance(o)));
        const rows = lists.flatMap((d: any) => (d?.success === 1 && d.data) || []);
        if (rows.length) {
          const seen = new Set<string>();
          return rows.flatMap((s: any) => {
            const name = s.sectorName || s.sector || 'Unknown';
            const rawChange = s.percentChange ?? s.mcapPerChange;
            const change = typeof rawChange === 'number' ? rawChange : parseFloat(String(rawChange).replace(/,/g, ''));
            if (!Number.isFinite(change) || seen.has(name)) return [];
            seen.add(name);
            return [{ name, change, stocks: (s.stocksCount || null) as number | null }];
          }).sort((a: { change: number }, b: { change: number }) => b.change - a.change);
        }
        const allStocks = await getOrRefreshAllStocks();
        const sectorMap = new Map<string, number[]>();
        for (const stock of allStocks) {
          const sector = (stock as any).sector || (stock as any).industry;
          if (sector && sector !== 'Unknown') {
            if (!sectorMap.has(sector)) sectorMap.set(sector, []);
            sectorMap.get(sector)!.push(stock.changePct);
          }
        }
        return Array.from(sectorMap.entries())
          .map(([name, changes]) => {
            const avgChange = changes.reduce((a, b) => a + b, 0) / changes.length;
            return { name, change: isNaN(avgChange) ? 0 : Number(avgChange.toFixed(2)), stocks: changes.length };
          })
          .sort((a, b) => b.change - a.change);
      }, 60);
    }),

  getSectorTechnicalTrends: publicProcedure
    .input(z.object({ sectorName: z.string() }))
    .query(async ({ input }) => {
      return await fetchSectorTechnicalTrends(input.sectorName);
    }),

  getOHLCData: publicProcedure
    .input(z.object({ symbol: z.string(), dur: z.string().optional() }))
    .query(async ({ input }) => fetchHistoricalOHLC(input.symbol, input.dur)),

  getMarketMapData: publicProcedure
    .input(z.object({ indId: z.string().optional() }))
    .query(async ({ input }) => fetchMarketMap(input.indId)),

  getSectorAdvanceDecline: publicProcedure
    .query(async () => fetchWithCache('market:sector-ad', () => fetchSectorAdvanceDecline(), 30)),

  getSectorStocks: publicProcedure
    .input(z.object({ slug: z.string() }))
    .query(async ({ input }) => fetchWithCache(`market:sector-stocks:${input.slug}`, () => fetchSectorStocks(input.slug), 300)),

  getScreenerResults: publicProcedure
    .input(z.object({
      filter: z.string(),
      sector: z.string().optional(),
      minPe: z.number().optional(),
      maxPe: z.number().optional(),
      minRoe: z.number().optional(),
      maxPb: z.number().optional(),
      maxDe: z.number().optional(),
    }))
    .query(async ({ input }) => {
      const allStocks = await getOrRefreshAllStocks();
      let data: any[] = allStocks;
      if (input.filter === 'Gainers') {
        data = data.filter(s => s.changePct > 0).sort((a, b) => b.changePct - a.changePct);
      } else if (input.filter === 'Losers') {
        data = data.filter(s => s.changePct < 0).sort((a, b) => a.changePct - b.changePct);
      } else if (input.filter === 'Near 52W High') {
        data = data.filter(s => s.high52w && s.high52w > 0 && (s.price / s.high52w) > 0.95)
          .sort((a, b) => (b.price / b.high52w) - (a.price / a.high52w));
      } else if (input.filter === 'Near 52W Low') {
        data = data.filter(s => s.low52w && s.low52w > 0 && (s.price / s.low52w) < 1.05)
          .sort((a, b) => (a.price / a.low52w) - (b.price / b.low52w));
      } else if (input.filter === 'High Volume') {
        data = [...data].sort((a: any, b: any) => {
          const parseVol = (v: string) => {
            if (!v) return 0;
            if (v.endsWith('M')) return parseFloat(v) * 1_000_000;
            if (v.endsWith('K')) return parseFloat(v) * 1_000;
            return parseFloat(v) || 0;
          };
          return parseVol(b.volume) - parseVol(a.volume);
        });
      }
      if (input.sector && input.sector !== 'All') {
        data = data.filter(s => s.sector === input.sector);
      }
      const { minPe, maxPe, maxPb } = input;
      const minRoe = input.minRoe || (input.filter === 'High ROE' ? 15 : undefined);
      const maxDe = input.maxDe || (input.filter === 'Low Debt' ? 0.5 : undefined);
      if (minPe || maxPe || minRoe || maxPb || maxDe) {
        const rows = await dbAll<any>(
          `SELECT q.symbol, q.trailing_pe, q.return_on_equity, q.debt_to_equity, f.price_to_book
           FROM quant_scores q LEFT JOIN stock_fundamentals f ON f.symbol = q.symbol`
        );
        // 0 is a slider at rest. A stock with no value cannot be shown to pass, so it is left out.
        // Stored units: return_on_equity is a fraction, debt_to_equity a percent.
        const passing = new Set(rows.filter(r =>
          (!minPe || r.trailing_pe >= minPe) &&
          (!maxPe || (r.trailing_pe > 0 && r.trailing_pe <= maxPe)) &&
          (!minRoe || r.return_on_equity * 100 >= minRoe) &&
          (!maxPb || (r.price_to_book > 0 && r.price_to_book <= maxPb)) &&
          (!maxDe || (r.debt_to_equity != null && r.debt_to_equity <= maxDe * 100))
        ).map(r => r.symbol));
        data = data.filter(s => passing.has(s.symbol));
      }
      return data.slice(0, 200);
    }),

  generateTrendReport: adminProcedure
    .input(z.object({ symbol: z.string() }))
    .mutation(async ({ input }) => {
      const stock = await fetchStockDataWithCache(input.symbol);
      if (!stock) throw new Error('Stock not found');
      const analysis = await generateStockAnalysis(stock.symbol, stock);
      return {
        title: `${stock.symbol} Deep Intelligence Report`,
        summary: `Strategic analysis for ${(stock as any).name || stock.symbol} based on current market dynamics.`,
        investmentThesis: analysis.reasoning,
        riskFactors: [
          'Market volatility and sector-specific rotation.',
          'Potential resistance near multi-month highs.',
          'Global macro-economic shifts affecting export revenues.',
        ],
        outlook: analysis.sentiment,
        generatedAt: new Date().toISOString(),
      };
    }),
});
