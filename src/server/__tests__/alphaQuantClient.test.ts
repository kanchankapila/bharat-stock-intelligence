import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// AF-20261226-21: `fetch` gives up after 300 s without response headers whatever longer limit the
// caller passes, so a walk-forward run (45 min allowed) died at five minutes, three times over.
describe('alphaQuant calls', () => {
  let hits = 0;
  let reply: { status: number; body: string } = { status: 200, body: '{}' };
  const server = createServer((_req, res) => {
    hits++;
    res.writeHead(reply.status, { 'content-type': 'application/json' }).end(reply.body);
  });

  beforeEach(async () => {
    hits = 0;
    await new Promise<void>(r => server.listen(0, '127.0.0.1', r));
    vi.stubEnv('ALPHAQUANT_URL', `http://127.0.0.1:${(server.address() as AddressInfo).port}`);
    vi.resetModules();
  });
  afterEach(async () => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    await new Promise(r => server.close(r));
  });

  it('does not go through fetch, whose five-minute header limit cannot be raised per call', async () => {
    const fetchSpy = vi.fn(() => Promise.reject(new TypeError('fetch failed')));
    vi.stubGlobal('fetch', fetchSpy);
    reply = { status: 200, body: '{"mode":"rolling","folds":[]}' };
    const { alphaQuant } = await import('../alphaQuantClient');
    await expect(alphaQuant.walkForwardOptimize({ start: '2025-01-01', end: '2026-01-01' }))
      .resolves.toEqual({ mode: 'rolling', folds: [] });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('reports what the service answered, once', async () => {
    reply = { status: 422, body: '{"detail":"bad dates"}' };
    const { alphaQuant } = await import('../alphaQuantClient');
    await expect(alphaQuant.optimize({ horizon_days: 5, iterations: 1, apply: false }))
      .rejects.toThrow('AlphaQuant /api/v1/optimize failed (422): {"detail":"bad dates"}');
    expect(hits).toBe(1);
  });
});
