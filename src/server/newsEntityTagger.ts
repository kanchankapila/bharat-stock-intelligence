/**
 * News → stock entity tagger.
 *
 * The old approach matched the NSE *ticker* as a whole word in article text
 * (`\bINFY\b`), but prose names the *company* ("Infosys", "HDFC Bank", "Bajaj Auto"),
 * so ~99% of stock-relevant articles went untagged. This module matches company
 * NAMES (+ curated short forms) instead, which is what actually appears in news.
 */

// Legal-entity suffixes that never appear in prose references — stripped from names.
const LEGAL_SUFFIX = /\b(limited|ltd|private|pvt|corporation|corp|incorporated|inc|company|the)\b/gi;

// Single generic words that, alone, would mass-false-match. A name that reduces to
// just one of these is dropped (multi-word names containing them are kept).
const GENERIC_SINGLE = new Set([
  'india', 'power', 'energy', 'finance', 'financial', 'industries', 'motors',
  'steel', 'cement', 'bank', 'life', 'general', 'national', 'infrastructure',
  'capital', 'technologies', 'technology', 'enterprises', 'international', 'global',
  'products', 'chemicals', 'textiles', 'holdings', 'services', 'auto', 'paper',
  // One-word company names that are ordinary prose (measured 2026-11-30 on 30 days of news).
  'take', 'urban', 'delta', 'coastal', 'premier',
]);

export const isOrdinaryWord = (word: string): boolean => GENERIC_SINGLE.has(word.toLowerCase());

/** Normalize to space-delimited lowercase tokens (keeps & for "L&T"/"M&M"). */
function norm(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9&]+/g, ' ').replace(/\s+/g, ' ').trim();
}

/** Aliases derived from a company name (currently the cleaned full name, or none). */
export function companyAliases(name: string): string[] {
  if (!name) return [];
  let s = name.replace(/\(.*?\)/g, ' ').replace(/[.,]/g, ' ');
  s = s.replace(LEGAL_SUFFIX, ' ').replace(/\s+/g, ' ').trim();
  if (s.length < 4) return [];
  if (!s.includes(' ') && GENERIC_SINGLE.has(s.toLowerCase())) return [];
  return [s];
}

// Curated short forms that appear in headlines but aren't derivable from the legal name.
export const NEWS_ALIAS_OVERRIDES: Record<string, string[]> = {
  TCS: ['TCS'], RELIANCE: ['RIL'], LT: ['L&T'], 'M&M': ['M&M'], MARUTI: ['Maruti'],
  SBIN: ['SBI', 'State Bank'], HINDUNILVR: ['HUL'], ICICIBANK: ['ICICI Bank'],
  // No bare "ICICI" or "Kotak": on their own they are mostly insurers, brokers, funds and apps.
  ICICIGI: ['ICICI Lombard'], ICICILIFE: ['ICICI Prudential Life', 'ICICI Pru Life', 'ICICI Life'],
  ICICIAMC: ['ICICI Prudential AMC', 'ICICI Prudential Mutual Fund', 'ICICI Prudential MF'],
  KOTAKBANK: ['Kotak Bank', 'Kotak Mahindra Bank'], AXISBANK: ['Axis Bank'], BAJFINANCE: ['Bajaj Finance'],
  ONGC: ['ONGC'], NTPC: ['NTPC'], BPCL: ['BPCL'], IOC: ['IOC', 'Indian Oil'],
  COALINDIA: ['Coal India'], POWERGRID: ['Power Grid'], ULTRACEMCO: ['UltraTech'],
  ADANIENT: ['Adani Enterprises'], ADANIPORTS: ['Adani Ports'], TATASTEEL: ['Tata Steel'],
  TATAMOTORS: ['Tata Motors'], JSWSTEEL: ['JSW Steel'], WIPRO: ['Wipro'], HCLTECH: ['HCL Tech'],
  // Short forms that must outrank the shorter "SBI".
  SBILIFE: ['SBI Life'], SBICARD: ['SBI Card', 'SBI Cards'], SBIFUNDS: ['SBI Mutual Fund', 'SBI MF', 'SBI Funds'],
  URBANCO: ['Urban Company'], DELTACORP: ['Delta Corp'], COASTCORP: ['Coastal Corporation'],
  // Split out of Vedanta and listed in June 2026; without these the headline goes to VEDL.
  VAML: ['Vedanta Aluminium'], VOGL: ['Vedanta Oil & Gas'], VISL: ['Vedanta Iron & Steel', 'Vedanta Steel'],
};

// Unlisted group companies. Each claims its words, so "SBI Securities" is not read as SBI, and gets no tag.
const UNLISTED = ['SBI Securities', 'SBI General', 'SBI Capital Markets', 'SBI Caps'];

export interface AliasEntry { symbol: string; alias: string; len: number; }

/**
 * Build a match index from {symbol,name} rows plus optional curated short forms
 * (e.g. TCS, RIL, L&T). Sorted longest-alias-first so specific names win the cap.
 */
export function buildAliasIndex(
  stocks: { symbol: string; name: string }[],
  extra: Record<string, string[]> = {},
): AliasEntry[] {
  const out: AliasEntry[] = [];
  const push = (symbol: string, raw: string) => {
    const a = norm(raw);
    if (a.length >= 2) out.push({ symbol, alias: a, len: a.length });
  };
  const owners = new Map<string, number>();
  for (const { name } of stocks) {
    for (const a of companyAliases(name)) owners.set(a, (owners.get(a) ?? 0) + 1);
  }
  for (const { symbol, name } of stocks) {
    for (const a of companyAliases(name)) {
      // AF-20261105-05: siblings that differ only in brackets (Asian Hotels East/West/North) need
      // the bracket, or every filing from one is tagged to all three.
      push(symbol, (owners.get(a) ?? 0) > 1 ? name.replace(LEGAL_SUFFIX, ' ') : a);
    }
    for (const a of (extra[symbol] ?? [])) push(symbol, a);
  }
  for (const name of UNLISTED) push('', name);
  return out.sort((a, b) => b.len - a.len);
}

/**
 * Symbols whose company name/alias appears (whole-token) in the text, capped at `max`, in order of appearance.
 * A match claims its words: "L&T" inside "L&T Finance" or "Bank of India" inside "Union Bank of
 * India" is not a second company. `index` must be longest-alias-first (buildAliasIndex sorts it).
 */
export function extractSymbolsByName(text: string, index: AliasEntry[], max = 5): string[] {
  if (!text) return [];
  const t = ` ${norm(text)} `;
  const firstAt = new Map<string, number>();
  const taken: [number, number][] = [];
  for (const e of index) {
    let at = -1;
    for (let i = t.indexOf(` ${e.alias} `); i >= 0; i = t.indexOf(` ${e.alias} `, i + 1)) {
      const a = i + 1, b = a + e.alias.length;
      // The identical span is allowed: two symbols can share one name.
      if (taken.some(([x, y]) => a < y && x < b && !(x === a && y === b))) continue;
      if (at < 0) at = a;
      taken.push([a, b]);
    }
    if (e.symbol && at >= 0 && at < (firstAt.get(e.symbol) ?? Infinity)) firstAt.set(e.symbol, at);
  }
  // The cap keeps the companies named first (the headline comes first), not the longest names.
  return [...firstAt].sort((x, y) => x[1] - y[1]).slice(0, max).map(([symbol]) => symbol);
}
