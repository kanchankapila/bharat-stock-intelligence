import { describe, it, expect } from 'vitest';
import { TRPCError } from '@trpc/server';

const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');

// No session cookie -> protectedProcedure must reject.
const anonCaller = createCallerFactory(appRouter)({ req: { headers: {} } } as any);

async function errorCodeOf(p: Promise<unknown>): Promise<string> {
  try {
    await p;
    return 'NO_ERROR';
  } catch (e) {
    return e instanceof TRPCError ? e.code : `NON_TRPC:${(e as Error).name}`;
  }
}

describe('watchlist writes require a signed-in session', () => {
  // UNAUTHORIZED specifically, not merely "it threw": zod's BAD_REQUEST looks identical to a bare
  // rejects.toThrow(), and that version once passed against a procedure with no auth at all.
  it('rejects a signed-out call', async () => {
    expect(await errorCodeOf(anonCaller.addToWatchlist({ symbol: 'TCS' } as any))).toBe('UNAUTHORIZED');
  });

  it('checks the session before the input shape, so a client-supplied user id never gets that far', async () => {
    expect(await errorCodeOf(anonCaller.addToWatchlist({ userId: 'someone-else' } as any))).toBe('UNAUTHORIZED');
  });
});
