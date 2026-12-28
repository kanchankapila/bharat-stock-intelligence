import { describe, expect, test } from 'vitest';
// @ts-ignore -- plain JavaScript, copied into n8n Code nodes by n8n/build.mjs
import { applySent, evaluateHealth, evaluatePickNews, filingKind, filingSubject, isMajorFiling, newsCut, newsHours } from '../../../n8n/logic.mjs';
// @ts-ignore
import { WORKFLOWS } from '../../../n8n/build.mjs';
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
    expect(down.sent.map((m) => [m.key, m.kind, m.at])).toEqual([['site', 'down', 6]]);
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
    expect(down.sent.map((m) => m.at)).toEqual([6, 726, 1446]);
    expect(down.sent[1].text).toContain('Still down');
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
    expect(r.sent.map((m) => m.key).sort()).toEqual(['site', 'worker']);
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
      'Action(s) taken or orders passed', 'Record Date', 'Credit Rating- Revision', 'Corporate Insolvency Resolution Process']) {
      expect(isMajorFiling(s(major), 'NSE Announcements'), major).toBe(true);
    }
    for (const routine of ['Copy of Newspaper Publication', 'Analysts/Institutional Investor Meet/Con. Call Updates', 'Trading Window',
      'ESOP/ESOS/ESPS', 'Shareholders meeting', 'General Updates', 'Credit Rating- Others', 'Allotment of Securities']) {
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
});
