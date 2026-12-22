import type { Server } from 'http';
import type { AddressInfo } from 'net';
import express from 'express';
import { createTRPCClient } from '@trpc/client';
import * as trpcExpress from '@trpc/server/adapters/express';
import { TRPCError } from '@trpc/server';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createTrpcLinks } from '../../lib/trpcLinks';
import { publicProcedure, router } from '../trpc';

let release: () => void;
const gate = new Promise<void>(resolve => { release = resolve; });
let requests = 0;

const testRouter = router({
  fast: publicProcedure.query(() => ({ at: new Date(0) })),
  refused: publicProcedure.query(() => { throw new TRPCError({ code: 'UNAUTHORIZED', message: 'sign in' }); }),
  slow: publicProcedure.query(async () => { await gate; return 'slow'; }),
});

// AF-20261222-42: the main page's 32 panels all waited for its slowest query.
describe('the page client shows each batched answer when it is ready', () => {
  let server: Server;
  beforeAll(async () => {
    const app = express();
    app.use((_req, _res, next) => { requests++; next(); });
    app.use(trpcExpress.createExpressMiddleware({ router: testRouter, createContext: () => ({}) as any }));
    await new Promise<void>(resolve => { server = app.listen(0, '127.0.0.1', resolve); });
  });
  afterAll(() => { release(); server.closeAllConnections(); server.close(); });

  it('answers the fast query and the refused one while the slow one is still running', async () => {
    const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    const client = createTRPCClient<typeof testRouter>({ links: createTrpcLinks(url, async () => ({})) as any });

    let slowDone = false;
    const slow = client.slow.query().then(v => { slowDone = true; return v; });
    const refused = client.refused.query().catch(e => e.data?.httpStatus);
    const fast = await client.fast.query();

    expect(fast.at).toEqual(new Date(0));
    expect(await refused).toBe(401);
    expect(slowDone).toBe(false);
    release();
    expect(await slow).toBe('slow');
    expect(requests).toBe(1);
  }, 5000);
});
