import { describe, it, expect, vi, beforeEach } from 'vitest';

const { dbAll } = vi.hoisted(() => ({ dbAll: vi.fn() }));
vi.mock('../dbAsync', () => ({ dbAll, dbGet: vi.fn(), dbRun: vi.fn() }));
const { correlationService } = await import('../correlationService');

const day = (i: number) => new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10);
/** Daily moves alternate up/down; `sign` flips them. `drift` makes both price LEVELS trend up. */
function series(symbol: string, sign: number, skip: number[] = []) {
  let close = 100;
  return Array.from({ length: 60 }, (_, i) => {
    close *= 1 + 0.01 + sign * (i % 2 ? 0.008 : -0.008);
    return { symbol, date: day(i), close };
  }).filter((_, i) => !skip.includes(i));
}
const holding = { symbol: 'HOLD', weight: 1, quantity: 1, avgCost: 1, currentPrice: 1 };

describe('portfolio correlation (AF-20261227-08)', () => {
  beforeEach(() => dbAll.mockReset());

  it('correlates daily returns, not price levels', async () => {
    // Opposite moves on two rising prices: levels correlate near +1, returns at -1.
    dbAll.mockResolvedValue([...series('SIG', 1), ...series('HOLD', -1)]);
    const [r] = await correlationService.analyzeSignalPortfolioAlignment(1, 'SIG', [holding]);
    expect(r.correlationScore).toBeLessThan(-0.95);
    expect(r.hedgePotential).toBe(true);
  });

  it('lines the two stocks up by date when one missed a session', async () => {
    dbAll.mockResolvedValue([...series('SIG', 1), ...series('HOLD', 1, [40])]);
    const [r] = await correlationService.analyzeSignalPortfolioAlignment(1, 'SIG', [holding]);
    expect(r.correlationScore).toBeGreaterThan(0.95);
  });
});
