import { describe, expect, test } from 'vitest';
// @ts-ignore -- plain JavaScript, copied into n8n Code nodes by n8n/build.mjs
import { applySent, evaluateBrokerCalls, evaluateHealth, evaluateNotLive, evaluatePickNews, filingKind, filingSubject, isMajorFiling, newsCut, newsHours } from '../../../n8n/logic.mjs';
// @ts-ignore
import { WORKFLOWS } from '../../../n8n/build.mjs';
// @ts-ignore
import { planDeploy } from '../../../scripts/lib/deployPlan.mjs';
import fs from 'node:fs';
import path from 'node:path';

const MIN = 60_000;
const T0 = Date.parse('2026-12-28T06:00:00Z'); // 11:30 IST
const ok = (body: unknown = {}) => ({ statusCode: 200, body });
const newsOk = (rows: unknown[] = [{ id: 'x' }]) => ok({ result: { data: { json: rows } } });
const healthy = () => ({ site: ok(), worker: ok({ db: 'ok' }), ml: ok(), scores: ok(), news: newsOk() });
const refused = { error: { message: 'ECONNREFUSED' } };

/** Runs the check every 2 minutes, as the schedule does, and collects what is sent. */
function run(state: any, from: number, minutes: number, probes: () => any, delivered = true) {
  const sent: any[] = [];
  let now = from;
  for (; now < from + minutes * MIN; now += 2 * MIN) {
    const r = evaluateHealth(state, probes(), now);
    state = delivered ? applySent(r.state, r.messages, now) : r.state;
    sent.push(...r.messages.map((m: any) => ({ ...m, at: (now - from) / MIN })));
  }
  return { state, sent, now };
}
const warm = () => run({}, T0, 80, healthy);

describe('problem alerts', () => {
  test('stays silent while everything works, and through a normal restart', () => {
    const w = warm();
    expect(w.sent).toEqual([]);
    const down = run(w.state, w.now, 4, () => ({ ...healthy(), site: refused, news: refused }));
    const back = run(down.state, down.now, 60, healthy);
    expect([...down.sent, ...back.sent]).toEqual([]);
  });

  test('one message when the site stays down, one when it returns', () => {
    const w = warm();
    const down = run(w.state, w.now, 60, () => ({ ...healthy(), site: refused, news: refused }));
    expect(down.sent.map((m) => [m.key, m.kind, m.at])).toEqual([['site', 'down', 6], ['siteStuck', 'down', 20]]);
    const back = run(down.state, down.now, 30, healthy);
    expect(back.sent.map((m) => [m.key, m.kind])).toEqual([['site', 'up']]);
    expect(back.sent[0].text).toContain('60 minutes');
  });

  test('a message Telegram refused is offered again on the next run', () => {
    const w = warm();
    const down = run(w.state, w.now, 10, () => ({ ...healthy(), site: refused, news: refused }), false);
    expect(down.sent.map((m) => m.at)).toEqual([6, 8]);
  });

  test('a long outage is repeated every 12 hours, not every check', () => {
    const w = warm();
    const down = run(w.state, w.now, 25 * 60, () => ({ ...healthy(), site: refused, news: refused }));
    expect(down.sent.filter((m) => m.key === 'site').map((m) => m.at)).toEqual([6, 726, 1446]);
    expect(down.sent.filter((m) => m.key === 'site')[1].text).toContain('Still down');
    expect(down.sent.filter((m) => m.key === 'siteStuck')).toHaveLength(1);
  });

  test('gives the services time to start after the laptop slept or restarted', () => {
    const w = warm();
    const wake = w.now + 8 * 60 * MIN;
    const boot = run(w.state, wake, 10, () => ({ site: refused, worker: refused, ml: refused, scores: refused, news: refused }));
    const up = run(boot.state, boot.now, 60, healthy);
    expect([...boot.sent, ...up.sent]).toEqual([]);
    const never = run(w.state, wake, 30, () => ({ ...healthy(), site: refused, news: refused }));
    expect(never.sent.map((m) => [m.key, m.at])).toEqual([['site', 16]]);
  });

  test('a database fault is named as the database, not as the site', () => {
    const w = warm();
    const r = run(w.state, w.now, 30, () => ({ ...healthy(), worker: ok({ db: 'error: refused' }), news: { statusCode: 500 } }));
    expect(r.sent.map((m) => m.key)).toEqual(['db']);
  });

  test('concludes nothing about the database when nothing can see it', () => {
    const w = warm();
    const r = run(w.state, w.now, 60, () => ({ ...healthy(), site: refused, worker: refused, news: refused }));
    expect(r.sent.map((m) => m.key).sort()).toEqual(['site', 'siteStuck', 'worker']);
  });

  test('stopped background jobs are reported only once the site has been up for an hour', () => {
    const w = warm();
    const idle = () => ({ ...healthy(), news: newsOk([]) });
    const sent = run(w.state, w.now, 30, idle).sent;
    expect(sent.map((m) => m.key)).toEqual(['jobs']);
    // 2026-12-28: the laptop had no internet for four hours and the message blamed the scheduler.
    expect(sent[0].text).toMatch(/internet/);
    expect(sent[0].text).not.toMatch(/Background jobs have stopped/);
    expect(run({}, T0, 60, idle).sent).toEqual([]);
  });

  // 2026-12-31: the site froze at 10:30 and stayed down until the laptop was restarted at 13:00.
  test('a site that stays down gets one message saying to restart the laptop', () => {
    const w = warm();
    const short = run(w.state, w.now, 18, () => ({ ...healthy(), site: refused, news: refused }));
    expect(short.sent.map((m) => m.key)).toEqual(['site']);
    const long = run(w.state, w.now, 30, () => ({ ...healthy(), site: refused, news: refused }));
    const stuck = long.sent.filter((m) => m.key === 'siteStuck');
    expect(stuck.map((m) => m.at)).toEqual([20]);
    expect(stuck[0].text).toContain('pm2 restart bharat-server');
    expect(stuck[0].text).toContain('restart the laptop');
    const back = run(long.state, long.now, 30, healthy);
    expect(back.sent.map((m) => [m.key, m.kind])).toEqual([['site', 'up']]);
    expect(run(back.state, back.now, 30, () => ({ ...healthy(), site: refused, news: refused })).sent.map((m) => m.key)).toEqual(['site', 'siteStuck']);
  });
});

describe('laptop power alerts', () => {
  const at = (iso: string) => Date.parse(`${iso}+05:30`);
  const power = (plugged: boolean, percent: number | null) => () => ({ ...healthy(), worker: ok({ db: 'ok', power: { plugged, percent } }) });
  const from = (iso: string) => run({}, at(iso) - 20 * MIN, 20, power(true, 100));

  test('unplugged in market hours or during the evening jobs: one message after 10 minutes, one when plugged in', () => {
    for (const start of ['2026-12-31T09:30:00', '2026-12-31T18:40:00']) {
      const w = from(start);
      const off = run(w.state, w.now, 60, power(false, 84));
      expect(off.sent.map((m) => [m.key, m.at]), start).toEqual([['unplugged', 10]]);
      expect(off.sent[0].text).toContain('84%');
      const on = run(off.state, off.now, 20, power(true, 84));
      expect(on.sent.map((m) => [m.key, m.kind]), start).toEqual([['unplugged', 'up']]);
      expect(on.sent[0].text).not.toContain('down for');
    }
  });

  test('a short unplug, and one outside those hours or at the weekend, is not reported', () => {
    const w = from('2026-12-31T10:00:00');
    const blip = run(w.state, w.now, 8, power(false, 98));
    expect([...blip.sent, ...run(blip.state, blip.now, 20, power(true, 99)).sent]).toEqual([]);
    for (const start of ['2026-12-31T06:12:00', '2026-12-31T16:10:00', '2027-01-02T11:00:00']) {
      const q = from(start);
      expect(run(q.state, q.now, 60, power(false, 90)).sent, start).toEqual([]);
    }
  });

  test('a low battery is reported at any hour, and one all-clear covers both messages', () => {
    const night = from('2027-01-03T02:00:00');
    const low = run(night.state, night.now, 30, power(false, 30));
    expect(low.sent.map((m) => [m.key, m.at])).toEqual([['battery', 0]]);
    expect(run(low.state, low.now, 10, power(true, 31)).sent.map((m) => [m.key, m.kind])).toEqual([['battery', 'up']]);

    const day = from('2026-12-31T10:00:00');
    const first = run(day.state, day.now, 20, power(false, 35));
    const then = run(first.state, first.now, 20, power(false, 29));
    expect([...first.sent, ...then.sent].map((m) => m.key)).toEqual(['unplugged', 'battery']);
    const on = run(then.state, then.now, 20, power(true, 30));
    expect(on.sent.map((m) => [m.key, m.kind])).toEqual([['unplugged', 'up']]);
    expect(run(on.state, on.now, 20, power(false, 29)).sent.map((m) => m.key)).toEqual(['battery', 'unplugged']);
  });

  test('replays 31 December 2026: told at 09:10, with about two hours left', () => {
    const w = run({}, at('2026-12-31T05:50:00'), 22, power(true, 100));
    let state = w.state;
    const sent: any[] = [];
    for (let now = at('2026-12-31T06:14:00'); now < at('2026-12-31T11:20:00'); now += 2 * MIN) {
      const percent = Math.round(100 - ((now - at('2026-12-31T06:12:00')) / (278 * MIN)) * 95);
      const r = evaluateHealth(state, power(false, Math.max(3, percent))(), now);
      state = applySent(r.state, r.messages, now);
      sent.push(...r.messages.map((m: any) => [m.key, now]));
    }
    expect(sent[0]).toEqual(['unplugged', at('2026-12-31T09:10:00')]);
    expect(sent[1][0]).toBe('battery');
    expect(sent[1][1]).toBeLessThan(at('2026-12-31T09:45:00'));
    expect(sent).toHaveLength(2);
  });

  test('concludes nothing without a reading, and an unknown charge is not called low', () => {
    const w = from('2026-12-31T10:00:00');
    expect(run(w.state, w.now, 60, () => ({ ...healthy(), worker: ok({ db: 'ok', power: null }) })).sent).toEqual([]);
    expect(run(w.state, w.now, 60, healthy).sent).toEqual([]);
    const unknown = run(w.state, w.now, 60, power(false, null)).sent;
    expect(unknown.map((m) => m.key)).toEqual(['unplugged']);
    expect(unknown[0].text).not.toMatch(/null|%/);
  });
});

const pick = (symbol: string) => ({ symbol });
const filing = (id: string, symbols: string[], subject: string, extra = {}) => ({
  id, source: 'NSE Announcements', symbols_json: JSON.stringify(symbols), published_at: new Date(T0 - 5 * MIN).toISOString(),
  summary: `X Limited has informed the Exchange about ${subject} |SUBJECT: ${subject}`, url: 'https://nsearchives.nseindia.com/a.pdf', impact: 'LOW', ...extra,
});
const base = { picks: [pick('INFY'), pick('BEL')], flags: { rows: [] as any[] }, actions: [] as any[], news: [[]] as any[][] };
const seeded = { lastRun: T0 - 15 * MIN, seen: {} };

describe('news on current picks', () => {
  test('routine filings are dropped and major ones kept', () => {
    const s = (subject: string, body = '') => `X has informed the Exchange about ${body || subject} |SUBJECT: ${subject}`;
    for (const major of ['Acquisition', 'Bagging/Receiving of orders/contracts', 'Awarding of order(s)/contract(s)', 'Outcome of Board Meeting',
      'Board Meeting Intimation', 'Monthly Business Updates', 'Record Date', 'Corporate Insolvency Resolution Process', 'Amalgamation/Merger']) {
      expect(isMajorFiling(s(major), 'NSE Announcements'), major).toBe(true);
    }
    for (const routine of ['Copy of Newspaper Publication', 'Analysts/Institutional Investor Meet/Con. Call Updates', 'Trading Window',
      'ESOP/ESOS/ESPS', 'Shareholders meeting', 'General Updates', 'Credit Rating- Others', 'Allotment of Securities',
      // AF-20261228-05: stopped by the owner on 2026-12-28; these did not visibly move prices.
      'Alteration Of Capital and Fund Raising-XBRL', 'Commencement of commercial production/operations', 'Pendency of Litigation(s)/dispute(s) or the outcome',
      'Credit Rating- Revision', 'Sale or disposal', 'Resignation of Director/KMP/SMP', 'Change in Auditors', 'Scheme of Arrangement', 'Record Date Updates',
      'Action(s) taken or orders passed']) {
      expect(isMajorFiling(s(routine), 'NSE Announcements'), routine).toBe(false);
    }
    expect(isMajorFiling(s('General Updates', 'issue of bonus shares in the ratio 1:1'), 'NSE Announcements')).toBe(true);
    expect(isMajorFiling(s('ESOP/ESOS/ESPS', 'bonus shares to staff'), 'NSE Announcements')).toBe(false);
    expect(isMajorFiling('', 'NSE Announcements')).toBe(false);
    expect(filingSubject('a |SUBJECT: Record  Date ')).toBe('Record Date');
  });

  test('sends a filing of a picked stock once, and none for other stocks or passing mentions', () => {
    const news = [[filing('1', ['INFY'], 'Acquisition'), filing('2', ['TCS'], 'Acquisition'), filing('3', ['TCS', 'INFY'], 'Acquisition')]];
    const r = evaluatePickNews(seeded, { ...base, news }, T0);
    expect(r.messages.flatMap((m: any) => m.keys)).toEqual(['filing:1', 'event:INFY:acquisition']);
    expect(r.messages[0].text).toContain('Open the filing');
    expect(r.state.seen).toEqual({}); // recorded only after Telegram accepts it
    const again = evaluatePickNews({ ...r.state, seen: { 'filing:1': T0 } }, { ...base, news }, T0 + 15 * MIN);
    expect(again.messages).toEqual([]);
  });

  test('the first run remembers old filings without sending them, but does send coming events', () => {
    const inputs = { ...base, news: [[filing('1', ['INFY'], 'Acquisition')]], actions: [{ symbol: 'BEL', action_type: 'SPLIT', ex_date: '2027-01-08' }] };
    const r = evaluatePickNews({}, inputs, T0);
    expect(r.messages.flatMap((m: any) => m.keys)).toEqual(['action:BEL:stock split:2027-01-08']);
    expect(Object.keys(r.state.seen)).toEqual(['filing:1']);
  });

  test('results date counts from the day the figure was computed, within the next week', () => {
    const rows = [{ symbol: 'INFY', date: '2026-12-25', days_to_next_results: 6 }, { symbol: 'BEL', date: '2026-12-25', days_to_next_results: 40 },
      { symbol: 'TCS', date: '2026-12-25', days_to_next_results: 5 }];
    const r = evaluatePickNews(seeded, { ...base, flags: { rows } }, T0);
    expect(r.messages.flatMap((m: any) => m.keys)).toEqual(['results:INFY:2026-12-31']);
    const none = evaluatePickNews(seeded, { ...base, flags: { rows: [{ symbol: 'INFY', date: '2026-12-25', days_to_next_results: null }] } }, T0);
    expect(none.messages).toEqual([]);
  });

  test('dividends and past dates are left out; a filing posted twice is sent once', () => {
    const actions = [{ symbol: 'BEL', action_type: 'DIVIDEND', ex_date: '2027-01-08' }, { symbol: 'BEL', action_type: 'BONUS', ex_date: '2026-12-20' }];
    const news = [[filing('1', ['INFY'], 'Acquisition'), filing('2', ['INFY'], 'Acquisition')]];
    const r = evaluatePickNews(seeded, { ...base, actions, news }, T0);
    expect(r.messages.flatMap((m: any) => m.keys)).toEqual(['filing:1', 'event:INFY:acquisition']);
  });

  test('the machine-readable copy of a filing is not a second message, whichever comes first', () => {
    const letter = filing('1', ['BEL'], 'Bagging/Receiving of orders/contracts');
    const copy = filing('2', ['BEL'], 'Awarding/Bagging/Receiving of orders/contracts (Sub-para 4-Para B)',
      { published_at: new Date(T0 - 50 * MIN).toISOString() });
    expect(filingKind('Amalgamation OR Merger-XBRL')).toEqual({ copy: true, label: 'Amalgamation OR Merger', kind: 'merger' });
    const ids = (r: any) => r.messages.flatMap((m: any) => m.keys).filter((k: string) => k.startsWith('filing:'));
    const deliver = (r: any, at: number) => ({ ...r.state, seen: { ...r.state.seen, ...Object.fromEntries(r.messages.flatMap((m: any) => m.keys).map((k: string) => [k, at])) } });
    expect(ids(evaluatePickNews(seeded, { ...base, news: [[copy, letter]] }, T0))).toEqual(['filing:1']);
    for (const [first, second] of [[letter, copy], [copy, letter]]) {
      const a = evaluatePickNews(seeded, { ...base, news: [[first]] }, T0);
      expect(ids(a)).toEqual([`filing:${first.id}`]);
      const b = evaluatePickNews(deliver(a, T0), { ...base, news: [[first, second]] }, T0 + 15 * MIN);
      expect(b.messages).toEqual([]);
      // A second order the same day is new news.
      const c = evaluatePickNews(deliver(b, T0), { ...base, news: [[filing('3', ['BEL'], 'Bagging/Receiving of orders/contracts')]] }, T0 + 30 * MIN);
      expect(ids(c)).toEqual(['filing:3']);
    }
  });

  test('a new copy waits for the letter, and is sent when none comes', () => {
    const copy = filing('2', ['BEL'], 'Amalgamation OR Merger-XBRL');
    const a = evaluatePickNews(seeded, { ...base, news: [[copy]] }, T0);
    expect(a.messages).toEqual([]);
    const withLetter = evaluatePickNews(a.state, { ...base, news: [[copy, filing('1', ['BEL'], 'Amalgamation/Merger')]] }, T0 + 15 * MIN);
    expect(withLetter.messages[0].keys).toEqual(['filing:1', 'event:BEL:merger']);
    expect(evaluatePickNews(a.state, { ...base, news: [[copy]] }, T0 + 45 * MIN).messages[0].keys[0]).toBe('filing:2');
  });

  test('an incomplete news list is said once a day', () => {
    const r = evaluatePickNews(seeded, { ...base, cut: true }, T0);
    expect(r.messages).toHaveLength(1);
    expect(evaluatePickNews({ ...seeded, seen: { [r.messages[0].keys[0]]: T0 } }, { ...base, cut: true }, T0 + 15 * MIN).messages).toEqual([]);
  });

  test('text from a filing cannot break the message, and long lists are split', () => {
    const many = Array.from({ length: 40 }, (_, i) => filing(String(i), ['INFY'], 'Acquisition',
      { summary: `X has informed the Exchange about <b>deal ${i} & ${'y'.repeat(300)} |SUBJECT: Acquisition` }));
    const r = evaluatePickNews(seeded, { ...base, news: [many] }, T0);
    expect(r.messages.length).toBeGreaterThan(1);
    expect(r.messages.every((m: any) => m.text.length < 4096)).toBe(true);
    expect(r.messages.flatMap((m: any) => m.keys).filter((k: string) => k.startsWith('filing:'))).toHaveLength(40);
    expect(r.messages[0].text).toContain('&amp;');
  });

  test('asks for enough history after a pause, and notices a cut list', () => {
    expect(newsHours(undefined, T0)).toBe(2);
    expect(newsHours(T0 - 15 * MIN, T0)).toBe(2);
    expect(newsHours(T0 - 7 * 60 * MIN, T0)).toBe(8);
    const rows = (minutesOld: number) => Array.from({ length: 200 }, () => ({ impact: 'LOW', published_at: new Date(T0 - minutesOld * MIN).toISOString() }));
    expect(newsCut(rows(5), T0 - 15 * MIN)).toBe(true);
    expect(newsCut(rows(60), T0 - 15 * MIN)).toBe(false);
    const high = (minutesOld: number) => rows(minutesOld).map((x) => ({ ...x, impact: 'HIGH' }));
    expect(newsCut(high(60 * 24), T0 - 15 * MIN)).toBe(false);
    expect(newsCut(high(5), T0 - 15 * MIN)).toBe(true);
  });
});

const call = (id: string, extra = {}) => ({ id, symbol: 'HAL', stock_name: null, broker: 'Emkay', action: 'BUY', target_price: 6700, upside_pct: null,
  headline: `Headline ${id}`, publisher: 'TopNews', url: `https://news.example/${id}`, published_at: new Date(T0 - 20 * MIN).toISOString(), ...extra });

describe('broker buy calls', () => {
  const started = { started: true, seen: {} };
  const keys = (r: any) => r.messages.flatMap((m: any) => m.keys);

  test('sends buys and stated upsides; never a hold, a sell or a bare mention', () => {
    const rows = [call('1'), call('2', { symbol: 'INFY', action: 'SELL' }), call('3', { symbol: 'TCS', action: 'HOLD' }),
      call('4', { symbol: 'BEL', action: 'UNRATED', target_price: null }), call('5', { symbol: 'IDEA', action: 'UNRATED', target_price: null, upside_pct: 16 })];
    const r = evaluateBrokerCalls(started, rows, T0);
    const text = r.messages.map((m: any) => m.text).join();
    expect(text).toContain('HAL');
    expect(text).toContain('₹6,700');
    expect(text).toContain('16% upside');
    expect(text).not.toMatch(/INFY|TCS|BEL/);
    expect(r.state.seen).toEqual({}); // recorded only after Telegram accepts it
  });

  test('the first run sends nothing, and a delivered call is not sent again', () => {
    const first = evaluateBrokerCalls({}, [call('1')], T0);
    expect(first.messages).toEqual([]);
    expect(evaluateBrokerCalls(first.state, [call('1')], T0 + 15 * MIN).messages).toEqual([]);
    const next = evaluateBrokerCalls(first.state, [call('1'), call('2', { target_price: 7000 })], T0 + 15 * MIN);
    expect(next.messages).toHaveLength(1);
    expect(keys(next)).not.toContain('id:1');
    const seen = { ...next.state.seen, ...Object.fromEntries(keys(next).map((k: string) => [k, T0])) };
    expect(evaluateBrokerCalls({ ...next.state, seen }, [call('2', { target_price: 7000 })], T0 + 30 * MIN).messages).toEqual([]);
  });

  test('one headline on several stocks is one entry, and the same call under two spellings is sent once', () => {
    const list = ['PNB', 'MOTHERSON'].map((symbol) => call(symbol, { symbol, target_price: null, headline: 'Stocks to buy', url: 'https://news.example/list' }));
    const text = evaluateBrokerCalls(started, list, T0).messages[0].text;
    expect(text.match(/Stocks to buy/g)).toHaveLength(1);
    expect(text).toContain('PNB, MOTHERSON');
    // Real pair, 2026-12-28: neither name matched a symbol, so the site stored both.
    const pair = [call('a', { symbol: null, stock_name: 'Indo Count Ltd', target_price: 860 }), call('b', { symbol: null, stock_name: 'Indo Count', target_price: 860 })];
    expect(evaluateBrokerCalls(started, pair, T0).messages[0].text.match(/news\.example/g)).toHaveLength(1);
  });

  test('a headline cannot break the message, and a long list is split', () => {
    const rows = Array.from({ length: 60 }, (_, i) => call(String(i), { target_price: 100 + i, headline: `<b>A & B ${'y'.repeat(120)}` }));
    const r = evaluateBrokerCalls(started, rows, T0);
    expect(r.messages.length).toBeGreaterThan(1);
    expect(r.messages.every((m: any) => m.text.length < 4096)).toBe(true);
    expect(r.messages[0].text).toContain('&lt;b&gt;A &amp; B');
  });
});

describe('merged but not live', () => {
  const HOUR = 60 * MIN;
  const compared = (...files: string[]) => ({ statusCode: 200, body: { files: files.map((filename) => ({ filename })) } });
  const edited = ['src/server/queues.ts', 'src/server/ml_ensemble.py', 'src/v1/V1Routes.tsx', 'docs/a.md', 'src/server/some_fetcher.py'];
  const live = { checkout: 'c0', migrations: [] as string[], web: { commit: 'w0', since: '2026-12-27T16:39:00Z', edited }, services: [
    { name: 'bharat-server', commit: 's0', since: '2026-12-28T03:40:31Z', loads: null, edited },
    { name: 'ml-api', commit: 'm0', since: '2026-12-27T17:05:39Z', loads: ['src/server/ml_ensemble.py'], edited }] };
  const quiet = { c0: compared(), w0: compared(), s0: compared(), m0: compared() };
  const check = (state: any, compares: any, now: number, site: any = live) => evaluateNotLive(state, site, compares, now, planDeploy);

  test('says nothing when everything merged is live, or only docs, tests and unloaded scripts changed', () => {
    const files = compared('docs/a.md', 'src/server/__tests__/a.test.ts', 'src/server/some_fetcher.py');
    const compares = { c0: files, w0: files, s0: files, m0: files };
    const a = check({}, compares, T0);
    expect(check(a.state, compares, T0 + 5 * HOUR).messages).toEqual([]);
  });

  test('waits two hours, then names each service with its command', () => {
    const compares = { ...quiet, s0: compared('src/server/queues.ts'), w0: compared('src/v1/V1Routes.tsx'), m0: compared('src/server/ml_ensemble.py') };
    const a = check({}, compares, T0);
    expect(a.messages).toEqual([]);
    expect(check(a.state, compares, T0 + HOUR).messages).toEqual([]);
    const { messages } = check(a.state, compares, T0 + 2 * HOUR);
    expect(messages).toHaveLength(1);
    expect(messages[0].text).toContain('pm2 restart bharat-server');
    expect(messages[0].text).toContain('pm2 restart ml-api');
    expect(messages[0].text).toContain('npm run web:release');
    expect(messages[0].text).not.toContain('pull');
  });

  test('a file loaded before it was merged is live, unless the laptop folder lacks the merged version', () => {
    const site = { ...live, services: live.services.map((s) => ({ ...s, edited: [] })) };
    const f = compared('src/server/queues.ts');
    const compares = { ...quiet, s0: f };
    expect(check({}, compares, T0, site).state.since).toEqual({});
    expect(Object.keys(check({}, { ...compares, c0: f }, T0, site).state.since)).toEqual(['bharat-server@s0']);
  });

  test('names a database change that was merged but not applied', () => {
    const site = { ...live, migrations: ['20261228150000_nse-short-selling'] };
    const { text } = check(check({}, quiet, T0, site).state, quiet, T0 + 2 * HOUR, site).messages[0];
    expect(text).toContain('20261228150000_nse-short-selling');
    expect(text).toContain('npm run migrate:up');
  });

  test('repeats at most every 12 hours, and starts over after a restart', () => {
    const compares = { ...quiet, s0: compared('src/server/queues.ts') };
    const a = check({}, compares, T0);
    const sent = { ...a.state, lastSent: T0 + 2 * HOUR };
    expect(check(sent, compares, T0 + 13 * HOUR).messages).toEqual([]);
    expect(check(sent, compares, T0 + 14 * HOUR).messages).toHaveLength(1);
    expect(check(sent, quiet, T0 + 14 * HOUR).state.since).toEqual({});
  });

  test('says to pull first when the laptop folder is behind too', () => {
    const f = compared('src/server/queues.ts');
    const compares = { ...quiet, s0: f, c0: f };
    expect(check(check({}, compares, T0).state, compares, T0 + 2 * HOUR).messages[0].text).toContain('pull');
  });

  test('a list GitHub cut at 300 files falls back on the edited files, and a commit it does not know is said', () => {
    const cut = compared(...Array.from({ length: 300 }, (_, i) => `docs/${i}.md`));
    const compares = { ...quiet, m0: cut, s0: { statusCode: 404, body: {} } };
    const text = check(check({}, compares, T0).state, compares, T0 + 2 * HOUR).messages[0].text;
    expect(text).toContain('pm2 restart ml-api');
    expect(text).toMatch(/bharat-server.*not on GitHub/);
  });

  test('concludes nothing when GitHub does not answer', () => {
    expect(() => check({}, { ...quiet, s0: { statusCode: 403, body: {} } }, T0)).toThrow('GitHub');
  });
});

describe('the workflows themselves', () => {
  test('the importable files match the source, hold no chat id, and only read from the site', () => {
    for (const [file, wf] of Object.entries(WORKFLOWS) as Array<[string, any]>) {
      const text = fs.readFileSync(path.resolve(__dirname, '../../../n8n/workflows', file), 'utf8').replace(/\r\n/g, '\n');
      expect(text).toBe(`${JSON.stringify(wf, null, 2)}\n`);
      expect(wf.nodes.find((n: any) => n.name === 'Telegram').parameters.chatId).toBe('__TELEGRAM_CHAT_ID__');
      expect(wf.nodes.filter((n: any) => n.type.endsWith('httpRequest')).every((n: any) => !n.parameters.method)).toBe(true);
    }
  });

  /** Runs a Code node's text as n8n does, with the named earlier nodes standing in. */
  const exec = (wf: any, node: string, memory: any, nodes: Record<string, any[]>) => {
    const js = wf.nodes.find((n: any) => n.name === node).parameters.jsCode;
    const $ = (name: string) => ({ first: () => ({ json: nodes[name][0] }), all: () => nodes[name].map((json) => ({ json })) });
    return new Function('$', '$getWorkflowStaticData', js)($, () => memory);
  };

  test('problem alerts: the node code runs from request to remembered alert', () => {
    const wf = WORKFLOWS['problem-alerts.json'];
    const old = Date.now() - 20 * MIN;
    const memory: any = { health: { lastRun: Date.now() - 2 * MIN, since: { site: old }, alerted: {} } };
    const out = exec(wf, 'Evaluate', memory, { Site: [refused], News: [refused], Worker: [ok({ db: 'ok' })], ML: [ok()], Scores: [ok()] });
    expect(out.map((i: any) => i.json.key)).toEqual(['site']);
    exec(wf, 'Remember', memory, { Evaluate: out.map((i: any) => i.json) });
    expect(memory.health.alerted.site).toBeGreaterThan(old);
  });

  test('pick news: the node code runs end to end, and a failed read changes nothing', () => {
    const wf = WORKFLOWS['pick-news.json'];
    const memory: any = { picks: { lastRun: Date.now() - 15 * MIN, seen: {} } };
    const wrap = (json: unknown) => ok({ result: { data: { json } } });
    const Picks = [wrap({ picks: base.picks })];
    const requests = exec(wf, 'Requests', memory, { Picks });
    expect(requests).toHaveLength(23);
    const fresh = filing('1', ['INFY'], 'Acquisition', { published_at: new Date().toISOString() });
    const Data = [wrap({ rows: [] }), wrap([]), wrap([fresh]), ...Array.from({ length: 20 }, () => wrap([]))];
    const before = JSON.stringify(memory);
    expect(() => exec(wf, 'Evaluate', memory, { Picks, Data: [...Data.slice(0, 22), refused] })).toThrow('request 23 of 23');
    expect(JSON.stringify(memory)).toBe(before);
    const out = exec(wf, 'Evaluate', memory, { Picks, Data });
    expect(out).toHaveLength(1);
    exec(wf, 'Remember', memory, { Evaluate: out.map((i: any) => i.json) });
    expect(Object.keys(memory.picks.seen)).toEqual(['filing:1', 'event:INFY:acquisition']);
    expect(exec(wf, 'Requests', memory, { Picks: [refused] })).toEqual([]);
  });

  test('buy calls: the node code runs end to end, and a failed read changes nothing', () => {
    const wf = WORKFLOWS['buy-calls.json'];
    expect(wf.id).toBe('indiaBuyCalls001'); // replaces the workflow that read the feeds itself
    const memory: any = { calls: { started: true, seen: {} } };
    const wrap = (json: unknown) => ok({ result: { data: { json } } });
    expect(() => exec(wf, 'Evaluate', memory, { Calls: [refused] })).toThrow('did not answer');
    expect(memory).toEqual({ calls: { started: true, seen: {} } });
    const out = exec(wf, 'Evaluate', memory, { Calls: [wrap([call('1')])] });
    expect(out).toHaveLength(1);
    exec(wf, 'Remember', memory, { Evaluate: out.map((i: any) => i.json) });
    expect(exec(wf, 'Evaluate', memory, { Calls: [wrap([call('1')])] })).toEqual([]);
  });

  test('merged but not live: asks GitHub once per version, and remembers what was sent', () => {
    const wf = WORKFLOWS['not-live.json'];
    const memory: any = { live: { since: { 'bharat-server@aaa': Date.now() - 180 * MIN } } };
    const Live = [ok({ result: { data: { json: { checkout: 'bbb', migrations: [], web: null, services: [
      { name: 'bharat-server', commit: 'aaa', since: '2026-12-28T03:40:31Z', loads: null, edited: ['server.ts'] }, { name: 'ml-api', commit: 'aaa', since: '2026-12-28T03:40:31Z', loads: [], edited: ['server.ts'] }] } } } })];
    const Requests = exec(wf, 'Requests', memory, { Live }).map((i: any) => i.json);
    expect(Requests.map((r: any) => r.url.split('/compare/')[1])).toEqual(['bbb...main', 'aaa...main']);
    const Compare = [ok({ files: [] }), ok({ files: [{ filename: 'server.ts' }] })];
    const out = exec(wf, 'Evaluate', memory, { Live, Requests, Compare });
    expect(out).toHaveLength(1);
    exec(wf, 'Remember', memory, { Evaluate: out.map((i: any) => i.json) });
    expect(exec(wf, 'Evaluate', memory, { Live, Requests, Compare })).toEqual([]);
    expect(exec(wf, 'Requests', memory, { Live: [refused] })).toEqual([]);
  });
});
