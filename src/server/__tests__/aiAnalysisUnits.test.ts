import { expect, it, vi } from 'vitest';

const generateStockAnalysis = vi.hoisted(() => vi.fn(async () => ({})));
vi.mock('../../services/aiService', async (original) => ({ ...(await original<object>()), generateStockAnalysis }));
vi.mock('../dbAsync', () => ({
  dbAll: vi.fn(async () => []),
  dbRun: vi.fn(),
  dbGet: vi.fn(async (sql: string) => (sql.includes('FROM stock_fundamentals') ? { debt_to_equity: 28.6, return_on_equity: 0.19 } : null)),
}));

const { miscRouter } = await import('../routers/misc.router');

it('gives the model debt as a ratio, because its guide calls anything above 2 high leverage', async () => {
  await miscRouter.createCaller({ req: { ip: 'test', headers: {} } } as any).getAIAnalysis({ symbol: 'BEL', data: {} });
  expect(generateStockAnalysis).toHaveBeenCalledWith('BEL', expect.objectContaining({ debt_to_equity: 0.29, roe_pct: 19 }));
});
