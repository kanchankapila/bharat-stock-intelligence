import { getStockMapping } from './stockMapping';
import { fetchTrendlyneFundamentals } from './trendlyneService';
import { mcFetchJson } from './mcApiService';
import { dbAll } from './dbAsync';
import {
  parseMcAdRatioCategoryResponse,
  parseMcSectorPerformanceResponse,
  parseMcSectorStocksResponse,
} from './contracts/marketFeeds';

export { fetchTrendlyneFundamentals };

export async function fetchTechIndicators(symbol: string, dur: 'D' | 'W' | 'M' = 'D') {
  const map = getStockMapping(symbol);
  if (!map) throw new Error("Stock mapping not found for symbol: " + symbol);
  
  console.log(`[MONEYCONTROL] Fetching tech indicators for ${symbol} using scId: ${map.mcsymbol}`);
  console.log(`[MONEYCONTROL] Fetching tech indicators for ${symbol} using scId: ${map.mcsymbol}`);
  const url = `https://priceapi.moneycontrol.com/pricefeed/techindicator/${dur}/${map.mcsymbol}?fields=sentiments,pivotLevels,sma,ema,indicators,crossover`;
  return mcFetchJson(url, 3, symbol);
}

export async function fetchETCompanyData(symbol: string) {
  const map = getStockMapping(symbol);
  if (!map) return null;

  console.log(`[ET] Fetching company data for ${symbol} using companyid: ${map.companyid}`);
  // https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata?companyid=8581&companytype=&callback=...
  const url = `https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata?companyid=${map.companyid}&companytype=`;
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) return null;
  return response.json();
}

export async function fetchMarketMap(indId: string = '38') {
  // https://appfeeds.moneycontrol.com/jsonapi/market/marketmap?format=json&type=1&ind_id=38
  const url = `https://appfeeds.moneycontrol.com/jsonapi/market/marketmap?format=json&type=1&ind_id=${indId}`;
  return mcFetchJson(url);
}

export async function fetchAllIndianIndices() {
  // https://api.moneycontrol.com/mcapi/v1/indices/get-indian-indices
  // https://api.moneycontrol.com/mcapi/v1/indices/get-indian-indices
  const url = `https://api.moneycontrol.com/mcapi/v1/indices/get-indian-indices`;
  return mcFetchJson(url);
}

// NiftyTrader's per-symbol spot feed (www.niftytrader.in/api/niftytrader/symbol/today-spot-data) --
// live-verified to carry NIFTY/BANKNIFTY/SENSEX individually (real captured URLs in urls.txt:
// symbol=NIFTY+BANK, symbol=sensex&exchange=bse). Used to fetch the 3 headline indices via 3
// distinct URLs instead of one shared MoneyControl "all indices" call, so a tight 5s poll
// spreads load across endpoints rather than hammering a single one; fetchAllIndianIndices()
// above remains the fallback source if this fails.
export async function fetchIndexSpot(symbol: string, exchange?: string) {
  let url = `https://www.niftytrader.in/api/niftytrader/symbol/today-spot-data?symbol=${encodeURIComponent(symbol)}`;
  if (exchange) url += `&exchange=${exchange}`;
  let authHeaders: Record<string, string> = {};
  try {
    const { getNiftyTraderHeaders } = await import('./niftytraderService');
    authHeaders = await getNiftyTraderHeaders();
  } catch {
    // ignore
  }
  const response = await fetch(url, {
    headers: {
      'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
      'Accept': 'application/json',
      ...authHeaders,
    },
    signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error(`NiftyTrader spot-data error: ${response.status}`);
  const json = await response.json();
  const d = json?.resultData;
  if (json?.result !== 1 || !d) throw new Error('NiftyTrader spot-data: no resultData');
  return {
    value: Number(d.last_trade_price ?? 0),
    change: Number(d.change_value ?? 0),
    changePct: Number(d.change_per ?? 0),
    dayLow: Number(d.low) || null,
    dayHigh: Number(d.high) || null,
  };
}


export async function fetchMCRatios(symbol: string) {
  const map = getStockMapping(symbol);
  if (!map) throw new Error("Stock mapping not found for symbol: " + symbol);
  
  console.log(`[MONEYCONTROL] Fetching ratios for ${symbol} using scId: ${map.mcsymbol}`);
  // https://www.moneycontrol.com/mc/widget/mcfinancials/getFinancialData?classic=true&referenceId=ratios&requestType=S&scId=BE03&frequency=3
  console.log(`[MONEYCONTROL] Fetching ratios for ${symbol} using scId: ${map.mcsymbol}`);
  // https://www.moneycontrol.com/mc/widget/mcfinancials/getFinancialData?classic=true&referenceId=ratios&requestType=S&scId=${map.mcsymbol}&frequency=3
  const url = `https://www.moneycontrol.com/mc/widget/mcfinancials/getFinancialData?classic=true&referenceId=ratios&requestType=S&scId=${map.mcsymbol}&frequency=3`;
  return mcFetchJson(url, 3, symbol);
}

export async function fetchETShareholding(symbol: string) {
  const map = getStockMapping(symbol);
  if (!map) return null;

  console.log(`[ET] Fetching shareholding for ${symbol} using companyid: ${map.companyid}`);
  // https://marketservices.indiatimes.com/marketservices/shareholding?companyid=11945
  const url = `https://marketservices.indiatimes.com/marketservices/shareholding?companyid=${map.companyid}`;
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) return null;
  return response.json();
}

export async function fetchETCorporateActions(symbol: string) {
  const map = getStockMapping(symbol);
  if (!map) return null;

  // https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata?companyid=8581&companytype=&callback=...
  // This often contains actions. Alternatively, using a more specific one if found.
  const url = `https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata?companyid=${map.companyid}&companytype=`;
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) return null;
  return response.json();
}

// Fallback for when the live Moneycontrol techCharts feed is unreachable/empty (e.g. a network
// outage, or this symbol not covered by that feed) — stock_ohlcv is fed by separate backfill
// jobs and was previously only ever read by scoring/ML, never by this chart-serving path, so an
// MC outage meant "no chart" even when perfectly good historical bars already sat in the DB.
async function fetchOhlcvFromDb(symbol: string, fromDate: string) {
  const rows = await dbAll<any>(
    `SELECT date, open, high, low, close, volume FROM stock_ohlcv
     WHERE symbol = ? AND date >= ? AND is_suspect = 0
     ORDER BY date ASC`,
    [symbol.toUpperCase(), fromDate]
  );
  if (!rows.length) return { success: 0, data: [] };
  return {
    success: 1,
    data: rows.map((r: any) => ({
      time: Math.floor(new Date(r.date).getTime() / 1000),
      open: Number(r.open), high: Number(r.high), low: Number(r.low), close: Number(r.close),
      c: Number(r.close), volume: r.volume != null ? Number(r.volume) : 0,
    })),
  };
}

export async function fetchHistoricalOHLC(symbol: string, dur: string = '1y') {
  try {
    const map = getStockMapping(symbol);
    const mcSymbol = map?.symbol || (symbol.startsWith('in;') ? symbol : symbol.split(';').pop() || symbol);

    console.log(`[OHLC] Fetching historical OHLC for ${symbol} via Moneycontrol (${mcSymbol})`);

    // Calculate timestamps
    const to = Math.floor(Date.now() / 1000);
    let from = to;
    let resolution = '1D';

    if (dur.toLowerCase() === '1d') {
      from = to - (24 * 60 * 60);
      resolution = '1'; // 1 minute resolution for intraday
    } else if (dur.toLowerCase() === '5d') {
      from = to - (5 * 24 * 60 * 60);
      resolution = '5'; // 5 minute
    } else if (dur.toLowerCase() === '1m') {
      from = to - (30 * 24 * 60 * 60);
      resolution = '30'; // 30 min
    } else if (dur.toLowerCase() === '3m') {
      from = to - (90 * 24 * 60 * 60);
      resolution = '1D';
    } else if (dur.toLowerCase() === '6m') {
      from = to - (180 * 24 * 60 * 60);
      resolution = '1D';
    } else if (dur.toLowerCase() === '1y') {
      from = to - (365 * 24 * 60 * 60);
      resolution = '1D';
    } else if (dur.toLowerCase() === '5y') {
      from = to - (5 * 365 * 24 * 60 * 60);
      resolution = '1W';
    } else if (dur.toLowerCase() === 'max') {
      from = 543110400; // As requested, very old timestamp
      resolution = '1D';
    }

    let url = `https://priceapi.moneycontrol.com/techCharts/indianMarket/stock/history?symbol=${encodeURIComponent(mcSymbol)}&resolution=${resolution}&from=${from}&to=${to}&countback=329&currencyCode=INR`;
    if (dur.toLowerCase() === 'max') {
      url = `https://priceapi.moneycontrol.com/techCharts/indianMarket/stock/history?symbol=${encodeURIComponent(mcSymbol)}&resolution=1D&from=543110400&to=${to}&countback=9869&currencyCode=INR`;
    }
    
    const response = await fetch(url, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
      },
    });

    const fromDate = new Date(from * 1000).toISOString().slice(0, 10);

    if (!response.ok) {
      console.error(`[OHLC] Moneycontrol returned ${response.status} for ${mcSymbol}, falling back to stock_ohlcv`);
      return await fetchOhlcvFromDb(symbol, fromDate);
    }

    const data = await response.json();
    if (data.s !== 'ok' || !data.t) {
      return await fetchOhlcvFromDb(symbol, fromDate);
    }

    const mappedData = data.t.map((ts: number, i: number) => ({
      time: ts, // Moneycontrol provides timestamp in seconds, which is what lightweight-charts prefers
      open: data.o[i],
      high: data.h[i],
      low: data.l[i],
      close: data.c[i],
      c: data.c[i], // For backward compatibility if any component relies on 'c'
      volume: data.v ? data.v[i] : 0,
    }));

    return { success: 1, data: mappedData };
  } catch (error) {
    console.error(`[OHLC] Error fetching OHLC for ${symbol}, falling back to stock_ohlcv:`, error);
    // `from`/`to` above are scoped to the try block, not visible here — recompute a safe default
    // window (this is an error-path fallback, exact precision isn't critical).
    const fallbackDays = { '1d': 1, '5d': 5, '1m': 30, '3m': 90, '6m': 180, '1y': 365, '5y': 1825, max: 20000 }[dur.toLowerCase()] ?? 365;
    const fallbackFromDate = new Date(Date.now() - fallbackDays * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
    return await fetchOhlcvFromDb(symbol, fallbackFromDate);
  }
}

export async function fetchSectorPerformance(opts?: {
  indId?: string;
  dur?: '1d' | '5d' | '1m' | '3m' | '6m' | '1y';
  type?: 'top' | 'under';
  section?: 'sector' | 'industry';
  limit?: number;
}) {
  const { indId, dur = '1d', type = 'top', section = 'sector', limit = 5 } = opts || {};
  if (indId) {
    const data = await fetchMarketMap(indId);
    if (!data || !data.item) return null;
    return {
      success: 1,
      data: data.item.map((s: any) => ({
        sectorName: s.shortname,
        percentChange: s.percentchange,
        stocksCount: s.stocksCount || 0
      }))
    };
  }
  const url = `https://api.moneycontrol.com/mcapi/v1/sector/performance?dur=${dur}&type=${type}&section=${section}&limit=${limit}`;
  const raw = await mcFetchJson(url);
  return parseMcSectorPerformanceResponse(raw);
}

// Sector-wise advance/decline breadth -- a different cut than fetchSectorPerformance's price
// return ranking: how many constituents of each sectoral index are up vs down right now.
// https://api.moneycontrol.com/mcapi/v1/indices/ad-ratio/category-wise-list?ex=N&type=sector&categoryId=2
export async function fetchSectorAdvanceDecline() {
  const url = `https://api.moneycontrol.com/mcapi/v1/indices/ad-ratio/category-wise-list?ex=N&type=sector&categoryId=2`;
  const raw = await mcFetchJson(url);
  return parseMcAdRatioCategoryResponse(raw);
}

// Sector -> constituent-stock mapping with per-stock financials (mkt cap, EPS, div yield,
// D/E, MC's technical-trend read) -- the "which stocks belong to this sector, with data"
// view market-map didn't have. `slug` is MC's own sector taxonomy id, live-verified for:
// finance, fmcg, oil-gas, power, metals-mining, healthcare, capital-goods, telecom,
// chemicals, textiles, infrastructure, banks (see SECTOR_SLUGS in SectorIntelligence.tsx).
// https://api.moneycontrol.com/mcapi/v1/sector/get-all-stocks/financials?section=sector&slug=finance
export async function fetchSectorStocks(slug: string) {
  const url = `https://api.moneycontrol.com/mcapi/v1/sector/get-all-stocks/financials?section=sector&slug=${encodeURIComponent(slug)}`;
  const raw = await mcFetchJson(url);
  return parseMcSectorStocksResponse(raw);
}

export async function fetchGlobalIndices() {
  const url = `https://api.moneycontrol.com/mcapi/v1/indices/get-global-indices`;
  return mcFetchJson(url);
}



export async function fetchTrendingScreeners() {
  const url = `https://etmarketsapis.indiatimes.com/ET_TechnicalScreeners/topTrendingScreeners?exchangeId=50&pageNumber=1&pageSize=6&innerPageSize=3`;
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) return null;
  return response.json();
}

export async function fetchETPennyStocks() {
  // Fallback: Use technical trends (bullish) and filter for price < 50
  try {
    const res = await fetchTechnicalTrends('bullish', 'FNO');
    if (res?.success === 1 && res.data?.list) {
      const filtered = res.data.list
        .filter((s: any) => {
          const price = parseFloat(String(s.currPrice || '0').replace(/,/g, ''));
          return price > 0 && price < 50;
        })
        .slice(0, 10)
        .map((s: any) => ({
          symbol: s.scId,
          companyName: s.StockName || s.scId,
          currentPrice: s.currPrice,
          weekPercentChange: s.performance,
          volumeChange: 'High'
        }));
      
      return { searchResult: { searchData: { records: filtered } } };
    }
  } catch (e) {
    console.error('[PENNY] Fallback failed:', e);
  }
  return { searchResult: { searchData: { records: [] } } };
}

export async function fetchMFInvestments(symbol: string) {
  const map = getStockMapping(symbol);
  if (!map?.companyid) return null;

  const url = `https://marketservices.indiatimes.com/marketservices/mf_holding?companyid=${map.companyid}`;
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(8000) });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}


export async function fetchTechnicalTrends(type: 'bullish' | 'bearish' | 'turning-bullish' | 'turning-bearish', index: string = 'FNO') {
  const base = type.includes('bullish') ? 'uptrend' : 'downtrend';
  const url = `https://api.moneycontrol.com/mcapi/v1/technical-trends/${base}/${type}?ex=N&index=${index}&page=1&order=desc&deviceType=W&sort=performance&appVersion=142`;
  return mcFetchJson(url);
}

export async function fetchETStats(type: 'gainers' | 'losers', duration: string = '1 day') {
  const url = `https://etmarketsapis.indiatimes.com/ET_Stats/${type}?pagesize=25&marketcap=largecap%2Cmidcap%2Csmallcap&duration=${encodeURIComponent(duration)}&sort=intraday&sortby=percentchange&sortorder=desc`;
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) return null;
  return response.json();
}

const MC_HEADERS = {
  'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
  'Accept': 'application/json',
};

// Full index details: OHLC, period returns (YTD/1W/1M/.../5Y), moving averages
export async function fetchIndexFullDetails(indId: string) {
  const url = `https://appfeeds.moneycontrol.com/jsonapi/market/indices&format=json&ind_id=${indId}`;
  return mcFetchJson(url);
}

// Stocks (type=0) or industries (type=1) constituent list for an index
export async function fetchIndexStocksList(indId: string, type: '0' | '1' = '0') {
  const url = `https://appfeeds.moneycontrol.com/jsonapi/market/marketmap&format=json&type=${type}&ind_id=${indId}`;
  return mcFetchJson(url);
}

// Detailed price feed for an index via bridgeSymbol (e.g. "in;NSX")
export async function fetchIndexPriceFeed(bridgeSymbol: string) {
  const encoded = encodeURIComponent(bridgeSymbol);
  const url = `https://priceapi.moneycontrol.com/pricefeed/notapplicable/inidicesindia/${encoded}`;
  return mcFetchJson(url);
}

// Technical indicators for an index (D/W/M period)
export async function fetchIndexTechnicals(period: 'D' | 'W' | 'M', bridgeSymbol: string) {
  const encoded = encodeURIComponent(bridgeSymbol);
  const url = `https://priceapi.moneycontrol.com/pricefeed/techindicator/${period}/${encoded}`;
  return mcFetchJson(url);
}

export async function fetchIndexGraph(indId: string, range: string = '1d', type: string = 'line') {
  const url = `https://appfeeds.moneycontrol.com/jsonapi/market/graph&format=json&ind_id=${indId}&range=${range}&type=${type}`;
  return mcFetchJson(url);
}

export async function fetchNiftyTraderBreakouts() {
  const url = `https://www.niftytrader.in/api/niftytrader/Resource/nse-break-out-data`;
  try {
    const response = await fetch(url, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
        'Accept': 'application/json',
      },
      signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) return { success: false, data: [] };
    const data = await response.json();
    return { success: true, data: data.resultData || [] };
  } catch (error) {
    console.error(`[NIFTYTRADER] Error fetching breakouts:`, error);
    return { success: false, data: [] };
  }
}

/**
 * Fetch Trendlyne JSON screener results (the lightweight /json-screener/ endpoints)
 * Returns top N stocks with name, value (change%), price, stockurl
 */
export async function fetchTrendlyneJsonScreener(screenerId: string, limit: number = 25): Promise<{
  success: boolean;
  title: string;
  description: string;
  data: Array<{ name: string; value: string; currentPrice: string; stockurl: string }>;
}> {
  try {
    const url = `https://trendlyne.com/fundamentals/json-screener/${screenerId}/5/0/index/NIFTY500/nifty-500/`;
    const res = await fetch(url, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
        'Referer': 'https://trendlyne.com/',
      },
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) return { success: false, title: '', description: '', data: [] };
    const json = await res.json();
    const screen = json?.screen || {};
    const rawData: any[] = (json?.screenData || []).slice(0, limit);
    return {
      success: true,
      title: screen.title || `Screener ${screenerId}`,
      description: screen.description || '',
      data: rawData.map((d: any) => ({
        name: d.name || '',
        value: d.value || '0',
        currentPrice: d.tooltipParams?.find((p: any) => p.key === 'currentPrice')?.value || '0',
        stockurl: d.stockurl || '',
      })),
    };
  } catch (err) {
    console.error(`[TRENDLYNE JSON SCREENER] Error for ${screenerId}:`, err);
    return { success: false, title: '', description: '', data: [] };
  }
}

/**
 * Fetch Trendlyne All-in-One Screener (the /tl-all-in-one-screener-data-get/ endpoints)
 * Supports screenpk IDs like 515760, 19814, etc.
 */
export async function fetchTrendlyneAllInOneScreener(screenpk: string, limit: number = 25): Promise<{
  success: boolean;
  title: string;
  data: Array<{ name: string; currentPrice: string; change: string; mcap: string }>;
}> {
  try {
    const url = `https://trendlyne.com/fundamentals/tl-all-in-one-screener-data-get/?screenpk=${screenpk}&perPageCount=${limit}&groupType=all&groupName=all`;
    const res = await fetch(url, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
        'Referer': 'https://trendlyne.com/',
      },
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) return { success: false, title: '', data: [] };
    const json = await res.json();
    if (json?.head?.status !== '0') return { success: false, title: '', data: [] };
    const headers: any[] = json?.body?.tableHeaders || [];
    const rows: any[][] = json?.body?.tableData || [];
    const screenObj = json?.body?.screenObj || {};
    const nameIdx = headers.findIndex((h: any) => h.unique_name === 'get_full_name');
    const priceIdx = headers.findIndex((h: any) => h.unique_name === 'currentPrice');
    const changeIdx = headers.findIndex((h: any) => h.unique_name === 'day_changeP');
    const mcapIdx = headers.findIndex((h: any) => h.unique_name === 'MCAP_Q');
    return {
      success: true,
      title: screenObj.title || `Screener ${screenpk}`,
      data: rows.slice(0, limit).map((r: any[]) => ({
        name: String(r[nameIdx] ?? ''),
        currentPrice: String(r[priceIdx] ?? '0'),
        change: String(r[changeIdx] ?? '0'),
        mcap: String(r[mcapIdx] ?? ''),
      })),
    };
  } catch (err) {
    console.error(`[TRENDLYNE AIO SCREENER] Error for ${screenpk}:`, err);
    return { success: false, title: '', data: [] };
  }
}

/**
 * Fetch MC Technical Trends for ALL market segments at once
 * Returns bullish/bearish/turning-bullish/turning-bearish for FNO, NIFTY500, LCAP, MDCAP, SMCAP
 */
export async function fetchMCTechTrendsAllSegments(
  type: 'bullish' | 'bearish' | 'turning-bullish' | 'turning-bearish'
): Promise<Record<string, any[]>> {
  const base = type.includes('bullish') ? 'uptrend' : 'downtrend';
  const sort = (type === 'turning-bullish' || type === 'turning-bearish') ? 'changeDate' : 'performance';
  const order = type === 'bearish' ? 'asc' : 'desc';

  const segments: Record<string, string> = {
    all: '7',
    fno: 'FNO',
    largecap: 'LCAP',
    midcap: 'MDCAP',
    smallcap: 'SMCAP',
  };

  const results: Record<string, any[]> = {};
  await Promise.all(
    Object.entries(segments).map(async ([key, index]) => {
      try {
        const url = `https://api.moneycontrol.com/mcapi/v1/technical-trends/${base}/${type}?ex=N&index=${index}&page=1&order=${order}&deviceType=W&sort=${sort}&appVersion=142`;
        const data = await mcFetchJson(url);
        results[key] = data?.success === 1 ? (data.data?.list || []) : [];
      } catch {
        results[key] = [];
      }
    })
  );
  return results;
}
