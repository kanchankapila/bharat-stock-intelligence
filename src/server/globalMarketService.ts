import { dbAll } from './dbAsync';


export interface GlobalMarketData {
  country: string;
  symbol: string;
  current_price: string;
  change_value: string;
  change_per: string;
  market_status: boolean;
  created_at: string;
  timestamp: string;
}

export interface GlobalMarketResponse {
  result: number;
  resultMessage: string;
  resultData: GlobalMarketData[];
}

interface MoneycontrolGlobalRow {
  name?: string;
  symbol?: string;
  ltp?: string;
  chg?: string;
  chgper?: string;
  market_state?: string;
  updatedDate?: string;
  market_time?: string;
}

interface MoneycontrolGlobalResponse {
  success?: number;
  data?: MoneycontrolGlobalRow[];
}

function countryFor(row: MoneycontrolGlobalRow): string {
  const key = `${row.symbol ?? ''} ${row.name ?? ''}`.toLowerCase();
  if (/jp;|nikkei/.test(key)) return 'Japan';
  if (/cn;hsi|hang seng/.test(key)) return 'Hong Kong';
  if (/indu|ccmp|spx|dow jones|nasdaq|s&p/.test(key)) return 'US';
  if (/kr;|kospi/.test(key)) return 'South Korea';
  if (/in;|gift nifty/.test(key)) return 'India';
  return row.name ?? 'Unknown';
}

// Moneycontrol's `section=mi` has returned an upstream HTTP 400 while its sibling sections work.
// mc_global_macro_fetcher already stores the same world indices daily, so read them from there
// instead of reporting no global cue.
const STORED_INDEX_COUNTRY: Record<string, string> = {
  NIKKEI: 'Japan', HANGSENG: 'Hong Kong', NASDAQ: 'US', DOW: 'US',
  DAX: 'Germany', FTSE: 'UK', STII: 'Singapore',
};

async function readStoredGlobalIndices(): Promise<GlobalMarketData[]> {
  const symbols = Object.keys(STORED_INDEX_COUNTRY);
  const rows = await dbAll<{ symbol: string; close: number; ret_1d: number | null; date: string | Date }>(
    `SELECT DISTINCT ON (symbol) symbol, close, ret_1d, date
       FROM macro_asset_prices
      WHERE symbol IN (${symbols.map(() => '?').join(',')})
        AND ret_1d IS NOT NULL
        AND date >= CURRENT_DATE - 5
      ORDER BY symbol, date DESC`,
    symbols,
  );
  return rows.map(r => ({
    country: STORED_INDEX_COUNTRY[r.symbol],
    symbol: r.symbol,
    current_price: String(r.close),
    change_value: '',
    change_per: String(r.ret_1d),
    market_status: false,
    created_at: r.date instanceof Date ? r.date.toISOString().slice(0, 10) : String(r.date),
    timestamp: '',
  }));
}

export async function fetchGlobalMarketData(): Promise<GlobalMarketData[]> {
  try {
    const response = await fetch(
      'https://api.moneycontrol.com/mcapi/v1/premarket/get-global-marketdata?section=mi',
      { signal: AbortSignal.timeout(10000) },
    );
    if (!response.ok) {
      throw new Error(`Failed to fetch global market data: HTTP ${response.status} ${response.statusText}`.trim());
    }
    const data = await response.json() as MoneycontrolGlobalResponse;
    if (data.success !== 1 || !Array.isArray(data.data)) throw new Error('unexpected response shape');
    return data.data.map(row => ({
      country: countryFor(row),
      symbol: row.symbol ?? '',
      current_price: row.ltp ?? '',
      change_value: row.chg ?? '',
      change_per: row.chgper ?? '',
      market_status: String(row.market_state ?? '').toLowerCase() === 'open',
      created_at: row.updatedDate ?? '',
      timestamp: row.market_time ?? '',
    }));
  } catch (error) {
    console.warn(`Global market feed unavailable (${(error as Error).message}); using stored index snapshot`);
    try {
      return await readStoredGlobalIndices();
    } catch (dbError) {
      console.error('Error reading stored global indices:', dbError);
      return [];
    }
  }
}
