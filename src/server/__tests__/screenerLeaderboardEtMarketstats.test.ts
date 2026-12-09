import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({
  dbAll: vi.fn(async () => []),
  dbGet: vi.fn(async () => null),
  dbRun: vi.fn(),
}));

const { dbAll } = await import('../dbAsync');
const { screenersRouter } = await import('../routers/screeners.router');
const caller = screenersRouter.createCaller({} as any);

const etRow = { screener_id: 'et-1', source: 'et_marketstats' };

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(dbAll).mockImplementation(async (_sql: string, params: unknown[] = []) =>
    params.includes('et_marketstats') ? [etRow] : [],
  );
});

describe('getScreenerLeaderboard', () => {
  it('accepts et_marketstats and binds it to the source predicate', async () => {
    const rows = await caller.getScreenerLeaderboard({ source: 'et_marketstats' } as any);

    const [sql, params] = vi.mocked(dbAll).mock.calls[0];
    expect(sql).toContain('spv.source = ?');
    expect(params).toEqual(['et_marketstats', 50, 0]);
    expect(rows).toEqual([etRow]);
  });
});
