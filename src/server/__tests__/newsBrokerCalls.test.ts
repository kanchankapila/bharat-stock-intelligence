import { describe, it, expect } from 'vitest';
import { buildAliasIndex } from '../newsEntityTagger';
import { dbAll, dbRun } from '../dbAsync';
import { BROKER_CALL_ALIASES, getBrokerCalls, isRepeat, parseBrokerCalls, saveBrokerCalls } from '../newsBrokerCalls';

const index = buildAliasIndex([
  ['HAL', 'Hindustan Aeronautics Limited'], ['CHOLAFIN', 'Cholamandalam Investment and Finance Company Limited'],
  ['RAMCOCEM', 'The Ramco Cements Limited'], ['LAURUSLABS', 'Laurus Labs Limited'], ['AUBANK', 'AU Small Finance Bank Limited'],
  ['HDFCBANK', 'HDFC Bank Limited'], ['ADANIPORTS', 'Adani Ports and Special Economic Zone Limited'], ['ADANIPOWER', 'Adani Power Limited'],
  ['MOTILALOFS', 'Motilal Oswal Financial Services Limited'], ['ICICIBANK', 'ICICI Bank Limited'], ['KOTAKBANK', 'Kotak Mahindra Bank Limited'],
  ['TATACAP', 'Tata Capital Limited'], ['AJAXENGG', 'Ajax Engineering Limited'], ['DRREDDY', "Dr. Reddy's Laboratories Limited"],
  ['NORTHARC', 'Northern Arc Capital Limited'], ['COROMANDEL', 'Coromandel International Limited'], ['RRKABEL', 'R R Kabel Limited'],
  ['TATAPOWER', 'Tata Power Company Limited'], ['AXISBANK', 'Axis Bank Limited'], ['INDIGO', 'InterGlobe Aviation Limited'], ['FIRSTCRY', 'Brainbees Solutions Limited'], ['HINDUNILVR', 'Hindustan Unilever Limited'],
].map(([symbol, name]) => ({ symbol, name })), BROKER_CALL_ALIASES);

const parse = (title: string, publisher?: string, description?: string) => parseBrokerCalls({ title, publisher, description }, index);
const one = (title: string, publisher?: string, description?: string) => {
  const calls = parse(title, publisher, description);
  expect(calls).toHaveLength(1);
  return calls[0];
};

// Real headlines, 21 to 26 December 2026, unless marked constructed.
describe('parseBrokerCalls', () => {
  it.each([
    ['Buy Cholamandalam Investment and Fin Co; target of Rs 2050: Motilal Oswal - TradingView', 'TradingView', 'CHOLAFIN', 'Motilal Oswal', 'BUY', 2050],
    ['Hindustan Aeronautics Share Price Target at Rs 6,700: Emkay Global Financial Services - TopNews', 'TopNews', 'HAL', 'Emkay', 'UNRATED', 6700],
    ['Northern Arc Capital Share Price Target at Rs 315: Motilal Oswal - TopNews', 'TopNews', 'NORTHARC', 'Motilal Oswal', 'UNRATED', 315],
    ['Neutral The Ramco Cements Ltd For Target Rs.790 by Motilal Oswal Financial Services Ltd - Investment Guru India', 'Investment Guru India', 'RAMCOCEM', 'Motilal Oswal', 'HOLD', 790],
    ['Motilal Oswal sets Rs 790 target for The Ramco Cements, maintains Neutral rating - FlipItMoney', 'FlipItMoney', 'RAMCOCEM', 'Motilal Oswal', 'HOLD', 790],
    ['Laurus Labs stock upgraded to Buy by Jefferies at Rs 3,350 target - AD HOC NEWS', 'AD HOC NEWS', 'LAURUSLABS', 'Jefferies', 'BUY', 3350],
    ["Citi maintains Buy on Dr. Reddy's at ₹1515 amid USFDA regulatory actions - scanx.trade", 'scanx.trade', 'DRREDDY', 'Citi', 'BUY', null],
    // constructed: no sell or downgrade appeared in the sample
    ['Kotak Institutional Equities downgrades Tata Power to Sell from Reduce, cuts target price from Rs 400 to Rs 340', undefined, 'TATAPOWER', 'Kotak', 'SELL', 340],
    ['CLSA maintains underperform on Kotak Mahindra Bank, target Rs 1,650', undefined, 'KOTAKBANK', 'CLSA', 'SELL', 1650],
  ])('%s', (title, publisher, symbol, broker, action, target) => {
    expect(one(title, publisher)).toMatchObject({ symbol, broker, action, target });
  });

  it('reads the stated upside, and not one that covers a list', () => {
    expect(one('Nuvama initiates Buy on Adani Power shares, sees 16% upside. Why is it bullish on multibagger that rallied'))
      .toMatchObject({ symbol: 'ADANIPOWER', broker: 'Nuvama', action: 'BUY', upsidePct: 16 });
    expect(one('Ajax Engineering eyes $15.1 bn market after Veerya acquisition; Nuvama sees 24% upside'))
      .toMatchObject({ symbol: 'AJAXENGG', action: 'UNRATED', upsidePct: 24 });
    expect(one('RR Kabel shares fall 38% in 3 months - Is R R Kabel a value buy now? Choice sees 50% returns; check target price'))
      .toMatchObject({ symbol: 'RRKABEL', broker: 'Choice', upsidePct: 50 });
  });

  it.each([
    ["Coromandel Shares In Focus As HDFC Sec Initiates Coverage With 'Buy' Rating; Check Target Price", 'COROMANDEL', 'HDFC Securities', 'BUY', null, null],
    ['Cholamandalam Shares: Motilal Oswal Remains Bullish Amid Multiple Growth Triggers; Check Target Price', 'CHOLAFIN', 'Motilal Oswal', 'UNRATED', null, null],
    ['RR Kabel shares fall 38% in 3 months - Is cable stock a value buy now? Choice sees 50% returns; check target price', 'RRKABEL', 'Choice', 'UNRATED', null, 50],
    ['FirstCry share price target Kotak: Stock rises on raised Rs 215 target', 'FIRSTCRY', 'Kotak', 'UNRATED', 215, null],
    ['IndiGo domestic flights down 5%: Why Nuvama still sees 16% upside', 'INDIGO', 'Nuvama', 'UNRATED', null, 16],
    ['Adani Power: Up 50% from 52-week low, Nuvama initiates coverage; says this', 'ADANIPOWER', 'Nuvama', 'UNRATED', null, null],
  ])('reads a headline that uses the short name: %s', (title, symbol, broker, action, target, upsidePct) => {
    expect(one(title)).toMatchObject({ symbol, broker, action, target, upsidePct });
  });

  it('gives each stock of a list its own row, without the shared figure', () => {
    const calls = parse("31% Uptick Potential: Jefferies Initiates 'Buy' Ratings On AU Bank, HAL, And Laurus Labs: Check Target Prices");
    expect(calls.map(c => c.symbol)).toEqual(['AUBANK', 'HAL', 'LAURUSLABS']);
    expect(calls.every(c => c.broker === 'Jefferies' && c.action === 'BUY' && c.target === null && c.upsidePct === null)).toBe(true);
    expect(parse("Emkay’s top stock picks for 2027: HDFC Bank, Adani Ports, 9 others with up to 37% upside potential")
      .map(c => [c.symbol, c.broker, c.upsidePct])).toEqual([['HDFCBANK', 'Emkay', null], ['ADANIPORTS', 'Emkay', null]]);
  });

  it('gives each broker its own row when they share one stock', () => {
    expect(parse('Tata Group stock to buy: Why are Nuvama, JM Financial bullish on Tata Capital? Brokerages see up to 30% rally')
      .map(c => [c.symbol, c.broker, c.target])).toEqual([['TATACAP', 'Nuvama', null], ['TATACAP', 'JM Financial', null]]);
  });

  it('keeps a priced new listing it cannot place yet', () => {
    expect(one('Buy Carlsberg India; target of Rs 580: Anand Rathi'))
      .toMatchObject({ symbol: null, stockName: 'Carlsberg India', broker: 'Anand Rathi', action: 'BUY', target: 580 });
  });

  it("reads BusinessLine's column, with the broker taken from the summary", () => { // summary constructed
    expect(one("Broker's Call: Coromandel International (Buy)", undefined, 'Target: ₹2,423. Prabhudas Lilladher expects volumes to recover'))
      .toMatchObject({ symbol: 'COROMANDEL', broker: 'Prabhudas Lilladher', action: 'BUY', target: 2423 });
  });

  it.each([
    'HSBC raises Gilead Sciences price target to $200, maintains Buy',
    'UBS Lifts Informa PT, Maintains Buy Rating',
    'Broadcom stock rises as this analyst upgrades AVGO to Buy',
    'This medtech stock hit 52-week high; Motilal sees 22% upside on acquisitions, new launches',
    'Defence Stock to Buy Now for an Upside of 30%; Recommended by Elara Capital',
    'Top 10 stocks rated ‘Buy’ this week: Brokerages see 19% to 44% upside',
    'Tata Power Share Price Near Yearly Low: Brokerage Targets',
    '3 ‘Buy’ recommendations by Jefferies with 17% to 33% upside potential',
    'ICICI Bank shares gain as Motilal Oswal Financial Services reports record profit', // constructed
  ])('stores nothing for: %s', (title) => {
    expect(parse(title)).toEqual([]);
  });

  it('does not take a buyback or a sell-off for a rating', () => { // constructed
    expect(parse('Jefferies stays with Tata Power target through sell-off')[0].action).toBe('UNRATED');
    expect(parse('Tata Power buyback: Jefferies keeps buyback target view')[0].action).toBe('UNRATED');
  });
});

describe('isRepeat', () => {
  const call = { symbol: 'HAL', stockName: null, broker: 'Emkay', action: 'BUY' as const, target: 6700, upsidePct: null };
  const stored = [{ stock: 'HAL', broker: 'Emkay', action: 'BUY', target: 6700 }];
  it('drops a syndicated copy and a vaguer version', () => {
    expect(isRepeat(call, stored)).toBe(true);
    expect(isRepeat({ ...call, action: 'UNRATED', target: null }, stored)).toBe(true);
  });
  it('keeps a new target, a new rating and another broker', () => {
    expect(isRepeat({ ...call, target: 7000 }, stored)).toBe(false);
    expect(isRepeat({ ...call, action: 'SELL' }, stored)).toBe(false);
    expect(isRepeat({ ...call, broker: 'Jefferies' }, stored)).toBe(false);
  });
});

describe('saveBrokerCalls', () => {
  it('stores a syndicated call once, keeps the first-seen time, and adds a later target beside it', async () => {
    const now = Date.parse('2026-12-24T12:00:00Z');
    const item = (title: string, pubDate: string, publisher?: string) => ({ title, pubDate, publisher, link: `https://x/${title.length}`, feed: 'test' });
    await dbRun('DELETE FROM news_broker_calls');
    const copies = [
      item('Motilal Oswal suggests buying Cholamandalam Inv & Fin Co, sets target at Rs 2050', 'Thu, 24 Dec 2026 06:01:20 GMT'),
      item('Buy Cholamandalam Investment and Fin Co; target of Rs 2050: Motilal Oswal', 'Thu, 24 Dec 2026 05:03:00 GMT'),
      item('Buy Laurus Labs; target of Rs 3350: Jefferies', 'Thu, 10 Dec 2026 05:03:00 GMT'), // too old
      item('Buy Laurus Labs; target of Rs 3350: Jefferies', ''),
    ];
    expect(await saveBrokerCalls(copies, index, now)).toBe(1);
    expect(await saveBrokerCalls(copies, index, now + 900_000)).toBe(0);
    const rows = await dbAll('SELECT symbol, target_price, published_at, first_seen_at FROM news_broker_calls') as
      { symbol: string; target_price: number; published_at: Date; first_seen_at: Date }[];
    expect(rows).toHaveLength(1);
    expect(rows[0]).toMatchObject({ symbol: 'CHOLAFIN', target_price: 2050 });
    expect(new Date(rows[0].published_at).toISOString()).toBe('2026-12-24T05:03:00.000Z');
    expect(new Date(rows[0].first_seen_at).toISOString()).toBe('2026-12-24T12:00:00.000Z');

    expect(await saveBrokerCalls([item('Buy Cholamandalam Investment and Fin Co; target of Rs 2200: Motilal Oswal', 'Thu, 24 Dec 2026 11:00:00 GMT')], index, now)).toBe(1);
  });

  it('getBrokerCalls returns what was first seen in the period, newest first', async () => {
    const now = Date.parse('2026-12-24T12:00:00Z');
    const item = (stock: string, target: number) => ({ title: `Buy ${stock}; target of Rs ${target}: Jefferies`, pubDate: 'Thu, 24 Dec 2026 05:03:00 GMT', link: `https://x/${target}`, feed: 'test' });
    await dbRun('DELETE FROM news_broker_calls');
    await saveBrokerCalls([item('Laurus Labs', 3350)], index, now - 5 * 3_600_000);
    await saveBrokerCalls([item('HDFC Bank', 1200)], index, now - 2 * 3_600_000);
    await saveBrokerCalls([item('Tata Power Company', 500)], index, now - 3_600_000);
    const rows = await getBrokerCalls(3, now);
    expect(rows.map(r => [r.symbol, r.broker, r.action, r.target_price])).toEqual([['TATAPOWER', 'Jefferies', 'BUY', 500], ['HDFCBANK', 'Jefferies', 'BUY', 1200]]);
    expect(rows[0]).toMatchObject({ url: 'https://x/500', headline: 'Buy Tata Power Company; target of Rs 500: Jefferies' });
  });
});
