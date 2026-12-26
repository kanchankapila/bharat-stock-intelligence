import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({ dbAll: vi.fn(), dbGet: vi.fn(), dbRun: vi.fn() }));
vi.mock('../telegramService', () => ({ sanitizeMarkdown: (s: string) => s, telegramService: { sendMarkdownMessage: vi.fn() } }));

import { toQuoteMap } from '../liveQuotes';
import { eventRisk, readEventRisk, titleNamesCompany, livePlanCheck, sessionAfterPublish } from '../planGuard';
import { dbAll } from '../dbAsync';
import { formatOpenActionableSummary, newAlertLines } from '../planGuardAlerts';

// AF-20261119-21: a plan published at 22:30 IST is judged only against the session that opens after it.
const levels = { entryLow: 100, entryHigh: 104, stop: 96, target: 112 };
const q = (o: Partial<{ price: number; open: number; high: number; low: number }>) =>
  ({ symbol: 'X', price: null, changePct: null, open: null, high: null, low: null, prevClose: null, ...o });

describe('livePlanCheck', () => {
  it('flags a gap below the stop before anything else', () => {
    expect(livePlanCheck(levels, q({ price: 95, open: 94, high: 97, low: 93 }))?.state).toBe('GAPPED_BELOW_STOP');
  });
  it('flags a stop touched intraday and a target touched intraday', () => {
    expect(livePlanCheck(levels, q({ price: 99, open: 101, high: 102, low: 95.5 }))?.state).toBe('STOP_HIT');
    expect(livePlanCheck(levels, q({ price: 110, open: 103, high: 112.5, low: 102 }))?.state).toBe('TARGET_HIT');
    expect(livePlanCheck(levels, q({ price: 100, open: 100, high: 113, low: 95 }))?.state).toBe('STOP_AND_TARGET_TOUCHED');
  });
  it('says do-not-chase only when the entry zone was never offered', () => {
    expect(livePlanCheck(levels, q({ price: 107, open: 106, high: 108, low: 105 }))?.state).toBe('GAPPED_ABOVE_ENTRY');
    expect(livePlanCheck(levels, q({ price: 107, open: 106, high: 108, low: 103 }))?.state).toBe('ABOVE_ENTRY');
  });
  it('reads the zone and below-zone states, and returns null without a price', () => {
    expect(livePlanCheck(levels, q({ price: 102, open: 101, high: 103, low: 100.5 }))).toMatchObject({ state: 'IN_ENTRY_ZONE', invalidated: false });
    expect(livePlanCheck(levels, q({ price: 98, open: 101, high: 101, low: 97.5 }))?.state).toBe('BELOW_ENTRY');
    expect(livePlanCheck(levels, q({}))).toBeNull();
  });
});

describe('sessionAfterPublish', () => {
  const pub = '2026-11-19T17:00:00Z'; // 22:30 IST on the 19th
  it('accepts a live snapshot from the next session only', () => {
    expect(sessionAfterPublish(pub, { asOf: '2026-11-20T04:30:00Z', marketOpen: true })).toBe(true);   // 10:00 IST next day
    expect(sessionAfterPublish(pub, { asOf: '2026-11-19T09:55:00Z', marketOpen: true })).toBe(false);  // the session the plan was built from
    expect(sessionAfterPublish(pub, { asOf: '2026-11-20T03:35:00Z', marketOpen: true })).toBe(false);  // 09:05 IST, before the open
    expect(sessionAfterPublish(pub, { asOf: '2026-11-20T04:30:00Z', marketOpen: false })).toBe(false);
    expect(sessionAfterPublish(pub, { asOf: null, marketOpen: true })).toBe(false);
  });
  it('accepts a same-day session when the plan was published before the open (closed-day morning run)', () => {
    expect(sessionAfterPublish('2026-11-20T01:40:00Z', { asOf: '2026-11-20T05:00:00Z', marketOpen: true })).toBe(true);
  });
});

describe('toQuoteMap', () => {
  it('reads the cached MarketData ARRAY that the routers used to JSON.parse into nothing', () => {
    const m = toQuoteMap([{ symbol: 'RELIANCE', price: 1373, changePct: -0.4, open: 1380, high: 1385, low: 0, prevClose: 1378 }]);
    expect(m.get('RELIANCE')).toMatchObject({ price: 1373, changePct: -0.4, open: 1380, high: 1385, low: null });
    expect(toQuoteMap(JSON.stringify([{ symbol: 'TCS', price: 3100 }])).get('TCS')?.price).toBe(3100);
    expect(toQuoteMap({ INFY: { symbol: 'INFY', lastPrice: 1500, changePercent: 1.2 } }).get('INFY')).toMatchObject({ price: 1500, changePct: 1.2 });
    expect(toQuoteMap('not json').size).toBe(0);
  });
});

describe('eventRisk and alert dedupe', () => {
  it('keeps only headlines naming the symbol and published after the plan', () => {
    const out = eventRisk([{ symbol: 'ABC', publishedAt: '2026-11-19T17:00:00Z' }], [
      { title: 'old', published_at: '2026-11-19T10:00:00Z', symbols_json: '["ABC"]' },
      { title: 'other stock', published_at: '2026-11-20T05:00:00Z', symbols_json: '["XYZ"]' },
      { title: 'auditor resigns', published_at: '2026-11-20T05:30:00Z', symbols_json: '["ABC","XYZ"]' },
    ]);
    expect(out.get('ABC')).toEqual(['auditor resigns']);
  });
  it('shows the two newest headlines when the database returns dates as Date objects (AF-20261226-08)', () => {
    const row = (title: string, day: string) => ({ title, published_at: new Date(`${day}T05:00:00Z`), symbols_json: '["ABC"]' });
    const out = eventRisk([{ symbol: 'ABC', publishedAt: '2026-12-15T17:00:00Z' }], [
      row('Friday', '2026-12-18'), row('Monday', '2026-12-21'), row('Wednesday', '2026-12-16'),
    ]);
    expect(out.get('ABC')).toEqual(['Monday', 'Friday']);
  });
  it('reads every bearish headline since the oldest plan, not the newest 500 (AF-20261226-08)', async () => {
    vi.mocked(dbAll).mockReset().mockResolvedValue([]);
    await readEventRisk([{ symbol: 'ABC', publishedAt: '2026-12-15T17:00:00Z' }]);
    expect(vi.mocked(dbAll).mock.calls[0][0]).toContain('news_sentiment_items');
    expect(vi.mocked(dbAll).mock.calls[0][0]).not.toMatch(/LIMIT/i);
  });
  it('disqualifies generic syndicated macro news even if symbols_json was erroneously tagged', () => {
    const out = eventRisk([{ symbol: 'LODHA', publishedAt: '2026-11-19T17:00:00Z' }], [
      { title: 'Gold imports into India decline 40%', published_at: '2026-11-20T05:30:00Z', symbols_json: '["LODHA"]' },
      { title: 'India tests JWALA MK-1 anti-drone missile at Pokhran', published_at: '2026-11-20T05:35:00Z', symbols_json: '["LODHA"]' },
      { title: 'Lodha Developers Q2 net profit jumps 40%', published_at: '2026-11-20T05:40:00Z', symbols_json: '["LODHA"]' },
    ]);
    expect(out.get('LODHA')).toEqual(['Lodha Developers Q2 net profit jumps 40%']);
  });
  it('does not send a "stocks to buy" article as bad news, unless its title names the symbol (AF-20261223-11)', () => {
    const plans = [{ symbol: 'TECHM', publishedAt: '2026-12-17T17:00:00Z' }];
    const at = { published_at: '2026-12-21T05:30:00Z', symbols_json: '["TECHM"]' };
    expect(eventRisk(plans, [
      { title: 'Best 3 stocks to buy: Nestle India, Tech Mahindra, LT by Sumeet Bagadia', ...at },
      { title: 'Stock Market Live: Stock to buy today: Cohance Lifesciences (₹575) – BUY', ...at },
    ]).has('TECHM')).toBe(false);
    expect(eventRisk(plans, [{ title: 'Drop TECHM from your stocks to buy: auditor resigns', ...at }]).has('TECHM')).toBe(true);
  });
  it('does not count articles explaining a split or bonus as bad news once it took effect (AF-20261223-40)', () => {
    const plans = [{ symbol: 'BOSCHLTD', publishedAt: '2026-12-22T17:01:00Z' }];
    const at = { published_at: '2026-12-23T05:45:00Z', symbols_json: '["BOSCHLTD"]' };
    const news = [
      { title: "Why did Bosch crash 95% today? Here's how the auto ancillary stock adjusted for bonus and split", ...at },
      { title: 'Bosch splits its India business as chief executive quits', ...at },
    ];
    expect(eventRisk(plans, news, new Set(['BOSCHLTD'])).get('BOSCHLTD')).toEqual([news[1].title]);
    expect(eventRisk(plans, news).get('BOSCHLTD')).toHaveLength(2);
  });
  it('counts an article tagged with several stocks for the one its title names (AF-20261225-06)', () => {
    const plans = [{ symbol: 'BOSCHLTD', publishedAt: '2026-12-23T17:00:00Z' }, { symbol: 'MARUTI', publishedAt: '2026-12-23T17:00:00Z' }];
    const news = [{ title: 'Nifty Auto falls over 1%: Bosch plunges 11%', published_at: '2026-12-24T05:30:00Z', symbols_json: '["BOSCHLTD","MARUTI","TVSMOTOR","EICHERMOT"]' }];
    const names = new Map([['BOSCHLTD', 'Bosch Limited'], ['MARUTI', 'Maruti Suzuki India Limited']]);
    const out = eventRisk(plans, news, new Set(), names);
    expect(out.get('BOSCHLTD')).toEqual([news[0].title]);
    expect(out.has('MARUTI')).toBe(false);
  });
  it.each([
    ['Tata Motors PV shares slip 4%', 'Tata Steel Limited', false],
    ['Tata Steel slides as duty ends', 'Tata Steel Limited', true],
    ['Radico Khaitan falls 6%', 'Khaitan (India) Limited', false],
    ['IT stocks slip on weak guidance - Kotak Neo', 'Kotak Mahindra Bank Limited', false],
    ['Adani Green tumbles', 'Adani Total Gas Limited', false],
    ['HeroMoto and Hero FinCorp fall', 'Hero MotoCorp Limited', true],
    ['Belgium votes', 'BEL', false],
    ['Anything', undefined, false],
  ])('titleNamesCompany(%s, %s) is %s', (title, name, want) => {
    expect(titleNamesCompany(title, name)).toBe(want);
  });
  it('filters multi-stock roundup and broker-picks headlines that do not isolate the symbol', () => {
    const out = eventRisk(
      [
        { symbol: 'LGEINDIA', publishedAt: '2026-11-25T17:00:00Z' },
        { symbol: 'HINDUNILVR', publishedAt: '2026-11-25T17:00:00Z' },
        { symbol: 'ABC', publishedAt: '2026-11-25T17:00:00Z' },
      ],
      [
        { title: 'Nifty 500: Siemens Energy India jumps 7% as profit surges 82%', published_at: '2026-11-26T05:30:00Z', symbols_json: '["LGEINDIA","SIEMENS"]' },
        { title: "Pankaj Pandey's stock picks: Why HUL, LG Electronics and HDFC", published_at: '2026-11-26T05:15:00Z', symbols_json: '["HINDUNILVR","LGEINDIA","HDFCBANK"]' },
        { title: 'Sector wrap: IT & Pharma drag benchmark lower', published_at: '2026-11-26T05:20:00Z', symbols_json: '["ABC","DEF","GHI"]' },
      ],
    );
    expect(out.has('LGEINDIA')).toBe(false);
    expect(out.has('HINDUNILVR')).toBe(false);
    expect(out.has('ABC')).toBe(false);
  });
  it('sends each key once per day', () => {
    const first = newAlertLines([{ key: 'A:STOP_HIT', line: 'a' }, { key: 'B:news:x', line: 'b' }], []);
    expect(first.lines).toEqual(['a', 'b']);
    const again = newAlertLines([{ key: 'A:STOP_HIT', line: 'a' }, { key: 'A:TARGET_HIT', line: 'c' }], first.sent);
    expect(again.lines).toEqual(['c']);
  });
  it('sends a headline once when it is reposted with the publisher added (AF-20261223-41)', () => {
    const news = (h: string) => ({ key: `TECHM:news:${h}`, line: h });
    const first = newAlertLines([news('Sensex, Nifty slip as Tech Mahindra drags')], []);
    expect(newAlertLines([news('Sensex, Nifty slip as Tech Mahindra drags - BusinessLine')], first.sent).lines).toEqual([]);
    expect(newAlertLines([news('Sensex, Nifty slip as Tech Mahindra drags again')], first.sent).lines).toHaveLength(1);
    const long = newAlertLines([news('Tech Mahindra - auditor resigns')], []);
    expect(newAlertLines([news('Tech Mahindra - results delayed')], long.sent).lines).toHaveLength(1);
  });
});

describe('formatOpenActionableSummary', () => {
  it('formats executable IN_ENTRY_ZONE / BELOW_ENTRY picks and omits summary when none exist', () => {
    expect(formatOpenActionableSummary([], '2026-11-26')).toBeNull();
    const msg = formatOpenActionableSummary(
      [
        { symbol: 'INFY', price: 1510, entryLow: 1500, entryHigh: 1520, stop: 1470, target: 1580, state: 'IN_ENTRY_ZONE' },
        { symbol: 'TCS', price: 3980, entryLow: 4000, entryHigh: 4050, stop: 3920, target: 4200, state: 'BELOW_ENTRY' },
      ],
      '2026-11-26',
    );
    expect(msg).toContain('Market-Open Actionable Check');
    expect(msg).toContain('INFY');
    expect(msg).toContain('in entry zone');
    expect(msg).toContain('TCS');
    expect(msg).toContain('below entry, above stop');
  });
});

describe('routers read live quotes through loadLiveQuotes', () => {
  it('no router parses the live-stocks-bulk cache itself (it is an array; JSON.parse threw into an EOD fallback)', () => {
    for (const f of ['routers/commandCenter.router.ts', 'routers/scoring.router.ts']) {
      const src = readFileSync(join(__dirname, '..', f), 'utf8');
      expect(src.includes("'live-stocks-bulk'"), f).toBe(false);
      expect(src.includes('loadLiveQuotes()'), f).toBe(true);
    }
  });
});

