import { LIVE_META_KEY } from "./liveQuotes";
import { MarketData } from "../services/marketService";
import { getAllStocks, getStockMapping } from "./stockMapping";
import { mcFetchJson } from "./mcApiService";
import { nseStocksData } from "../data/nseStocks";
import { cacheGet, cacheSet } from "./cacheService";
import { dbAll, dbRun } from "./dbAsync";
import { bulkUpsert, rowGroups } from "./dbBulk";
import { isMarketOpen } from "./marketStatusService";
import { persistIntradayBreadth } from "./intradayBreadth";
import { yahooQuoteUrl } from "./yahooQuoteUrl";

// ─── Symbol & name resolution ─────────────────────────────────────────────────

/** Combined NSE symbols: computed once at module load — avoids re-allocation on every refresh. */
const ALL_NSE_SYMBOLS: string[] = (() => {
  const stocklistSymbols = getAllStocks().map((s) => s.symbol);
  const nseSymbols = nseStocksData.map((s) => s.symbol);
  return [...new Set([...stocklistSymbols, ...nseSymbols])];
})();

/** O(1) lookup map for the 180-stock list — used by MC/Finnhub quote fetchers. */
const _stocklistMap = new Map(getAllStocks().map((s) => [s.symbol, s]));

const _nameMap: Map<string, string> = (() => {
  const m = new Map<string, string>();
  for (const s of nseStocksData) m.set(s.symbol, s.name);
  for (const s of getAllStocks()) m.set(s.symbol, s.name);
  return m;
})();

const _sectorMap: Map<string, string> = (() => {
  const m = new Map<string, string>();
  for (const s of nseStocksData)
    if (s.sector && s.sector !== "Unknown") m.set(s.symbol, s.sector);
  return m;
})();

// ─── Yahoo Finance session variables ─────────────────────────────────────────
let yfCookie: string | null = null;
let yfCrumb: string | null = null;
let lastHandshakeTime = 0;

let yfHandshakeInFlight: Promise<{ cookie: string; crumb: string } | null> | null = null;

async function ensureYahooFinanceSession(): Promise<{ cookie: string; crumb: string } | null> {
  const now = Date.now();
  if (yfCookie && yfCrumb && now - lastHandshakeTime < 3600000) {
    return { cookie: yfCookie, crumb: yfCrumb };
  }
  // Deduplicate concurrent callers — only one handshake at a time
  if (yfHandshakeInFlight) return yfHandshakeInFlight;

  yfHandshakeInFlight = (async () => {
    const headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    };

    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const resCookie = await fetchWithTimeout("https://fc.yahoo.com", { headers });
        const setCookieHeaders = resCookie.headers.getSetCookie();
        const cookies = setCookieHeaders.map((c: string) => c.split(';')[0]).join('; ');

        if (!cookies) {
          console.warn(`[LIVE DATA] YF handshake attempt ${attempt}: no cookies from fc.yahoo.com`);
          if (attempt < 3) await new Promise(r => setTimeout(r, 1000 * attempt));
          continue;
        }

        const resCrumb = await fetchWithTimeout("https://query2.finance.yahoo.com/v1/test/getcrumb", {
          headers: { ...headers, Cookie: cookies },
        });
        const crumb = (await resCrumb.text()).trim();

        if (resCrumb.status !== 200 || !crumb) {
          console.warn(`[LIVE DATA] YF handshake attempt ${attempt}: getcrumb status ${resCrumb.status}`);
          if (attempt < 3) await new Promise(r => setTimeout(r, 1000 * attempt));
          continue;
        }

        yfCookie = cookies;
        yfCrumb = crumb;
        lastHandshakeTime = Date.now();
        console.log(`[LIVE DATA] Yahoo Finance handshake OK (attempt ${attempt})`);
        return { cookie: yfCookie, crumb: yfCrumb };
      } catch (err: any) {
        console.error(`[LIVE DATA] YF handshake attempt ${attempt} error:`, err.message);
        if (attempt < 3) await new Promise(r => setTimeout(r, 1000 * attempt));
      }
    }
    // Return stale session if we have one rather than null
    if (yfCookie && yfCrumb) {
      console.warn("[LIVE DATA] YF handshake failed — reusing stale session");
      return { cookie: yfCookie, crumb: yfCrumb };
    }
    return null;
  })().finally(() => { yfHandshakeInFlight = null; });

  return yfHandshakeInFlight;
}

// ─── Yahoo Finance batch fetch (v7) ──────────────────────────────────────────

const BATCH_SIZE = 50;
const BATCH_CONCURRENCY = 8;
const QUOTE_FETCH_TIMEOUT_MS = Number(process.env.QUOTE_FETCH_TIMEOUT_MS ?? 8000);
const MAX_INDIVIDUAL_FALLBACKS = Number(process.env.MAX_INDIVIDUAL_FALLBACKS ?? 250);

// ─── Pacing + circuit breaker (avoid Yahoo throttling / ban) ──────────────────
const BATCH_GROUP_DELAY_MS = Number(process.env.YF_BATCH_GROUP_DELAY_MS ?? 250);
const YF_CIRCUIT_COOLDOWN_MS = Number(process.env.YF_CIRCUIT_COOLDOWN_MS ?? 5 * 60_000);
const YF_TRIP_FAIL_RATE = 0.5;   // trip if >50% of batches in a refresh fail
let yfCircuitOpenUntil = 0;
const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
/** base..2*base ms — spreads bursts so we don't hammer Yahoo on a fixed cadence. */
const jitter = (base: number) => base + Math.floor(Math.random() * base);

async function fetchWithTimeout(url: string, init: RequestInit = {}): Promise<Response> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), QUOTE_FETCH_TIMEOUT_MS);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(timeout);
  }
}

export async function fetchBatchYahooFinance(
  symbols: string[],
  retriedAfter401 = false,
): Promise<Map<string, MarketData>> {
  const session = await ensureYahooFinanceSession();
  const requestHeaders: Record<string, string> = {
    "User-Agent":
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    Accept: "application/json",
  };
  if (session) {
    requestHeaders["Cookie"] = session.cookie;
  }

  const url = yahooQuoteUrl(symbols, {
    crumb: session?.crumb,
    fields:
      'regularMarketPrice,regularMarketChange,regularMarketChangePercent,' +
      'regularMarketVolume,regularMarketDayHigh,regularMarketDayLow,' +
      'regularMarketOpen,regularMarketPreviousClose,fiftyTwoWeekHigh,fiftyTwoWeekLow',
  });

  const response = await fetchWithTimeout(url, {
    headers: requestHeaders,
  });

  if (response.status === 401 && !retriedAfter401) {
    // The cookie/crumb pair is dead (or the handshake timed out and we sent no crumb). Drop it
    // only if no concurrent batch already replaced it, re-handshake (deduplicated) and retry once.
    if (!session || yfCrumb === session.crumb) {
      yfCookie = null;
      yfCrumb = null;
    }
    return fetchBatchYahooFinance(symbols, true);
  }

  if (!response.ok) {
    console.error(`[LIVE DATA] Yahoo Finance batch fetch failed with status ${response.status}`);
    return new Map();
  }

  const data = await response.json();
  const quotes: any[] = data.quoteResponse?.result ?? [];
  const result = new Map<string, MarketData>();

  for (const q of quotes) {
    const nseSymbol = (q.symbol as string).replace(/\.(NS|BO)$/, "");
    const name = _nameMap.get(nseSymbol) || nseSymbol;

    // A quote with no price is not a quote. Yahoo returns regularMarketPrice: null for
    // delisted/suspended names and for instruments it cannot price, and the old
    // `?? 0` wrote that straight into MarketData as a real ₹0.00 -- which then read as a
    // genuine price to every consumer (valuation, option-chain moneyness, breadth). Skip
    // the symbol instead: the caller counts it in `missed` and tries the per-symbol
    // fallback, and if that also has no price the symbol is simply absent, so consumers
    // fall back to their own last-known value rather than to a fabricated zero.
    const rawPrice = q.regularMarketPrice;
    if (rawPrice == null || !Number.isFinite(rawPrice) || rawPrice <= 0) continue;

    const price: number = rawPrice;
    const prevClose: number = q.regularMarketPreviousClose ?? 0;
    const change: number = q.regularMarketChange ?? price - prevClose;
    const changePct: number = q.regularMarketChangePercent ?? 0;

    result.set(nseSymbol, {
      symbol: nseSymbol,
      name,
      price: Number(price.toFixed(2)),
      change: Number(change.toFixed(2)),
      changePct: Number(changePct.toFixed(2)),
      volume: formatVolume(q.regularMarketVolume ?? 0),
      high: q.regularMarketDayHigh ?? 0,
      low: q.regularMarketDayLow ?? 0,
      open: q.regularMarketOpen ?? 0,
      prevClose: Number(prevClose.toFixed(2)),
      high52w: q.fiftyTwoWeekHigh ?? undefined,
      low52w: q.fiftyTwoWeekLow ?? undefined,
      sector: _sectorMap.get(nseSymbol),
    });
  }

  return result;
}

// ─── Yahoo Finance per-symbol fallback (v8 chart) ────────────────────────────

async function fetchStockQuoteYahooFinance(
  symbol: string,
): Promise<MarketData | null> {
  try {
    const name = _nameMap.get(symbol) || symbol;

    const url = `https://query1.finance.yahoo.com/v8/finance/chart/${symbol}.NS?interval=1d&range=1d`;
    const response = await fetchWithTimeout(url, {
      headers: {
        "User-Agent":
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        Accept: "application/json",
      },
    });

    if (!response.ok) return null;

    const data = await response.json();
    const result = data.chart?.result?.[0];
    if (!result) return null;

    const meta = result.meta;
    // Same rule as the batch path: no price means no quote. Returning null is already part
    // of this function's contract (it does so for a non-ok response and a missing result),
    // so an unpriceable instrument propagates as "absent" instead of as ₹0.00.
    const rawPrice = meta.regularMarketPrice;
    if (rawPrice == null || !Number.isFinite(rawPrice) || rawPrice <= 0) return null;

    const price: number = rawPrice;
    const prevClose: number =
      meta.chartPreviousClose ?? meta.previousClose ?? 0;
    const change = price - prevClose;
    const changePct = prevClose > 0 ? (change / prevClose) * 100 : 0;
    const volumeArr: number[] = result.indicators?.quote?.[0]?.volume ?? [];
    const volume =
      volumeArr.length > 0 ? (volumeArr[volumeArr.length - 1] ?? 0) : 0;

    return {
      symbol,
      name,
      price: Number(price.toFixed(2)),
      change: Number(change.toFixed(2)),
      changePct: Number(changePct.toFixed(2)),
      volume: formatVolume(volume),
      high: meta.regularMarketDayHigh ?? 0,
      low: meta.regularMarketDayLow ?? 0,
      open: meta.regularMarketOpen ?? 0,
      prevClose: Number(prevClose.toFixed(2)),
    };
  } catch {
    return null;
  }
}

// ─── MoneyControl (secondary, kept for stocklist stocks only) ─────────────────

export async function fetchStockQuoteMoneyControl(
  symbol: string,
  retries: number = 3,
): Promise<MarketData | null> {
  const stockMapping = _stocklistMap.get(symbol);
  if (!stockMapping) return null;

  const url = `https://www.moneycontrol.com/mcapi/v1/quote/${stockMapping.mcsymbol}`;
  const data = await mcFetchJson(url, retries, symbol);

  const quote = data?.data?.quote;
  if (!quote) return null;

  // Same rule as the Yahoo paths above: an unpriceable quote is not a quote. The old
  // `?? 0` published ₹0.00 as a real price, which downstream valuation, option-chain
  // moneyness and breadth all read as genuine. Returning null is already this function's
  // contract, so the caller simply falls through to the next source in the chain.
  const rawPrice = quote.ltPrice ?? quote.lastPrice;
  if (rawPrice == null || !Number.isFinite(rawPrice) || rawPrice <= 0) return null;

  const price: number = rawPrice;
  const prevClose: number = quote.previousPrice ?? quote.prevClose ?? 0;
  const change = price - prevClose;
  const changePct = prevClose > 0 ? (change / prevClose) * 100 : 0;

  return {
    symbol,
    name: stockMapping.name,
    price: Number(price.toFixed(2)),
    change: Number(change.toFixed(2)),
    changePct: Number(changePct.toFixed(2)),
    volume: formatVolume(quote.totalTradedVolume ?? 0),
    high: quote.highPrice ?? quote.high ?? 0,
    low: quote.lowPrice ?? quote.low ?? 0,
    open: quote.openPrice ?? quote.open ?? 0,
    prevClose: Number(prevClose.toFixed(2)),
  };
}

// ─── Finnhub (tertiary, requires env var) ────────────────────────────────────

export async function fetchStockQuoteFinnhub(
  symbol: string,
): Promise<MarketData | null> {
  try {
    const apiKey = process.env.FINNHUB_API_KEY;
    if (!apiKey) return null;

    const name = _nameMap.get(symbol) || symbol;

    const url = `https://finnhub.io/api/v1/quote?symbol=${symbol}.NS&token=${apiKey}`;
    const response = await fetch(url);
    if (!response.ok) return null;

    const data = await response.json();
    // Finnhub returns c: 0 for an unpriced/unlisted symbol. Treat that as "no quote" rather
    // than publishing ₹0.00 -- same class as the Yahoo `?? 0` fix in the batch path above,
    // and `null` is already this function's documented return for an unavailable quote.
    const rawPrice = data.c;
    if (rawPrice == null || !Number.isFinite(rawPrice) || rawPrice <= 0) return null;

    const price: number = rawPrice;
    const prevClose: number = data.pc ?? 0;

    return {
      symbol,
      name,
      price,
      change: Number((price - prevClose).toFixed(2)),
      changePct:
        prevClose > 0
          ? Number((((price - prevClose) / prevClose) * 100).toFixed(2))
          : 0,
      volume: formatVolume(0),
      high: data.h ?? 0,
      low: data.l ?? 0,
      open: data.o ?? 0,
      prevClose,
    };
  } catch {
    return null;
  }
}

// ─── Parallel bulk fetch ──────────────────────────────────────────────────────

export async function fetchAllLiveStocks(): Promise<MarketData[]> {
  const allSymbols = ALL_NSE_SYMBOLS;

  // Circuit breaker: if Yahoo recently failed en masse, skip this refresh entirely so
  // the caller keeps serving the existing cache/mirror instead of hammering a throttled host.
  if (Date.now() < yfCircuitOpenUntil) {
    const secs = Math.ceil((yfCircuitOpenUntil - Date.now()) / 1000);
    console.warn(`[LIVE DATA] Yahoo circuit OPEN (${secs}s left) — skipping refresh, serving cache.`);
    return [];
  }

  console.log(
    `[LIVE DATA] Fetching ${allSymbols.length} NSE stocks via Yahoo Finance (parallel batches)...`,
  );

  const collected = new Map<string, MarketData>();

  // Split into chunks of 50, run BATCH_CONCURRENCY at a time
  const chunks: string[][] = [];
  for (let i = 0; i < allSymbols.length; i += BATCH_SIZE) {
    chunks.push(allSymbols.slice(i, i + BATCH_SIZE));
  }

  let batchFailures = 0;
  for (let i = 0; i < chunks.length; i += BATCH_CONCURRENCY) {
    const group = chunks.slice(i, i + BATCH_CONCURRENCY);
    const groupResults = await Promise.allSettled(
      group.map((batch) => fetchBatchYahooFinance(batch)),
    );
    for (const r of groupResults) {
      if (r.status === "fulfilled") {
        r.value.forEach((v, k) => collected.set(k, v));
      } else {
        batchFailures++;
        console.error(
          `[LIVE DATA] Batch group ${i / BATCH_CONCURRENCY + 1} had failure:`,
          r.reason,
        );
      }
    }
    // Jittered pause between groups so we don't fire ~50 requests on a fixed cadence.
    if (i + BATCH_CONCURRENCY < chunks.length) await sleep(jitter(BATCH_GROUP_DELAY_MS));
  }

  // Trip the breaker if a large fraction of batches failed (likely throttled/banned).
  if (chunks.length > 0 && batchFailures / chunks.length > YF_TRIP_FAIL_RATE) {
    yfCircuitOpenUntil = Date.now() + YF_CIRCUIT_COOLDOWN_MS;
    console.warn(
      `[LIVE DATA] ${batchFailures}/${chunks.length} batches failed — tripping Yahoo circuit for ${YF_CIRCUIT_COOLDOWN_MS / 1000}s.`,
    );
  }

  // Per-symbol YF v8 fallback for symbols the batch missed
  const missed = allSymbols.filter((s) => !collected.has(s));
  if (missed.length > 0 && collected.size > 0 && missed.length <= MAX_INDIVIDUAL_FALLBACKS) {
    console.log(
      `[LIVE DATA] Retrying ${missed.length} missed symbols individually...`,
    );
    const fallbacks = await Promise.allSettled(
      missed.map((s) => fetchStockQuoteYahooFinance(s)),
    );
    fallbacks.forEach((r) => {
      if (r.status === "fulfilled" && r.value) {
        collected.set(r.value.symbol, r.value);
      }
    });
  } else if (missed.length > MAX_INDIVIDUAL_FALLBACKS || (missed.length > 0 && collected.size === 0)) {
    console.warn(
      `[LIVE DATA] Skipping individual fallback for ${missed.length} symbols after weak/failed batch fetch.`,
    );
  }

  // MoneyControl last-resort removed to prevent API rate limits (503s) and blocking the global mcSemaphore.
  // Missing symbols will be fetched on-demand when visible via getLiveQuotesBatch.

  await ensureDbMappings();
  const results = Array.from(collected.values()).map(enrichMarketData);
  console.log(
    `[LIVE DATA] Successfully fetched ${results.length}/${allSymbols.length} stock quotes`,
  );
  return results;
}

// ─── Cache keys ───────────────────────────────────────────────────────────────

const BULK_CACHE_KEY = "live-stocks-bulk";
const PER_SYMBOL_TTL = 30; // seconds
const BULK_TTL = 5 * 60; // 5 minutes
const BULK_REFRESH_INTERVAL = BULK_TTL * 1000;

// intraday_regime.py consumes breadth every 15 min and its staleness guard is 20 min.
// Throttling the DB write to match avoids storing 3× more snapshots than the consumer
// can ever use, without affecting the live regime nowcast.
const BREADTH_CAPTURE_INTERVAL_MS = 15 * 60 * 1000; // 15 min
let lastBreadthCaptureTime = 0;

// In-memory mirror of bulk data for O(1) symbol lookups (avoids deserialising
// the full ~2000-entry JSON blob from Redis on every quote request).
let bulkMirror: Map<string, MarketData> = new Map();
let lastBulkFetchTime = 0;

// ─── Background refresh task ─────────────────────────────────────────────────

let refreshRunning = false;
let hasFetchedOnce = false;

/** Drops names NSE has removed: their vendor quotes are frozen or rebased (MITTAL led Gainers at +900%). Fails open. */
export async function dropUnlisted(quotes: MarketData[]): Promise<MarketData[]> {
  try {
    const gone = new Set((await dbAll<{ symbol: string }>(
      `SELECT symbol FROM nse_stocks
        WHERE status = 'DELISTED' OR (status = 'INACTIVE' AND admission_reason = 'absent_from_official_nse_equity_master')`,
    )).map((r) => r.symbol));
    return quotes.filter((q) => !gone.has(q.symbol));
  } catch {
    return quotes;
  }
}

/**
 * On a bonus or split ex-date some vendors keep the pre-action close as prevClose (SBCL, 2:1 bonus
 * 2026-12-24, showed -66.93%). A move beyond NSE's widest band (20%) with such an action in the last
 * week is recomputed from the stored, adjusted close before the ex-date. Fails open.
 */
export async function rebaseExDatePrevClose(quotes: MarketData[]): Promise<MarketData[]> {
  const BAND_PCT = 20;
  const wide = quotes.filter((q) => Math.abs(q.changePct) > BAND_PCT).map((q) => q.symbol);
  if (!wide.length) return quotes;
  try {
    const rows = await dbAll<{ symbol: string; prev_close: unknown }>(`
      SELECT ca.symbol,
             (SELECT o.close FROM stock_ohlcv o
               WHERE o.symbol = ca.symbol AND o.date < ca.ex_date AND o.date >= ca.ex_date - 15
                 AND COALESCE(o.is_suspect, 0) = 0
               ORDER BY o.date DESC LIMIT 1) AS prev_close
        FROM corporate_actions ca
       WHERE ca.symbol IN (${wide.map(() => '?').join(',')})
         AND upper(ca.action_type) IN ('BONUS', 'SPLIT')
         AND ca.ex_date BETWEEN current_date - 7 AND current_date`, wide);
    const prev = new Map(rows.map((r) => [r.symbol, Number(r.prev_close)]));
    return quotes.map((q) => {
      const p = prev.get(q.symbol);
      if (!p || !Number.isFinite(p) || p <= 0) return q;
      const changePct = ((q.price - p) / p) * 100;
      if (Math.abs(changePct) > BAND_PCT) return q;
      return { ...q, prevClose: Number(p.toFixed(2)), change: Number((q.price - p).toFixed(2)), changePct: Number(changePct.toFixed(2)) };
    });
  } catch {
    return quotes;
  }
}

async function runBulkRefresh(): Promise<void> {
  if (refreshRunning) return;

  const marketOpen = await isMarketOpen();

  // If market is closed and we already have data, skip fetching to reduce load
  if (!marketOpen && hasFetchedOnce) {
    console.log("[LIVE DATA] Market is closed. Skipping background refresh.");
    return;
  }

  refreshRunning = true;
  try {
    const freshData = await rebaseExDatePrevClose(await dropUnlisted(await fetchAllLiveStocks()));
    if (freshData.length === 0) {
      console.warn("[LIVE DATA] Refresh returned no quotes; keeping existing cache/mirror.");
      return;
    }

    bulkMirror = new Map(freshData.map((s) => [s.symbol, s]));
    lastBulkFetchTime = Date.now();
    // A timed-out batch group leaves hundreds of names out; after the close only an incomplete
    // refresh is worth repeating (AF-20261224-64).
    hasFetchedOnce = freshData.length >= ALL_NSE_SYMBOLS.length * 0.95;

    // Intraday breadth nowcast — throttled to every 15 min even though the quote refresh
    // runs every 5 min. intraday_regime.py only consumes breadth every 15 min (20-min
    // staleness tolerance), so writing every 5 min just triples the snapshot table growth
    // with no benefit to the downstream regime label.
    const now = Date.now();
    if (marketOpen && now - lastBreadthCaptureTime >= BREADTH_CAPTURE_INTERVAL_MS) {
      lastBreadthCaptureTime = now;
      persistIntradayBreadth(freshData).catch((err) =>
        console.warn("[LIVE DATA] intraday breadth snapshot failed:", err?.message ?? err),
      );
    }

    // If market closed, cache for a long time (until next open approx), else standard TTL
    // +60s so the key outlives the next refresh, which writes only after its fetch completes.
    const ttl = marketOpen ? BULK_TTL + 60 : 12 * 60 * 60; // 12 hours when closed
    await cacheSet(BULK_CACHE_KEY, freshData, ttl);
    // When this snapshot was taken and whether the session was live, so a reader can tell
    // today's session high/low from a pre-open read of yesterday's (liveQuotes.ts, planGuard.ts).
    await cacheSet(LIVE_META_KEY, { asOf: new Date().toISOString(), marketOpen }, ttl);

    console.log(
      `[LIVE DATA] Background refresh complete: ${freshData.length} stocks cached (TTL: ${ttl}s)`,
    );
  } catch (err) {
    console.error("[LIVE DATA] Background refresh failed:", err);
  } finally {
    refreshRunning = false;
  }
}

/** Start the periodic background refresh. Call once on server start. */
export function startBackgroundRefresh(): void {
  // Kick off an immediate refresh, then repeat on interval.
  runBulkRefresh();
  const _handle = setInterval(runBulkRefresh, BULK_REFRESH_INTERVAL);
  _handle.unref?.(); // don't block process exit in test/shutdown scenarios
  console.log(
    `[LIVE DATA] Background refresh started (every ${BULK_TTL / 60} min)`,
  );
}

// ─── Per-symbol cache (Redis / in-memory, 30-sec TTL) ────────────────────────

export async function fetchStockDataWithCache(
  symbol: string,
): Promise<MarketData | null> {
  const perKey = `live-stock:${symbol}`;

  // 1. Per-symbol short-lived cache
  const cached = await cacheGet<MarketData>(perKey);
  if (cached) return cached;

  // 2. Bulk mirror (populated by background refresh)
  if (bulkMirror.has(symbol)) return bulkMirror.get(symbol)!;

  // 3. Try to hydrate bulk mirror from Redis/memory cache
  if (bulkMirror.size === 0) {
    const bulk = await cacheGet<MarketData[]>(BULK_CACHE_KEY);
    if (bulk && bulk.length > 0) {
      bulkMirror = new Map(bulk.map((s) => [s.symbol, s]));
      if (bulkMirror.has(symbol)) return bulkMirror.get(symbol)!;
    }
  }

  // 4. Individual fetch as last resort
  let quoteData = await fetchStockQuoteYahooFinance(symbol);
  if (!quoteData) quoteData = await fetchStockQuoteMoneyControl(symbol, 1);
  if (!quoteData && process.env.FINNHUB_API_KEY)
    quoteData = await fetchStockQuoteFinnhub(symbol);

  if (quoteData) {
    await ensureDbMappings();
    quoteData = enrichMarketData(quoteData);
    await cacheSet(perKey, quoteData, PER_SYMBOL_TTL);
  }

  return quoteData;
}

// ─── Bulk accessor (used by getLiveStocks route) ──────────────────────────────

export async function getOrRefreshAllStocks(): Promise<MarketData[]> {
  const now = Date.now();

  // Serve from in-process mirror if still fresh
  if (bulkMirror.size > 0 && now - lastBulkFetchTime < BULK_REFRESH_INTERVAL) {
    return Array.from(bulkMirror.values());
  }

  // Try Redis / memory cache
  const cached = await cacheGet<MarketData[]>(BULK_CACHE_KEY);
  if (cached && cached.length > 0) {
    bulkMirror = new Map(cached.map((s) => [s.symbol, s]));
    lastBulkFetchTime = now;
    return cached;
  }

  // Synchronous refresh (only happens on cold start before background task runs)
  await runBulkRefresh();
  return Array.from(bulkMirror.values());
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function formatVolume(volume: number): string {
  if (volume >= 1_000_000) return (volume / 1_000_000).toFixed(1) + "M";
  if (volume >= 1_000) return (volume / 1_000).toFixed(1) + "K";
  return volume.toString();
}

// ─── DB Mappings Cache ───────────────────────────────────────────────────────
let dbMappingsCache: Map<string, { mcsymbol: string | null; tlid: string | null; tlname: string | null }> | null = null;
let dbMappingsLoading: Promise<void> | null = null;  // singleton guard against concurrent init

async function ensureDbMappings() {
  if (dbMappingsCache) return;
  // If a load is already in-flight, wait for it instead of firing another DB query
  if (dbMappingsLoading) return dbMappingsLoading;
  dbMappingsLoading = (async () => {
    try {
      const rows = await dbAll<any>('SELECT symbol, mcsymbol, tlid, tlname FROM nse_stocks WHERE mcsymbol IS NOT NULL OR tlid IS NOT NULL');
      dbMappingsCache = new Map();
      for (const row of rows) {
        dbMappingsCache.set(row.symbol, { mcsymbol: row.mcsymbol, tlid: row.tlid, tlname: row.tlname });
      }
      console.log(`[LIVE DATA] Loaded ${dbMappingsCache.size} tertiary API mappings from database.`);
    } catch (err: any) {
      console.error('[LIVE DATA] Failed to load DB mappings:', err.message);
      dbMappingsCache = new Map();
    } finally {
      dbMappingsLoading = null;
    }
  })();
  return dbMappingsLoading;
}

/**
 * Enriches market data with mapped tickers from stocklist.ts and DB
 */
function enrichMarketData(data: MarketData): MarketData {
  const mapping = getStockMapping(data.symbol);
  if (mapping) {
    return {
      ...data,
      mcsymbol: mapping.mcsymbol,
      tlid: mapping.tlid,
      tlname: mapping.tlname,
    };
  }

  // Fallback to database cache (pre-loaded via ensureDbMappings before enrichment)
  const dbMapping = dbMappingsCache?.get(data.symbol);
  if (dbMapping && (dbMapping.mcsymbol || dbMapping.tlid)) {
    return {
      ...data,
      mcsymbol: dbMapping.mcsymbol || undefined,
      tlid: dbMapping.tlid || undefined,
      tlname: dbMapping.tlname || undefined,
    };
  }

  // Stock is in NSE master list but not in 180-stock mapping — provider IDs unavailable
  // console.debug(`[enrichMarketData] No provider mapping for ${data.symbol}; MC/TL calls will be skipped`);
  return data;
}

// ─── PHASE 1 FIX: Persist OHLCV data to database ───────────────────────────────

/**
 * Persists today's OHLCV data to stock_ohlcv table for backtesting
 * Called daily after market close via BullMQ queue
 */
function parseVolumeToNumber(v: string | number): number {
  if (typeof v === 'number') return Math.round(v);
  if (v.endsWith('M')) return Math.round(parseFloat(v) * 1_000_000);
  if (v.endsWith('K')) return Math.round(parseFloat(v) * 1_000);
  return Math.round(parseFloat(v) || 0);
}

/**
 * Share of a batch that looks like a closed market: a flat bar (open==high==low==close) with
 * zero volume, which is what a live-quote feed returns for every symbol when NSE never opened.
 *
 * A SHARE, not a per-row filter: a genuinely illiquid scrip prints this same bar on a real
 * trading day, and dropping those individually would delete real data. Only a universe-wide
 * collapse means "the exchange was shut" (all 4 observed incidents were 100%).
 */
export function closedMarketShare(rows: (string | number)[][]): number {
  if (!rows.length) return 0;
  const closed = rows.filter(r => {
    const [, , open, high, low, close, volume] = r as (string | number)[];
    return Number(volume) === 0
      && Number(open) === Number(high)
      && Number(high) === Number(low)
      && Number(low) === Number(close);
  }).length;
  return closed / rows.length;
}

/**
 * AF-20260911-15. Above this share the batch is a market-closed artifact and is refused.
 * 0.95 sits far below the 100% seen on every real incident and far above any plausible
 * illiquid share on a live session.
 */
export const CLOSED_MARKET_SHARE_FLOOR = 0.95;

/**
 * AF-20260915-10. Canonical universe allowlist — only symbols present in nse_stocks
 * (the platform's ~2,366-name master) are eligible for OHLCV persistence. The vendor
 * quote batch includes ~58 symbols outside this master (ETFs, micro-caps, aliases like
 * KOTAK/VODAFONE, index tickers like NIFTY50) that silently passed through the post-exit
 * denylist below because they had no nse_universe_history row at all (the denylist's
 * INNER JOIN found nothing, so they weren't in the dead set). Filtering against
 * nse_stocks closes this gap entirely: anything not in the master is dropped, regardless
 * of bhavcopy presence.
 *
 * Cached 12h: the master changes on listing/delisting cadence, not intraday.
 */
let _canonicalCache: { set: Set<string>; loadedAt: number } | null = null;
const CANONICAL_CACHE_TTL_MS = 12 * 60 * 60 * 1000;

export async function getCanonicalSymbols(): Promise<Set<string>> {
  if (_canonicalCache && Date.now() - _canonicalCache.loadedAt < CANONICAL_CACHE_TTL_MS) {
    return _canonicalCache.set;
  }
  try {
    const rows = await dbAll<{ symbol: string }>(`SELECT symbol FROM nse_stocks`);
    const set = new Set(rows.map((r) => r.symbol));
    _canonicalCache = { set, loadedAt: Date.now() };
    return set;
  } catch {
    // Fail OPEN: if nse_stocks is unreachable, allow everything through rather than
    // blocking the entire persist. The post-exit guard below and the DQ check still catch
    // the worst cases (delisted names).
    return new Set<string>();
  }
}

/** Test seam: clears the 12h canonical cache. */
export function _resetCanonicalCacheForTests(): void {
  _canonicalCache = null;
}

/**
 * AF-20260914-05. Symbols the EXCHANGE itself no longer trades — their last
 * nse_universe_history (bhavcopy) row is more than POST_EXIT_GRACE_DAYS old — are dead:
 * suspended, delisted, or merged away. The quote vendors keep serving a frozen snapshot
 * for them, so without this guard every refresh mints one fabricated bar per dead name
 * per trading day (48 symbols / 3,199 fabricated bars found live, incl. SRTRANSFIN —
 * delisted 2022-12 — still receiving bars in 2026-09). The bars look plausible (high>low,
 * volume>0) so the closed-market guard below cannot see them.
 *
 * Cached 12h: the dead set changes on delisting-announcement cadence, not intraday.
 */
export const POST_EXIT_GRACE_DAYS = 7;
let _postExitCache: { set: Set<string>; loadedAt: number } | null = null;
const POST_EXIT_CACHE_TTL_MS = 12 * 60 * 60 * 1000;

export async function getPostExitSymbols(): Promise<Set<string>> {
  if (_postExitCache && Date.now() - _postExitCache.loadedAt < POST_EXIT_CACHE_TTL_MS) {
    return _postExitCache.set;
  }
  try {
    const rows = await dbAll<{ symbol: string }>(
      `SELECT symbol FROM (
         SELECT symbol, MAX(date) AS last_trade FROM nse_universe_history GROUP BY symbol
       ) u
       WHERE u.last_trade < current_date - ${POST_EXIT_GRACE_DAYS}`,
    );
    const set = new Set(rows.map((r) => r.symbol));
    _postExitCache = { set, loadedAt: Date.now() };
    return set;
  } catch {
    // Fail OPEN: if the exchange record is unreachable, persisting as before is the
    // pre-guard behavior; the ohlcv-exit-carryforward DQ check still catches the result.
    return new Set<string>();
  }
}

/** Test seam: clears the 12h post-exit cache so each test observes its own mocked exchange record. */
export function _resetPostExitCacheForTests(): void {
  _postExitCache = null;
}

// AF-20261228-09: a refresh that runs late must not replace NSE's official bar with a vendor quote.
const KEEP_OFFICIAL_BAR = `WHERE stock_ohlcv.adjustment_basis IS DISTINCT FROM 'nse_bhavcopy_raw'`;

export async function persistTodayOHLCVData(stocks: MarketData[]): Promise<{ inserted: number; failed: number }> {
  const today = new Date().toISOString().split('T')[0];

  const insertSql = `
    INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(symbol, date) DO UPDATE SET
      open=excluded.open,
      high=excluded.high,
      low=excluded.low,
      close=excluded.close,
      volume=excluded.volume
    ${KEEP_OFFICIAL_BAR}
  `;

  let inserted = 0;
  let failed = 0;

  // Dedupe by symbol — bulkUpsert errors if the same ON CONFLICT key appears twice in one batch.
  const seen = new Set<string>();
  const deduped = stocks
    .filter(s => { if (seen.has(s.symbol)) return false; seen.add(s.symbol); return true; });

  // AF-20260915-10. Allowlist: only persist symbols in the canonical nse_stocks master.
  // The vendor batch includes ~58 names outside this master (ETFs, index tickers, aliases)
  // that bypass the post-exit denylist below. Fail-open inside getCanonicalSymbols.
  const canonical = await getCanonicalSymbols();
  const inUniverse = canonical.size
    ? deduped.filter(s => canonical.has(s.symbol))
    : deduped;
  if (inUniverse.length < deduped.length) {
    console.warn(
      `[OHLCV] Skipped ${deduped.length - inUniverse.length} symbol(s) not in the canonical ` +
      `nse_stocks master — vendor serves quotes for them but they are not in the platform's ` +
      `universe (AF-20260915-10).`,
    );
  }

  // AF-20260914-05. Drop post-exit (delisted/suspended) names BEFORE persisting: their vendor
  // quotes are frozen snapshots, and writing them mints one fabricated bar per dead name per
  // trading day with plausible-looking OHLC and volume. Fail-open inside getPostExitSymbols.
  const postExit = await getPostExitSymbols();
  const live = postExit.size
    ? inUniverse.filter(s => !postExit.has(s.symbol))
    : inUniverse;
  if (live.length < inUniverse.length) {
    console.warn(
      `[OHLCV] Skipped ${inUniverse.length - live.length} post-exit symbol(s) whose exchange ` +
      `record shows no trades for >${POST_EXIT_GRACE_DAYS} days — vendor quotes for them are ` +
      `frozen snapshots, not trading data (AF-20260914-05).`,
    );
  }
  const rows = live
    .map(s => [
      s.symbol,
      today,
      s.open || s.prevClose || s.price,
      s.high || s.price,
      s.low || s.price,
      s.price,
      parseVolumeToNumber(s.volume),
    ]);

  // AF-20260911-15. Refuse a universe-wide flat/zero-volume snapshot: NSE never opened, and
  // persisting it mints a fake session that (a) enters every forward-return panel as a real 0%
  // day because is_suspect is left 0, and (b) permanently hides the holiday from
  // market_holidays, which is derived from "weekdays absent from stock_ohlcv". The calendar
  // guard upstream (isTradingHolidayToday) fails OPEN on any fetch error, so this shape check
  // is the backstop that does not depend on a calendar at all.
  const closedShare = closedMarketShare(rows);
  if (closedShare >= CLOSED_MARKET_SHARE_FLOOR) {
    console.warn(
      `[OHLCV] REFUSED to persist ${rows.length} bars for ${today}: ` +
      `${(closedShare * 100).toFixed(1)}% are flat with zero volume, i.e. the market was closed. ` +
      `No rows written (AF-20260911-15).`,
    );
    return { inserted: 0, failed: 0 };
  }

  const buildSql = (rowCount: number) => `
    INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume)
    VALUES ${rowGroups(rowCount, 7)}
    ON CONFLICT(symbol, date) DO UPDATE SET
      open=excluded.open, high=excluded.high, low=excluded.low,
      close=excluded.close, volume=excluded.volume
    ${KEEP_OFFICIAL_BAR}
  `;

  // Fake DbTx — no transaction needed, and dbBulk chunks rows to stay under PG's 65535-param limit.
  const fakeTx = { run: dbRun, get: async () => undefined as any, all: async () => [] as any[] };
  try {
    await bulkUpsert(fakeTx, rows, 7, buildSql);
    inserted = rows.length;
  } catch (bulkErr: any) {
    console.error('[OHLCV] Bulk upsert failed, falling back to per-row:', bulkErr.message);
    for (const row of rows) {
      try {
        await dbRun(insertSql, row);
        inserted++;
      } catch (err: any) {
        console.error(`[OHLCV] Failed to persist ${row[0]}:`, err.message);
        failed++;
      }
    }
  }

  console.log(`[OHLCV] Persisted ${inserted}/${stocks.length} stocks for ${today}, failed: ${failed}`);
  return { inserted, failed };
}

/**
 * Wrapper for BullMQ queue worker
 * Fetches latest stocks and persists OHLCV data
 */
export async function fetchAndPersistOHLCVData(): Promise<{ count: number; persisted: number }> {
  try {
    const stocks = await fetchAllLiveStocks();
    const result = await persistTodayOHLCVData(stocks);
    
    // PHASE 2.4 FIX: Detect significant price movements and trigger signal updates
    await detectAndQueueSignalUpdates(stocks);

    // Enqueue a technical signal re-scan for stocks that moved ≥5% intraday
    try {
      const { technicalSignalsQueue } = await import('./queues');
      if (technicalSignalsQueue) {
        const bigMovers = stocks
          .filter(s => Math.abs(s.changePct) >= 5)
          .map(s => s.symbol)
          .filter(Boolean);

        if (bigMovers.length > 0) {
          await technicalSignalsQueue.add(
            'scan-movers',
            { symbols: bigMovers, reason: 'intraday-move-5pct' },
            { removeOnComplete: { age: 3600 }, attempts: 2 },
          );
          console.log(`[OHLCV] Enqueued technical scan for ${bigMovers.length} big movers`);
        }
      }
    } catch {
      // queue trigger is best-effort
    }

    return { count: stocks.length, persisted: result.inserted };
  } catch (err: any) {
    console.error('[OHLCV] Error in fetchAndPersistOHLCVData:', err.message);
    return { count: 0, persisted: 0 };
  }
}

// ─── PHASE 2.4 FIX: Detect price changes and trigger signal updates ─────────

const PRICE_CHANGE_THRESHOLD = 2.0;  // Re-evaluate signals if price moves > 2%
const lastPriceCache = new Map<string, number>();  // Track previous prices

/**
 * Detects significant price movements and queues signal re-evaluation
 * Called after each stock refresh to trigger dynamic signal updates
 */
async function detectAndQueueSignalUpdates(stocks: MarketData[]): Promise<void> {
  const symbelsToUpdate: string[] = [];

  // Import once outside the loop — best-effort; silently skip if WS not ready
  let wsSvc: { checkAndBroadcastPriceMove: (symbol: string, price: number) => void } | null = null;
  try {
    const { wsSignalService } = await import('./websocketService');
    wsSvc = wsSignalService;
  } catch { /* WS service unavailable */ }

  for (const stock of stocks) {
    // Always notify WS service so it can check its own 2% threshold and broadcast
    wsSvc?.checkAndBroadcastPriceMove(stock.symbol, stock.price);

    const lastPrice = lastPriceCache.get(stock.symbol);
    if (!lastPrice) {
      lastPriceCache.set(stock.symbol, stock.price);
      continue;
    }

    const priceChange = Math.abs((stock.price - lastPrice) / lastPrice * 100);

    if (priceChange > PRICE_CHANGE_THRESHOLD) {
      console.log(`[SIGNAL-UPDATE] ${stock.symbol}: ${priceChange.toFixed(2)}% price move detected`);
      symbelsToUpdate.push(stock.symbol);
    }

    lastPriceCache.set(stock.symbol, stock.price);
  }

  // Queue signal updates for affected symbols
  if (symbelsToUpdate.length > 0) {
    try {
      const { technicalSignalsQueue } = await import('./queues');
      if (technicalSignalsQueue) {
        await technicalSignalsQueue.add(
          'signal-update-batch',
          { symbols: symbelsToUpdate },
          {
            removeOnComplete: true,
            attempts: 1,
          }
        );
        console.log(`[SIGNAL-UPDATE] Queued ${symbelsToUpdate.length} symbols for signal re-evaluation`);
      }
    } catch (err: any) {
      console.warn('[SIGNAL-UPDATE] Could not queue signal updates:', err.message);
    }
  }
}

/**
 * Clear price cache (useful after market close or for testing)
 */
export function clearPriceCache(): void {
  lastPriceCache.clear();
  console.log('[PRICE-CACHE] Cleared');
}

// Clear price cache daily at 15:35 IST (10:05 UTC) to remove delisted/renamed symbols
function scheduleDailyPriceCacheClear() {
  const now = new Date();
  const utcH = now.getUTCHours(), utcM = now.getUTCMinutes();
  const minutesUntilClear = ((10 * 60 + 5) - (utcH * 60 + utcM) + 1440) % 1440;
  setTimeout(() => {
    clearPriceCache();
    setInterval(clearPriceCache, 24 * 60 * 60_000);
  }, minutesUntilClear * 60_000);
}
scheduleDailyPriceCacheClear();


