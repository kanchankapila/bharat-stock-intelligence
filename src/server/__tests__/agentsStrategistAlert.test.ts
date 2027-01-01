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

const { dbRun, dbAll } = await import('../dbAsync');
const { registerAgentJobs } = await import('../jobs/agents.jobs');
await registerAgentJobs({});
const strategist = configs.find((c) => c.monitorName === 'agent-strategist').processor;

// Owner decision 2027-01-01: the nightly strategy Telegram alerts stop, because they were a second buy list
// beside the main ranking. The picks are still recorded and graded.
describe('strategist run', () => {
  const pick = (symbol: string) =>
    dbRun(
      `INSERT INTO "${SCHEMA}".agent_strategy_picks
         (run_date, timeframe, symbol, rank, conviction, composite_score, narrative, created_at)
       VALUES (current_date - 1, 'swing', '${symbol}', 1, 'HIGH', 80, 'Strong setup.', now())`);

  beforeEach(async () => {
    sent.length = 0;
    await dbRun(`DELETE FROM "${SCHEMA}".agent_strategy_picks WHERE symbol LIKE 'AGT%'`);
  });

  it('sends no Telegram message for a HIGH-conviction pick, and keeps the pick', async () => {
    await pick('AGTFRESH');
    await strategist({});
    expect(sent).toHaveLength(0);
    const rows = await dbAll(`SELECT symbol FROM "${SCHEMA}".agent_strategy_picks WHERE symbol = 'AGTFRESH'`);
    expect(rows).toHaveLength(1);
  });
});
