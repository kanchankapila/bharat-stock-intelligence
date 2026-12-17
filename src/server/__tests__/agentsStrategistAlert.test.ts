import { describe, it, expect, beforeEach, vi } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('agentsStrategistAlert.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;

const configs: any[] = [];
const sent: string[] = [];
vi.mock('../jobs/registerJob', () => ({ registerRepeatableJob: async (c: any) => { configs.push(c); return {}; } }));
vi.mock('../pythonRunner', () => ({ runPython: vi.fn(async () => undefined) }));
vi.mock('../telegramService', () => ({
  sanitizeMarkdown: (s: string) => s,
  TelegramNotificationService: class { async sendMarkdownMessage(m: string) { sent.push(m); } },
}));

const { dbRun } = await import('../dbAsync');
const { registerAgentJobs } = await import('../jobs/agents.jobs');
await registerAgentJobs({});
const strategist = configs.find((c) => c.monitorName === 'agent-strategist').processor;

// AF-20261217-11: the agents now run 00:45-02:10 IST, when the wall-clock date is a day ahead of the
// trading day their picks are labelled with. The HIGH-conviction Telegram alert matched
// run_date = current_date, so it silently stopped sending. It must follow the run that just finished.
describe('strategist HIGH-conviction alert after midnight', () => {
  const pick = (symbol: string, runDateSql: string, createdSql: string) =>
    dbRun(
      `INSERT INTO "${SCHEMA}".agent_strategy_picks
         (run_date, timeframe, symbol, rank, conviction, composite_score, narrative, created_at)
       VALUES (${runDateSql}, 'swing', '${symbol}', 1, 'HIGH', 80, 'Strong setup.', ${createdSql})`);

  beforeEach(async () => {
    sent.length = 0;
    await dbRun(`DELETE FROM "${SCHEMA}".agent_strategy_picks WHERE symbol LIKE 'AGT%'`);
  });

  it('alerts the picks of the latest run even when their run_date is not the DB calendar date', async () => {
    await pick('AGTFRESH', `current_date - 3`, `now()`);
    await strategist({});
    expect(sent.join('\n')).toContain('AGTFRESH');
  });

  it('does not re-alert picks from an earlier run', async () => {
    await pick('AGTOLDRUN', `current_date - 5`, `now() - interval '1 day'`);
    await pick('AGTNEWRUN', `current_date - 3`, `now()`);
    await strategist({});
    const text = sent.join('\n');
    expect(text).toContain('AGTNEWRUN');
    expect(text).not.toContain('AGTOLDRUN');
  });

  it('sends nothing when the strategist wrote no new picks (latest rows are hours old)', async () => {
    await pick('AGTSTALE', `current_date - 3`, `now() - interval '6 hours'`);
    await strategist({});
    expect(sent).toHaveLength(0);
  });
});
