import { describe, it, expect, vi, beforeEach } from 'vitest';

// AF-20261225-20: /builder sent apply:true, so one admin press rewrote live screener weights from
// past data with no forward test. The owner chose "report only": the router never asks the
// optimizer to apply, whatever the client sends, and returns the held-out numbers to show.
const verify = vi.hoisted(() => vi.fn());
const optimize = vi.hoisted(() => vi.fn());
vi.mock('../firebaseAdmin', () => ({
  verifyIdToken: verify,
  AuthTokenError: class AuthTokenError extends Error {},
}));
vi.mock('../alphaQuantClient', async (importOriginal) => {
  const real = await importOriginal<typeof import('../alphaQuantClient')>();
  return { ...real, alphaQuant: { ...real.alphaQuant, optimize } };
});
process.env.ADMIN_UIDS = 'test-admin-uid';

const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');
const caller = createCallerFactory(appRouter)({ req: { headers: { authorization: 'Bearer t' }, ip: '203.0.113.9', socket: {} } } as any);

beforeEach(() => {
  verify.mockReset().mockResolvedValue('test-admin-uid');
  optimize.mockReset().mockResolvedValue({
    improvement_pct: 4.2, baseline_win_rate: 0.51, optimised_win_rate: 0.53,
    baseline_test_objective: 0.1, optimised_test_objective: 0.08, training_samples: 900, horizon_days: 15,
  });
});

describe('optimizeScreenerWeights is report-only', () => {
  it('never passes apply:true to the optimizer, even when the client asks', async () => {
    await caller.optimizeScreenerWeights({ horizonDays: 15, iterations: 50, apply: true } as any);
    expect(optimize).toHaveBeenCalledTimes(1);
    expect(optimize.mock.calls[0][0].apply).toBe(false);
  });

  it('returns the held-out result so the page can show it', async () => {
    const r = await caller.optimizeScreenerWeights({ horizonDays: 15, iterations: 50 });
    expect(r).toMatchObject({ applied: false, improvementPct: 4.2, baselineTest: 0.1, optimisedTest: 0.08, samples: 900 });
  });

  it('says so when the optimizer had too little data to return anything', async () => {
    optimize.mockResolvedValue(null);
    const r = await caller.optimizeScreenerWeights({ horizonDays: 5, iterations: 50 });
    expect(r).toMatchObject({ applied: false, improvementPct: null });
  });
});
