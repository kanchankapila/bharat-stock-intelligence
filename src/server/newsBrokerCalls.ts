/**
 * Broker calls read out of news headlines (stock, broker, rating, target), one row per call in `news_broker_calls`.
 *
 * Kept as evidence to be graded later: `published_at` is the article's time, `first_seen_at` is when we could first
 * have acted. Nothing scores from this table. MoneyControl broker Buy calls lost to the market (AF-20261026-72).
 */
import crypto from 'crypto';
import { dbAll, dbTransaction } from './dbAsync';
import { bulkUpsert, rowGroups } from './dbBulk';
import { extractSymbolsByName, NEWS_ALIAS_OVERRIDES, type AliasEntry } from './newsEntityTagger';

export type BrokerAction = 'BUY' | 'HOLD' | 'SELL' | 'UNRATED';

export interface BrokerCall {
  symbol: string | null;
  stockName: string | null;
  broker: string | null;
  action: BrokerAction;
  target: number | null;
  upsidePct: number | null;
}

export interface HeadlineItem {
  title: string;
  description?: string;
  link: string;
  pubDate: string;
  publisher?: string;
  feed: string;
}

/** Short forms that are safe in a broker headline but too loose for every article. */
export const BROKER_CALL_ALIASES: Record<string, string[]> = {
  ...NEWS_ALIAS_OVERRIDES, HAL: ['HAL'], AUBANK: ['AU Bank'], DRREDDY: ["Dr. Reddy's"], COROMANDEL: ['Coromandel'],
  CHOLAFIN: ['Cholamandalam'], RRKABEL: ['RR Kabel'], FIRSTCRY: ['FirstCry'], INDIGO: ['IndiGo'], EICHERMOT: ['Eicher'],
  HYUNDAI: ['Hyundai'], SYRMA: ['Syrma SGS'], PNB: ['PNB'], MOTHERSON: ['Samvardhana Motherson'],
};

const googleSearch = (q: string) =>
  `https://news.google.com/rss/search?q=${encodeURIComponent(q)}&hl=en-IN&gl=IN&ceid=IN:en`;

/** Not in NEWS_SOURCES: searching for "buy" returns bullish headlines by design, which would tilt the market sentiment score. */
export const BROKER_CALL_SEARCHES = [
  { name: 'Google: target of Rs', type: 'INDIAN' as const, url: googleSearch('buy "target of Rs" when:3d') },
  { name: 'Google: named brokers', type: 'INDIAN' as const, url: googleSearch('("Motilal Oswal" OR "Prabhudas Lilladher" OR "ICICI Securities" OR Nuvama OR Jefferies OR "Anand Rathi" OR Emkay) buy target Rs when:3d') },
  { name: 'Google: new coverage', type: 'INDIAN' as const, url: googleSearch('("initiates coverage" OR "maintains buy" OR "upgrades to buy") India stock when:3d') },
  { name: 'Google: brokerage buys', type: 'INDIAN' as const, url: googleSearch('brokerage "buy" "target price" shares India when:3d') },
  // The four above only look for buys. A broker's sells and downgrades are needed to grade it fairly.
  { name: 'Google: downgrades', type: 'INDIAN' as const, url: googleSearch('("downgrades to sell" OR "downgrades to reduce" OR "maintains sell" OR "cuts to sell") India stock when:3d') },
];

// Several brokers are listed companies themselves, so their names are cut out before the stock is looked up.
const BROKERS: [string, RegExp][] = [
  ['Motilal Oswal', /\bmotilal(?: oswal)?(?: financial services)?(?: ltd)?/gi],
  ['Prabhudas Lilladher', /\bprabhudas(?: lilladher)?|\bpl capital\b/gi],
  ['ICICI Securities', /\bicici (?:securities|sec\b|direct)/gi],
  ['HDFC Securities', /\bhdfc sec(?:urities)?\b/gi],
  ['Nuvama', /\bnuvama(?: institutional equities)?/gi],
  ['Jefferies', /\bjefferies\b/gi],
  ['CLSA', /\bclsa\b/gi],
  ['Anand Rathi', /\banand rathi\b(?! wealth)/gi],
  ['Emkay', /\bemkay(?: global)?(?: financial(?: services)?)?/gi],
  ['Nomura', /\bnomura\b/gi],
  ['Citi', /\bciti(?:group)?\b/gi],
  ['Kotak', /\bkotak(?: institutional equities| securities)?\b(?! (?:mahindra|bank|life|mutual|mf|amc|small|neo)\b)/gi],
  ['JM Financial', /\bjm financial\b/gi],
  ['Nirmal Bang', /\bnirmal bang\b/gi],
  ['Elara', /\belara(?: capital| securities)?\b/gi],
  ['Axis Securities', /\baxis (?:securities|sec\b|capital|direct)/gi],
  ['SBI Securities', /\bsbi sec(?:urities)?\b/gi],
  ['Sharekhan', /\bsharekhan\b/gi],
  ['Mirae Asset', /\bmirae(?: asset)?(?: sharekhan)?\b/gi],
  ['Morgan Stanley', /\bmorgan stanley\b/gi],
  ['Goldman Sachs', /\bgoldman(?: sachs)?\b/gi],
  ['UBS', /\bUBS\b/g],
  ['HSBC', /\bhsbc\b/gi],
  ['Bernstein', /\bbernstein\b/gi],
  ['Macquarie', /\bmacquarie\b/gi],
  ['Investec', /\binvestec\b/gi],
  ['Geojit', /\bgeojit(?: financial services| investments)?\b/gi],
  // An ordinary word, so only where it reads as a name.
  ['Choice', /\bChoice (?:Institutional Equities|Equity Broking|Broking)\b|\bChoice(?= (?:sees|recommends|suggests|maintains|initiates|upgrades|downgrades))|(?<=: )Choice$/g],
  ['Centrum', /\bcentrum(?: broking)?\b(?! capital)/gi],
  ['Antique', /\bantique (?:stock )?broking\b/gi],
  ['Ambit', /\bambit(?: capital)?\b/gi],
  ['Systematix', /\bsystematix\b/gi],
  ['Yes Securities', /\byes sec(?:urities)?\b/gi],
  ['BofA', /\bbofa(?: securities)?\b/gi],
  ['JPMorgan', /\bj\.? ?p\.? ?morgan\b/gi],
  ['Religare', /\breligare(?: broking)?\b/gi],
  ['DAM Capital', /\bdam capital\b/gi],
  ['PhillipCapital', /\bphillip ?capital\b/gi],
  ['Equirus', /\bequirus\b/gi],
  ['LKP', /\blkp(?: securities)?\b/gi],
];

const RATING_ACTION: Record<string, BrokerAction> = {
  'strong buy': 'BUY', buy: 'BUY', overweight: 'BUY', outperform: 'BUY', accumulate: 'BUY', add: 'BUY',
  hold: 'HOLD', neutral: 'HOLD', 'equal weight': 'HOLD', equalweight: 'HOLD', 'market perform': 'HOLD',
  sell: 'SELL', reduce: 'SELL', underweight: 'SELL', underperform: 'SELL',
};
const RATING = '(strong buy|buy|overweight|outperform|accumulate|add|hold|neutral|equal[ -]?weight|market perform|sell|reduce|underweight|underperform)\\b(?![ -]?(?:back|off))';
const RATING_PATTERNS = [
  new RegExp(`(?:upgrad|downgrad|cut)\\w*\\b.*?\\bto '?"?${RATING}`, 'i'),
  new RegExp(`(?:initiat|maintain|retain|reiterat|assign|resum|stay|keep)\\w*\\b.{0,60}?\\b${RATING}`, 'i'),
  new RegExp(`\\b${RATING}['"]? (?:rating|call|recommendation|tag)`, 'i'),
  new RegExp(`^['"]?${RATING}\\b.+\\btarget\\b`, 'i'),
  new RegExp(`\\(${RATING}\\)`, 'i'),
];
const BUY_PHRASE = /\b(?:recommend|suggest|advis)\w* buying\b|\b(?:stocks?|shares?) to buy\b/i;
const CALL_CUE = /\bupside\b|\buptick\b|\btarget\b|\bbullish\b|\bbearish\b|\bstock (?:picks|ideas)\b|\bsees \d+(?:\.\d+)?% returns?\b|\binitiat\w* coverage\b/i;

const RS = '(?:Rs\\.?|₹|INR)\\s*([\\d,]+(?:\\.\\d+)?)(?![\\d,.]*\\s*-?(?:cr|crore|lakh|bn|mn|billion|million)\\b)';
const TARGET_PATTERNS = [
  new RegExp(`target.{0,30}?\\bfrom ${RS} to ${RS}`, 'i'),
  new RegExp(`target.{0,30}?\\bto ${RS}`, 'i'),
  new RegExp(`${RS} (?:share |price )*target`, 'i'),
  new RegExp(`target\\D{0,40}?${RS}`, 'i'),
];

const NAME_PATTERNS = [
  new RegExp(`^['"]?${RATING}\\s+(.+?)\\s*(?:[;:]| for target)`, 'i'),
  /\bbuying (.+?)(?: with| at|, sets|[,;]|$)/i,
  /\bcall:\s*(.+?)\s*\(/i,
  /^(.+?) share price target at\b/i,
];

const clean = (s: string) => s.replace(/&#0?39;|&apos;|[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\s+/g, ' ').trim();

/** MoneyControl prints shortened names ("Investment and Fin Co"). */
const expandName = (s: string) => s.replace(/\bFin\b/g, 'Finance').replace(/\bInv\b/g, 'Investment').replace(/\bInds\b/g, 'Industries').replace(/\bCo\b\.?/g, '');

const toNumber = (s: string) => {
  const n = Number(s.replace(/,/g, ''));
  return Number.isFinite(n) && n > 0 ? n : null;
};

function readTarget(text: string): number | null {
  for (const re of TARGET_PATTERNS) {
    const m = re.exec(text);
    if (m) return toNumber(m[m.length - 1]);
  }
  return null;
}

function readUpside(text: string): number | null {
  const m = /(\d+(?:\.\d+)?)% (?:upside|uptick)/i.exec(text) ?? /upside of (\d+(?:\.\d+)?)%/i.exec(text)
    ?? /\bsees (\d+(?:\.\d+)?)% (?:returns?|rally)/i.exec(text);
  // "up to 30%" and "19% to 44%" describe a list, not this stock.
  if (!m || /\bto $/i.test(text.slice(0, m.index)) || /up to \d+(?:\.\d+)?%/i.test(m[0])) return null;
  return Number(m[1]);
}

function readAction(text: string): BrokerAction {
  for (const re of RATING_PATTERNS) {
    const m = re.exec(text);
    if (m) return RATING_ACTION[m[1].toLowerCase().replace('-', ' ')] ?? 'UNRATED';
  }
  if (BUY_PHRASE.test(text)) return 'BUY';
  return 'UNRATED';
}

function findBrokers(text: string): { brokers: string[]; rest: string } {
  const brokers: string[] = [];
  let rest = text;
  for (const [name, re] of BROKERS) {
    const without = rest.replace(re, ' | ');
    if (without !== rest) brokers.push(name);
    rest = without;
  }
  return { brokers, rest };
}

/** The calls one headline states. Empty when it is not a broker call, or cannot say which stock each broker meant. */
export function parseBrokerCalls(item: Pick<HeadlineItem, 'title' | 'description' | 'publisher'>, index: AliasEntry[]): BrokerCall[] {
  let title = clean(item.title);
  if (item.publisher && title.endsWith(` - ${item.publisher}`)) title = title.slice(0, -item.publisher.length - 3);

  const { brokers, rest } = findBrokers(title);
  const isColumn = /\bbroker'?s'? call:/i.test(title);
  let target = readTarget(title);
  if (brokers.length === 0 && !isColumn) return [];
  const action = readAction(title);
  if (action === 'UNRATED' && !CALL_CUE.test(title)) return [];

  let named: string | null = null;
  for (const re of NAME_PATTERNS) {
    const m = re.exec(rest);
    if (m) { named = m[m.length - 1].replace(/^the /i, '').trim(); break; }
  }
  const about = expandName(named ?? rest);
  let symbols = extractSymbolsByName(about, index, 15);
  if (symbols.length === 0) symbols = extractSymbolsByName(about.replace(/ & /g, ' and '), index, 15);

  // A name we cannot place is kept only when the headline prices it in rupees: new listings yes, US stocks no.
  if (symbols.length === 0 && !(named && !named.includes('|') && target !== null)) return [];
  if (symbols.length > 1 && brokers.length > 1) return [];

  const single = symbols.length <= 1 && brokers.length <= 1;
  let calledBy: (string | null)[] = brokers;
  if (isColumn && single && item.description) {
    const text = clean(item.description);
    target ??= readTarget(text);
    const inText = findBrokers(text).brokers;
    if (brokers.length === 0 && inText.length === 1) calledBy = inText;
  }
  if (calledBy.length === 0) calledBy = [null];

  const stocks: (string | null)[] = symbols.length > 0 ? symbols : [null];
  return stocks.flatMap(symbol => calledBy.map(broker => ({
    symbol, broker, action,
    stockName: symbols.length > 1 ? null : named,
    target: single ? target : null,
    upsidePct: single ? readUpside(title) : null,
  })));
}

type StoredCall = { stock: string; broker: string | null; action: string; target: number | null };

const stockKey = (c: Pick<BrokerCall, 'symbol' | 'stockName'>) =>
  c.symbol ?? (c.stockName ?? '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

/** True when an earlier row already says everything this headline says. A row that adds a rating or a target is new
 *  information with its own first-seen time, so it is stored beside the earlier one instead of overwriting it. */
export function isRepeat(call: BrokerCall, stored: StoredCall[]): boolean {
  return stored.some(s => s.stock === stockKey(call) && s.broker === call.broker
    && (call.target === null || s.target === call.target)
    && (call.action === 'UNRATED' || s.action === call.action));
}

export interface StoredBrokerCall {
  id: string; symbol: string | null; stock_name: string | null; broker: string | null; action: BrokerAction;
  target_price: number | null; upside_pct: number | null; headline: string; publisher: string | null; url: string;
  published_at: string; first_seen_at: string;
}

/** Calls first seen in the last `hours`, newest first. Read by the n8n buy-call alerts. */
export async function getBrokerCalls(hours: number, nowMs = Date.now()): Promise<StoredBrokerCall[]> {
  return await dbAll(
    `SELECT id, symbol, stock_name, broker, action, target_price, upside_pct, headline, publisher, url, published_at, first_seen_at
     FROM news_broker_calls WHERE first_seen_at >= ? ORDER BY first_seen_at DESC, id LIMIT 200`,
    [new Date(nowMs - hours * 3_600_000).toISOString()],
  ) as StoredBrokerCall[];
}

const MAX_AGE_MS = 72 * 3_600_000;
const REPEAT_DAYS = 10;

/** Store the new calls in `items`; returns how many were added. */
export async function saveBrokerCalls(items: HeadlineItem[], index: AliasEntry[], nowMs = Date.now()): Promise<number> {
  const found: { call: BrokerCall; item: HeadlineItem; publishedMs: number }[] = [];
  for (const item of items) {
    const publishedMs = Date.parse(item.pubDate);
    if (!(publishedMs > nowMs - MAX_AGE_MS) || publishedMs > nowMs + 3_600_000) continue;
    for (const call of parseBrokerCalls(item, index)) found.push({ call, item, publishedMs });
  }
  if (found.length === 0) return 0;

  const stored = (await dbAll(
    `SELECT symbol, stock_name, broker, action, target_price FROM news_broker_calls WHERE first_seen_at >= ?`,
    [new Date(nowMs - REPEAT_DAYS * 86_400_000).toISOString()],
  ) as { symbol: string | null; stock_name: string | null; broker: string | null; action: string; target_price: number | null }[])
    .map((r): StoredCall => ({
      stock: stockKey({ symbol: r.symbol, stockName: r.stock_name }), broker: r.broker, action: r.action,
      target: r.target_price === null ? null : Number(r.target_price),
    }));

  const rows: unknown[][] = [];
  // Fullest headline first, so one fetch stores a syndicated call once.
  const detail = (c: BrokerCall) => (c.target !== null ? 2 : 0) + (c.action !== 'UNRATED' ? 1 : 0);
  found.sort((a, b) => detail(b.call) - detail(a.call) || a.publishedMs - b.publishedMs);
  for (const { call, item, publishedMs } of found) {
    if (isRepeat(call, stored)) continue;
    stored.push({ stock: stockKey(call), broker: call.broker, action: call.action, target: call.target });
    const publishedAt = new Date(publishedMs).toISOString();
    const id = crypto.createHash('sha1')
      .update([stockKey(call), call.broker, call.action, call.target, publishedAt].join('|')).digest('hex');
    rows.push([
      id, call.symbol, call.stockName?.slice(0, 200) ?? null, call.broker, call.action, call.target, call.upsidePct,
      clean(item.title).slice(0, 500), item.publisher?.slice(0, 200) ?? null, item.feed, item.link.slice(0, 1000),
      publishedAt, new Date(nowMs).toISOString(),
    ]);
  }
  if (rows.length === 0) return 0;
  await dbTransaction(async (tx) => {
    await bulkUpsert(tx, rows, 13, n => `INSERT INTO news_broker_calls
      (id, symbol, stock_name, broker, action, target_price, upside_pct,
       headline, publisher, feed, url, published_at, first_seen_at)
      VALUES ${rowGroups(n, 13)}
      ON CONFLICT (id) DO NOTHING`);
  });
  return rows.length;
}
