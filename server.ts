import "dotenv/config";

import { validateEnv } from "./src/server/envConfig";
// Fail fast on misconfiguration (e.g. missing POSTGRES_URL/POSTGRES_HOST) before anything
// else touches the DB. The split-brain class this originally guarded is now closed at the
// source -- the dialect reads no env var -- so what's left to catch is missing connection
// info, which would otherwise silently use hardcoded localhost dev credentials.
validateEnv();

import { initSentry, sentryEnabled, Sentry } from "./src/server/sentry";
// As early as possible so startup-path errors are captured too. No-op without SENTRY_DSN.
initSentry();

// Routes every console.log/info/debug/warn/error call in the whole process (not just this
// file) through the real Winston logger — structured JSON + rotation + levels for the ~90
// server files' worth of raw console.* calls that remain, none of which need to change
// (738 call sites, re-derived 2026-12-08; re-derive with `node scripts/docNumbers.mjs`).
// Installed as early
// as possible so even the uncaughtException/unhandledRejection handlers just below get it.
// Also absorbs the ioredis ACL-warning suppression that used to be its own standalone
// console.warn patch here — see installStructuredConsole's own doc comment for why folding it
// in matters (two independent patches on console.warn is exactly the kind of thing that goes
// stale silently).
import { installStructuredConsole } from "./src/server/logger";
installStructuredConsole();

// EPIPE and ETIMEDOUT on startup are harmless ioredis reconnection noise caused by
// TIME_WAIT sockets from the previous server instance. ioredis auto-reconnects.
// Without this handler, Node.js escalates them to uncaughtException and PM2 logs the
// full stack trace on every restart.
process.on('uncaughtException', (err: any) => {
  if (err.code === 'EPIPE' || err.code === 'ETIMEDOUT') return;
  console.error('[UNCAUGHT EXCEPTION]', err);
  process.exit(1);
});
process.on('unhandledRejection', (reason: any) => {
  if (reason?.code === 'EPIPE' || reason?.code === 'ETIMEDOUT') return;
  console.error('[UNHANDLED REJECTION]', reason);
  process.exit(1);
});

import express from "express";
import { createServer as createHttpServer } from "http";

import { chooseFrontendMode, mountBuiltFrontend } from "./src/server/frontendServing";
import { startExternalHeartbeat } from "./src/server/externalHeartbeat";
import { startMemoryLog } from "./src/server/memoryLog";
import path from "path";
import { fileURLToPath } from "url";
import * as trpcExpress from "@trpc/server/adapters/express";
import { appRouter } from "./src/server/router";
import { createContext } from "./src/server/context";
import { fetchStockDataWithCache } from "./src/server/liveStockData";
import { initCache } from "./src/server/cacheService";
import { initQueues, shutdownQueues } from "./src/server/queues";
import { startRedis, stopRedis } from "./src/server/redisManager";
import { wsSignalService } from "./src/server/websocketService";  // PHASE 3.2: WebSocket
import { fetchPicksSnapshot } from './src/server/unifiedSignalBroadcast';
import { startHeatChartingBridge, stopHeatChartingBridge, handleHeatChartingNifty50, handleHeatChartingHistory, handleHeatChartingStatus } from "./src/server/heatchartingBridge";
import log from "./src/server/logger";
import { randomUUID } from "crypto";
import { isAuthorizedInternalCaller, isAuthorizedInternalOrUser, makeRateLimiter } from "./src/server/internalAuth";
import { registerAuthRoutes } from "./src/server/session";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// 2026-10-01: `updateSignalAccuracy` is no longer imported here. It was removed from
// ./src/server/signals (its current-price snapshot close is superseded by signal_lifecycle.py's
// window-based closer, AF-20261001-37), and leaving this import behind crash-looped the whole
// server on boot — a missing named export in an ESM module is a SyntaxError, not a warning.

async function startServer() {
  const { validateEnv } = await import('./src/server/envConfig');
  validateEnv();

  // Wait for Postgres to accept connections before any DB-dependent bootstrap. On a cold
  // stack start (or a DB container restart) the server process can come up before
  // TimescaleDB finishes booting, and bootstrapQuantScoring's first query would throw
  // "connection refused" and hard-crash the whole server ("Failed to start server").
  const { usePostgres } = await import('./src/server/pgConfig');
  if (usePostgres()) {
    const { pgHealthy } = await import('./src/server/pgClient');
    for (let attempt = 1; attempt <= 30; attempt++) {
      if (await pgHealthy()) break;
      if (attempt === 30) {
        console.error('[SERVER] Postgres not reachable after 30 attempts (~60s) — aborting boot; PM2 will retry.');
        throw new Error('Postgres unavailable at startup');
      }
      console.log(`[SERVER] Waiting for Postgres (attempt ${attempt}/30)...`);
      await new Promise((r) => setTimeout(r, 2000));
    }
  }

  const app = express();
  const PORT = parseInt(process.env.PORT || '3000', 10);

  // Initialise Redis cache (gracefully falls back to in-memory if Redis is down)
  const cacheStarted = await initCache();

  if (!cacheStarted) {
    // Only spawn a local redis-server.exe when no external Redis is configured.
    // If REDIS_PASSWORD is set the user has Docker/remote Redis — don't conflict with it.
    const hasExternalRedis = !!process.env.REDIS_PASSWORD || !!process.env.REDIS_HOST;
    if (!hasExternalRedis) {
      console.log('[SERVER] Redis not found. Attempting to start local Redis server...');
      const redisLaunched = await startRedis();
      if (redisLaunched) {
        await initCache(); // Try connecting again
      }
    } else {
      console.log('[SERVER] External Redis configured — skipping local redis-server.exe spawn; will retry automatically.');
    }
  }

  // Initialise BullMQ queues + workers (stock-refresh repeatable + ai-signals)
  // Falls back to legacy setInterval if Redis is unavailable
  const bullmqReady = await initQueues();

  const { bootstrapQuantScoring } = await import('./src/server/quantScoringService');
  await bootstrapQuantScoring(bullmqReady);

  const { bootstrapFundamentals } = await import('./src/server/fundamentalsSyncService');
  await bootstrapFundamentals(bullmqReady);

  // NiftyTrader auto-login token refresh (2026-08-07) — deliberately a background timer, not
  // on getNiftyTraderHeaders()'s request hot path (see that function's own comment for why).
  const { startNiftyTraderTokenRefreshTimer } = await import('./src/server/niftytraderAuthService');
  startNiftyTraderTokenRefreshTimer();

  // ── Technical signals: schedule daily + fallback ──────────────────────────
  const { getTechnicalSignalCount, runTechnicalSignalScan } = await import('./src/server/technicalSignalsService');
  const { technicalSignalsQueue } = await import('./src/server/queues');
  const signalCount = await getTechnicalSignalCount();

  if (bullmqReady && technicalSignalsQueue) {
    if (signalCount === 0) {
      console.log('[SERVER] No technical signals today — triggering first scan via BullMQ...');
      await technicalSignalsQueue.add(
        'technical-signals-first-run',
        {},
        { removeOnComplete: 3, removeOnFail: 3, attempts: 1, priority: 3 },
      );
    } else {
      console.log(`[SERVER] technical_signals already has ${signalCount} rows for today — skipping`);
    }
  } else {
    if (signalCount === 0) {
      console.log('[SERVER] No Redis — starting technical signal scan directly...');
      runTechnicalSignalScan().catch(err =>
        console.error('[SERVER] Technical signal scan error:', err.message)
      );
    }
    // Fallback: run every 30 minutes
    setInterval(() => {
      console.log('[FALLBACK] Triggering scheduled 30-min technical signal scan...');
      runTechnicalSignalScan().catch(console.error);
    }, 30 * 60 * 1000);
  }
  // ─── Trendlyne Intraday Screeners: scheduling & startup trigger ─────────
  const { runIntradayScreenerScan } = await import('./src/server/trendlyneScreener');
  const { trendlyneIntradayQueue } = await import('./src/server/queues');

  if (bullmqReady && trendlyneIntradayQueue) {
    console.log('[SERVER] Triggering first-time Trendlyne intraday scan via BullMQ...');
    await trendlyneIntradayQueue.add(
      'trendlyne-intraday-first-run',
      {},
      { removeOnComplete: 3, removeOnFail: 3, attempts: 1, priority: 2 },
    );
  } else {
    console.log('[SERVER] No Redis — starting first-time Trendlyne intraday sync & scan directly...');
    (async () => {
      const { syncAllScreenerStocksToDB } = await import('./src/server/trendlyneScreener');
      const { syncMoneyControlScreeners } = await import('./src/server/moneycontrolScreener');
      const { syncETnowScreeners } = await import('./src/server/etnowScreenerSync');
      
      await syncAllScreenerStocksToDB('intraday').catch(console.error);
      await syncMoneyControlScreeners('intraday').catch(console.error);
      await syncETnowScreeners('intraday').catch(console.error);
      await runIntradayScreenerScan();
    })().catch(err =>
      console.error('[SERVER] First-time Trendlyne scan error:', err.message)
    );
    // Legacy fallback: run every 15 minutes
    setInterval(async () => {
      console.log('[FALLBACK] Triggering scheduled Trendlyne intraday scan & sync...');
      const { syncAllScreenerStocksToDB } = await import('./src/server/trendlyneScreener');
      const { syncMoneyControlScreeners } = await import('./src/server/moneycontrolScreener');
      const { syncETnowScreeners } = await import('./src/server/etnowScreenerSync');
      
      await syncAllScreenerStocksToDB('intraday').catch(console.error);
      await syncMoneyControlScreeners('intraday').catch(console.error);
      await syncETnowScreeners('intraday').catch(console.error);
      runIntradayScreenerScan().catch(console.error);
    }, 15 * 60 * 1000);
  }
  // ─── ETnow screener stocks: first-time trigger ───────────────────────────
  const { getETnowStockCount, syncETnowScreeners } = await import('./src/server/etnowScreenerSync');
  const { etnowScreenerSyncQueue } = await import('./src/server/queues');
  const etnowStockCount = await getETnowStockCount();

  if (etnowStockCount === 0) {
    if (bullmqReady && etnowScreenerSyncQueue) {
      console.log('[SERVER] ETnow screener stocks empty — triggering first-time sync via BullMQ...');
      await etnowScreenerSyncQueue.add(
        'etnow-sync-first-run',
        {},
        { removeOnComplete: 3, removeOnFail: 3, attempts: 1, priority: 2 },
      );
    } else {
      console.log('[SERVER] No Redis — starting ETnow sync directly...');
      syncETnowScreeners().catch(err =>
        console.error('[SERVER] ETnow first-time sync error:', err.message)
      );
    }
  } else {
    console.log(`[SERVER] ETnow screener stocks has ${etnowStockCount} rows — skipping first-run trigger`);
  }
  // ─────────────────────────────────────────────────────────────────────────

  // No BullMQ job refreshes every 5 min, and liveQuotes.ts readers see nothing once the cache expires.
  const { startBackgroundRefresh } = await import('./src/server/liveStockData');
  startBackgroundRefresh();

  if (!bullmqReady) {
    // Fallback for daily OHLCV persistence (Mon-Fri at 4:30 PM IST / 11:00 AM UTC)
    setInterval(async () => {
      const now = new Date();
      const hours = now.getUTCHours();
      if (hours === 11) { // 11:00 AM UTC = 4:30 PM IST
        console.log('[FALLBACK] Triggering daily OHLCV persistence...');
        const { getOrRefreshAllStocks, persistTodayOHLCVData } = await import('./src/server/liveStockData');
        try {
          const stocks = await getOrRefreshAllStocks();
          await persistTodayOHLCVData(stocks);
        } catch (err: any) {
          console.error('[FALLBACK] Failed to persist daily OHLCV:', err.message);
        }
      }
    }, 60 * 60 * 1000); // Check hourly

    // Fallback for scoring: run once every 24 hours
    const { syncAndScore } = await import('./src/server/scoringService');
    setInterval(async () => {
      console.log('[FALLBACK] Triggering scheduled stock scoring...');
      await syncAndScore();
    }, 24 * 60 * 60 * 1000);

    // Fallback for MC screener sync: run every 12 hours
    setInterval(async () => {
      console.log('[FALLBACK] Triggering MoneyControl screener sync...');
      const { syncMoneyControlScreeners } = await import('./src/server/moneycontrolScreener');
      await syncMoneyControlScreeners();
    }, 12 * 60 * 60 * 1000);

    // Fallback for News Sentiment sync: run every 30 seconds
    setInterval(async () => {
      console.log('[FALLBACK] Triggering News Sentiment cycle...');
      const { runNewsSentimentCycle } = await import('./src/server/newsSentimentService');
      await runNewsSentimentCycle();
    }, 30 * 1000);

    // Trigger immediate sync on start if fallback
    syncAndScore();
    import('./src/server/moneycontrolScreener').then(m => m.syncMoneyControlScreeners());
  }

  // Real-time signal-accuracy sweep: REMOVED 2026-10-01 (restored service after it crash-looped
  // the server). Its only action was calling `updateSignalAccuracy`, a current-price snapshot
  // closer that `src/server/signals.ts` removed the same day — see the comment it left there —
  // because a signal must be closed over its VALIDITY WINDOW, not on whichever mid-session price
  // happened to print last. `signal_lifecycle.py` (AF-20261001-37) now owns closing
  // `unified_signals`, and the path-based `stuck-signal-resolver` job (AF-20261001-03) owns the
  // ones that need real resolution.
  //
  // Two reasons not to keep a shell of it. (1) Its sole remaining work would be 50 live price
  // fetches every 30s feeding nothing — real vendor quota for no decision. (2) A snapshot closer
  // is the exact defect AF-20261001-03 recorded against it: a target touched BETWEEN two price
  // observations was missed permanently, and it graded a signal closed off an intraday tick that
  // the batch graders (which use session bars) never saw.
  //
  // The keyset cursor this block carried (`symbol > last`, added 2026-10-01 for AF-20261001-03) is
  // therefore moot along with the sweep. AF-20261001-03 stays closed on its primary fix — the
  // scheduled `stuck-signal-resolver` job, which resolves by path over OHLCV bars instead.

  // JSON body parser with increased limit for large payloads (e.g. stock list sync)
  app.use(express.json({ limit: '50mb' }));
  app.use(express.urlencoded({ limit: '50mb', extended: true }));

  // Baseline security headers. Not a full helmet() setup (no CSP — this app serves Vite's
  // dev middleware and inline styles in several places, and getting a CSP wrong blind, with
  // no way to browser-test in this environment, risks breaking the app more than it protects
  // it) but these four are safe unconditionally and cost nothing.
  app.use((req, res, next) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    res.setHeader('X-Permitted-Cross-Domain-Policies', 'none');
    next();
  });

  // Scoped rate limiters for the raw (non-tRPC) routes below — /mcapi/* relays to a third party,
  // /api/export-picks spawns a Python subprocess, /api/internal/notify writes into the live SSE
  // stream. tRPC procedures aren't covered here; they already sit behind protectedProcedure/
  // adminProcedure and a blanket limiter tuned blind, with no way to load-test in this sandbox,
  // would risk throttling legitimate batched tRPC traffic more than it protects anything.
  const mcapiRateLimited = makeRateLimiter({ windowMs: 60_000, max: 60 });
  const exportPicksRateLimited = makeRateLimiter({ windowMs: 60_000, max: 5 });
  const internalNotifyRateLimited = makeRateLimiter({ windowMs: 60_000, max: 120 });

  // MoneyControl API Proxy. Nothing in this app's own frontend calls it (verified: every mcapi
  // reference elsewhere in src/ is this server's own *direct* calls to api.moneycontrol.com, not
  // a call to this local route) — so gating it costs no known caller anything, and closes what
  // was previously an open, anonymous relay any internet caller could drive against MoneyControl.
  app.all('/mcapi/*', async (req, res) => {
    if (mcapiRateLimited(req)) {
      log.warn('mcapi_rate_limited', { ip: req.socket.remoteAddress, path: req.originalUrl });
      res.status(429).json({ error: 'Too many requests' });
      return;
    }
    if (!(await isAuthorizedInternalOrUser(req))) {
      log.warn('mcapi_unauthorized', { ip: req.socket.remoteAddress, path: req.originalUrl });
      res.status(401).json({ error: 'Unauthorized' });
      return;
    }
    try {
      let path = req.originalUrl;

      // Normalize common variants of endpoints in the user request
      // 1. Fundamentals/Get Indices Details
      if (path.includes('/indices/fundamentals/get-indices-details')) {
        path = path.replace('/indices/fundamentals/get-indices-details', '/indices/get-indices-details');
      }
      
      // 2. Financial Historical Overview
      if (path.includes('/financial-historical/overview') && !path.includes('/stock/financial-historical/overview')) {
        path = path.replace('/financial-historical/overview', '/stock/financial-historical/overview');
      }

      // 3. Earning / Price / Consensus / Valuation Forecasts
      if (path.includes('/earning-forecast') && !path.includes('/stock/estimates/earning-forecast')) {
        path = path.replace('/earning-forecast', '/stock/estimates/earning-forecast');
      }
      if (path.includes('/price-forecast') && !path.includes('/stock/estimates/price-forecast')) {
        path = path.replace('/price-forecast', '/stock/estimates/price-forecast');
      }
      if (path.includes('/consensus') && !path.includes('/stock/estimates/consensus')) {
        path = path.replace('/consensus', '/stock/estimates/consensus');
      }
      if (path.includes('/valuation') && !path.includes('/stock/estimates/valuation')) {
        path = path.replace('/valuation', '/stock/estimates/valuation');
      }

      // 4. SWOT and essentials/insights
      if (path.includes('/mcapi/v1/mc-insights')) {
        path = path.replace('/mcapi/v1/mc-insights', '/mcapi/v1/extdata/mc-insights');
      }
      if (path.includes('/mcapi/v1/mc-essentials')) {
        path = path.replace('/mcapi/v1/mc-essentials', '/mcapi/v1/extdata/mc-essentials');
      }

      // 5. Normalize v1/stock/extdata/v2 -> extdata/v2 (newer, more stable API)
      if (path.includes('/mcapi/v1/stock/extdata/v2/')) {
        path = path.replace('/mcapi/v1/stock/extdata/v2/', '/mcapi/extdata/v2/');
      }

      // 6. Normalize mc-insights 422 error by rewriting /mcapi/v1/extdata/mc-insights with deviceType/appVersion to v2
      // (MoneyControl's v1 insights endpoint returns 422 if deviceType/appVersion query params are present, but v2 supports them)
      if (path.includes('/mcapi/v1/extdata/mc-insights') && (path.includes('deviceType') || path.includes('appVersion'))) {
        path = path.replace('/mcapi/v1/extdata/mc-insights', '/mcapi/extdata/v2/mc-insights');
      }

      const targetUrl = `https://api.moneycontrol.com${path}`;
      
      const response = await fetch(targetUrl, {
        method: req.method,
        headers: {
          'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
          'Accept': 'application/json, text/plain, */*',
          'Referer': 'https://www.moneycontrol.com/'
        },
        signal: AbortSignal.timeout(15000)
      });

      if (!response.ok) {
        res.status(response.status).send(await response.text());
        return;
      }

      const contentType = response.headers.get('content-type') || '';
      res.setHeader('Content-Type', contentType);
      
      if (contentType.includes('application/json')) {
        const json = await response.json();
        res.json(json);
      } else {
        const text = await response.text();
        res.send(text);
      }
    } catch (error: any) {
      console.error(`Error proxying to MoneyControl API: ${req.originalUrl}`, error);
      res.status(500).json({ error: error?.message || 'Failed to fetch from MoneyControl API' });
    }
  });

  registerAuthRoutes(app);

  // tRPC middleware
  app.use(
    "/api/trpc",
    trpcExpress.createExpressMiddleware({
      router: appRouter,
      createContext,
    })
  );

  // Export picks endpoint — returns portfolio JSON for a given strategy and can run backtest.
  // Called by the ExportPortfolioView.tsx widget (a logged-in user, in principle — token gate
  // below) and by scripts/dump_picks.js (a local CLI script hitting localhost, which the
  // loopback branch of isAuthorizedInternalOrUser covers with no changes needed on its side).
  // runBacktest:true spawns a Python subprocess, so this previously being open to anyone on the
  // internet with no auth was a real resource-exhaustion vector, not just a data-leak one.
  app.post('/api/export-picks', async (req, res) => {
    if (exportPicksRateLimited(req)) {
      log.warn('export_picks_rate_limited', { ip: req.socket.remoteAddress });
      res.status(429).json({ success: false, error: 'Too many requests' });
      return;
    }
    if (!(await isAuthorizedInternalOrUser(req))) {
      log.warn('export_picks_unauthorized', { ip: req.socket.remoteAddress });
      res.status(401).json({ success: false, error: 'Unauthorized' });
      return;
    }
    try {
      const {
        strategy = 'composite',
        limit = 20,
        riskModel = 'risk_parity',
        start,
        end,
        horizon = 15,
        minScore = 0,
        runBacktest = false,
      } = req.body || {};

      const { getStrategyStocks } = await import('./src/server/quantScoringService');
      const portfolioModule = await import('./src/server/portfolio');
      const rows = await Promise.resolve(getStrategyStocks(strategy, limit, {}));
      const symbols = rows.map((r: any) => r.symbol).slice(0, limit);
      let picks: any;
      if (riskModel === 'equal') {
        const w = 1 / Math.max(1, symbols.length);
        picks = symbols.map((s: string) => ({ symbol: s, weight: w }));
      } else {
        picks = await Promise.resolve(portfolioModule.default.buildRiskParityWeights(symbols, 90));
      }

      const result: any = { success: true, strategy, limit, riskModel, picks };

      if (runBacktest) {
        // Per-request filename — was a single static 'picks_export_tmp.json' shared by every
        // caller, so two concurrent runBacktest requests could interleave writes/reads of each
        // other's symbol list, and a crash mid-request left debris the next request would
        // (incorrectly) consume.
        const tmp = require('path').join(process.cwd(), `picks_export_tmp_${randomUUID()}.json`);
        const fs = require('fs');
        fs.writeFileSync(tmp, JSON.stringify(symbols));

        // Determine python executable
        const isWin = process.platform === 'win32';
        const py = isWin ? 'backend-python\\venv\\Scripts\\python.exe' : 'backend-python/venv/bin/python';
        const { spawn } = require('child_process');
        const args = ['scripts/run_portfolio_backtest.py', '--symbols-file', tmp, '--start', (start || ''), '--end', (end || ''), '--horizon', String(horizon), '--name', `export_run_${Date.now()}`];
        // Filter out empty start/end
        const cleanArgs = args.filter(a => a !== '');

        const child = spawn(py, cleanArgs, { cwd: process.cwd() });
        let stdout = '';
        let stderr = '';
        child.stdout.on('data', (d: Buffer) => { stdout += d.toString(); });
        child.stderr.on('data', (d: Buffer) => { stderr += d.toString(); });

        const exitCode: number = await new Promise((resolve) => {
          child.on('close', (code: number) => resolve(code ?? 0));
        });

        // Attempt to extract the final JSON object from stdout
        let btStats: any = null;
        try {
          const lastBrace = stdout.lastIndexOf('{');
          if (lastBrace !== -1) {
            const candidate = stdout.slice(lastBrace);
            btStats = JSON.parse(candidate);
          }
        } catch (e) {
          try {
            // fallback: look for the last JSON-looking block
            const match = stdout.match(/\{[\s\S]*\}$/);
            if (match) btStats = JSON.parse(match[0]);
          } catch (e2) {
            btStats = { error: 'Failed to parse backtester output', stdout, stderr };
          }
        }

        // Remove temp file
        try { fs.unlinkSync(tmp); } catch (e) { /* ignore */ }

        result.backtest = { exitCode, stdoutSnippet: stdout.slice(-2000), stderrSnippet: stderr.slice(-2000), stats: btStats };
      }

      res.json(result);
    } catch (err: any) {
      console.error('/api/export-picks error', err?.message || err);
      res.status(500).json({ success: false, error: err?.message || String(err) });
    }
  });

  // Health check
  app.get("/api/health", (req, res) => {
    res.json({ status: "ok", timestamp: new Date().toISOString() });
  });

  // SSE and Webhook for Alerts
  const { sseHandler, broadcastAlert } = await import('./src/server/sse');
  app.get("/api/stream", sseHandler);
  app.get("/api/heatcharting/nifty50", handleHeatChartingNifty50);
  app.get("/api/heatcharting/history", handleHeatChartingHistory);
  app.get("/api/heatcharting/status", handleHeatChartingStatus);
  // Genuinely internal: only strategy_optimizer.py and scoring_engine.py call this, both via
  // http://127.0.0.1:3000 on the same host. Was reachable from the internet with no check at
  // all despite the name — any caller could inject a fabricated alert into every connected
  // browser's live SSE stream. isAuthorizedInternalCaller requires the real TCP peer to be
  // loopback (not spoofable via a forwarded-for header) and, if INTERNAL_API_SECRET is set,
  // also a matching x-internal-secret header.
  app.post("/api/internal/notify", (req, res) => {
    if (internalNotifyRateLimited(req)) {
      log.warn('internal_notify_rate_limited', { ip: req.socket.remoteAddress });
      res.status(429).json({ success: false, error: 'Too many requests' });
      return;
    }
    if (!isAuthorizedInternalCaller(req)) {
      // A non-loopback caller here means someone off this host tried to inject an alert into
      // the live SSE stream every connected browser is subscribed to -- worth a distinct event
      // name from the two rate-limit cases above, since this one specifically means the P0
      // auth gate is doing its job against a real attempt, not just noisy traffic.
      log.warn('internal_notify_forbidden', { ip: req.socket.remoteAddress });
      res.status(403).json({ success: false, error: 'Forbidden' });
      return;
    }
    broadcastAlert(req.body);
    res.json({ success: true });
  });

  // Must come after all routes, before the Vite/static-file catch-alls -- no-op without
  // SENTRY_DSN (sentryEnabled() guards it so an unconfigured Sentry client never intercepts
  // Express's default error handling).
  if (sentryEnabled()) {
    Sentry.setupExpressErrorHandler(app);
  }

  const distPath = path.join(process.cwd(), "dist");
  const frontend = chooseFrontendMode(distPath);
  if (frontend.warning) log.error(`[FRONTEND] ${frontend.warning}`);
  if (frontend.mode === "build") {
    mountBuiltFrontend(app, distPath);
  } else {
    // Imported here so the built mode never loads Vite or its file watcher.
    const { createServer: createViteServer } = await import("vite");
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  }
  console.log(`[FRONTEND] serving ${frontend.mode === "build" ? "the published build in dist/" : "the working tree through Vite"}`);

  // PHASE 3.2: Create HTTP server and attach WebSocket service
  const httpServer = createHttpServer(app);
  wsSignalService.initialize(httpServer);
  wsSignalService.setSnapshotProvider(fetchPicksSnapshot);
  startHeatChartingBridge({ nifty50: true });

  // A failed bind MUST be handled here. Without a server 'error' listener, Node escalates
  // EADDRINUSE to an uncaughtException; and because this server initializes Redis/BullMQ/
  // jobs BEFORE listen(), each doomed boot lives ~20s -- longer than pm2's min_uptime (10s)
  // -- so pm2 counts every crash as a "stable" start and restarts FOREVER. Measured live
  // 2026-08-25: ↺233 restarts against a leaked tsx worker from a previous pm2 generation
  // that still held port 3000 (on Windows, killing the pm2 fork wrapper does not reliably
  // reap its tsx grandchild). Exit immediately with the actual cause instead of a bare
  // EADDRINUSE stack trace per boot.
  httpServer.on("error", (err: NodeJS.ErrnoException) => {
    if (err.code === "EADDRINUSE") {
      console.error(
        `[SERVER] FATAL: port ${PORT} is already in use -- another instance or a leaked ` +
        `worker from a previous restart is still listening. Find it with ` +
        `"netstat -ano | findstr :${PORT}", kill that PID tree (taskkill /F /T /PID <pid>), ` +
        `or "pm2 stop bharat-server" first, then start again.`
      );
    }
    process.exit(1);
  });

  httpServer.listen(PORT, "0.0.0.0", () => {
    console.log(`🚀 Server running on http://localhost:${PORT}`);
    console.log(`📡 WebSocket signals available on ws://localhost:${PORT}/signals`);
    startExternalHeartbeat();
    startMemoryLog();
  });
}

startServer().catch((error) => {
  log.error("Failed to start server", { error: error?.message || String(error), stack: error?.stack });
  process.exit(1);
});

// Graceful shutdown — close BullMQ workers before exiting
for (const sig of ['SIGTERM', 'SIGINT'] as NodeJS.Signals[]) {
  process.on(sig, async () => {
    console.log(`[SERVER] ${sig} received, shutting down services...`);
    stopHeatChartingBridge();
    wsSignalService.shutdown();  // PHASE 3.2: Shutdown WebSocket
    await shutdownQueues();
    await stopRedis();
    process.exit(0);
  });
}
