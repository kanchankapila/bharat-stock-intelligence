import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('agentsMorningAlpha.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;

const configs: any[] = [];
const sent: string[] = [];
let delivered = true;
let holiday = false;
const runPython = vi.fn(async () => undefined);
vi.mock('../jobs/registerJob', () => ({ registerRepeatableJob: async (c: any) => { configs.push(c); return { queue: c.queueName, worker: c.queueName }; } }));
vi.mock('../pythonRunner', () => ({ runPython }));
vi.mock('../marketStatusService', () => ({ shouldSkipOnTradingHoliday: async () => holiday }));
vi.mock('../telegramService', () => ({
  sanitizeMarkdown: (s: string) => s ?? '',
  TelegramNotificationService: class { async sendMarkdownMessage(m: string) { sent.push(m); return delivered; } },
}));

const { dbRun } = await import('../dbAsync');
const { registerAgentJobs } = await import('../jobs/agents.jobs');
const registered = await registerAgentJobs({}) as any;
const config = configs.find((c) => c.monitorName === 'agent-morning-alpha');

const pick = { symbol: 'GOODCO', close: 100.5, close_date: '2026-12-22', roe_pct: 18, pe: 20, articles: 3, tone: 0.8, headline: 'Goodco wins order', ranker_call: 'Sell' };
const report = (picks: unknown[], context: string | null, created = 'now()') =>
  dbRun(`INSERT INTO "${SCHEMA}".agent_morning_alpha_reports (run_date, picks_json, market_context, created_at)
         VALUES ('2026-12-23', ?, ?, ${created})`, [JSON.stringify(picks), context]);

describe('Morning Alpha job', () => {
  beforeEach(async () => {
    sent.length = 0; delivered = true; holiday = false; runPython.mockClear();
    vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-12-23T02:30:00Z') });
    await dbRun(`DELETE FROM "${SCHEMA}".agent_morning_alpha_reports`);
  });
  afterEach(() => { vi.useRealTimers(); });

  it('runs at 08:00 IST on weekdays, which is 02:30 on the UTC cron, and is returned for shutdown', () => {
    expect(config.repeat.pattern).toBe('30 2 * * 1-5');
    expect(registered.morningAlpha).toBeDefined();
  });

  it('sends the names with real line breaks, the ranker call and the no-edge note', async () => {
    await report([pick], 'One buyback.');
    await config.processor({});
    expect(sent).toHaveLength(1);
    expect(sent[0]).not.toContain('\\n');
    expect(sent[0].split('\n').length).toBeGreaterThan(4);
    expect(sent[0]).toContain('GOODCO');
    expect(sent[0]).toContain('Ranker: Sell');
    expect(sent[0]).toMatch(/not a buy list/i);
    expect(sent[0]).toContain('One buyback.');
  });

  it('says so when no name qualified', async () => {
    await report([], null);
    await config.processor({});
    expect(sent[0]).toMatch(/no liquid stock/i);
  });

  it('fails when this run stored nothing, instead of re-sending an old report', async () => {
    await report([pick], null, `now() - interval '1 day'`);
    await expect(config.processor({})).rejects.toThrow(/no report/i);
    expect(sent).toHaveLength(0);
  });

  it('fails when Telegram did not take the message', async () => {
    delivered = false;
    await report([pick], null);
    await expect(config.processor({})).rejects.toThrow(/telegram/i);
  });

  it('skips a holiday, and a catch-up that starts too close to the open', async () => {
    holiday = true;
    expect(await config.processor({})).toMatchObject({ skipped: true });
    holiday = false;
    vi.setSystemTime(new Date('2026-12-23T03:35:00Z')); // 09:05 IST
    expect(await config.processor({})).toMatchObject({ skipped: true });
    expect(runPython).not.toHaveBeenCalled();
  });
});
