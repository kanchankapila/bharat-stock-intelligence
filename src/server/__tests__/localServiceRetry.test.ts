import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import axios from 'axios';
import { describe, it, expect, vi } from 'vitest';
import { retryOnConnectionError, isConnectionError } from '../localServiceRetry';

describe('isConnectionError', () => {
  it('matches the shapes the three failing jobs actually produced', () => {
    expect(isConnectionError(Object.assign(new Error('connect ECONNREFUSED 127.0.0.1:8000'), { code: 'ECONNREFUSED' }))).toBe(true);
    expect(isConnectionError(new TypeError('fetch failed'))).toBe(true);
    expect(isConnectionError(Object.assign(new TypeError('fetch failed'), {
      cause: Object.assign(new Error('connect ECONNREFUSED'), { code: 'ECONNREFUSED' }) }))).toBe(true);
  });
  it('does NOT match a service that answered', () => {
    expect(isConnectionError(new Error('chatbot /ingest returned 500: boom'))).toBe(false);
    expect(isConnectionError(new Error('ValueError in scorer'))).toBe(false);
  });
  // AF-20261226-21: the service took the request and was still working; a retry runs the job again.
  it('does NOT match a service that was reached but slow to answer', () => {
    for (const code of ['UND_ERR_HEADERS_TIMEOUT', 'UND_ERR_BODY_TIMEOUT']) {
      expect(isConnectionError(Object.assign(new TypeError('fetch failed'), {
        cause: Object.assign(new Error('timeout'), { code }) }))).toBe(false);
    }
  });
  it('survives a self-referential cause chain', () => {
    const e: any = new Error('x'); e.cause = e;
    expect(isConnectionError(e)).toBe(false);
  });
});

describe('retryOnConnectionError', () => {
  it('recovers when the service comes back', async () => {
    let n = 0;
    const p = retryOnConnectionError(async () => {
      if (++n < 3) throw new TypeError('fetch failed');
      return 'ok';
    }, { baseDelayMs: 1 });
    expect(await p).toBe('ok');
    expect(n).toBe(3);
  });
  it('does NOT retry a real HTTP failure -- it must surface on the first try', async () => {
    let n = 0;
    await expect(retryOnConnectionError(async () => {
      n++; throw new Error('chatbot /ingest returned 500: boom');
    }, { baseDelayMs: 1 })).rejects.toThrow('returned 500');
    expect(n).toBe(1);
  });
  it('gives up and rethrows the original error after the last attempt', async () => {
    let n = 0;
    await expect(retryOnConnectionError(async () => {
      n++; throw new TypeError('fetch failed');
    }, { attempts: 2, baseDelayMs: 1 })).rejects.toThrow('fetch failed');
    expect(n).toBe(2);
  });
});

it('does not start a job again when the call reaches its own time limit', async () => {
  let hits = 0;
  const silent = createServer(() => { hits++; });
  await new Promise<void>(r => silent.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${(silent.address() as AddressInfo).port}/`;
  await expect(retryOnConnectionError(() => axios.post(url, {}, { timeout: 100 }), { baseDelayMs: 1 }))
    .rejects.toThrow('timeout of 100ms exceeded');
  silent.closeAllConnections();
  await new Promise(r => silent.close(r));
  expect(hits).toBe(1);
});
