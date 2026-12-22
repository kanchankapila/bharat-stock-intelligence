import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const dbGet = vi.hoisted(() => vi.fn());
const warn = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbGet }));
vi.mock('../logger', () => ({ default: { warn, info: vi.fn() } }));
import { pingPlatform, platformPingUrl } from '../externalHeartbeat';

const URL_ = 'https://hc-ping.com/secret-uuid';
const answer = (body: string, status = 200) => vi.fn(async () => new Response(body, { status }));
beforeEach(() => { dbGet.mockReset(); warn.mockReset(); });
afterEach(() => { vi.unstubAllGlobals(); });

describe('outside heartbeat', () => {
  it('is off without a URL and refuses anything but https, without printing it', () => {
    expect(platformPingUrl({})).toBeNull();
    expect(platformPingUrl({ HEALTHCHECK_PLATFORM_URL: 'http://hc-ping.com/secret-uuid' })).toBeNull();
    expect(JSON.stringify(warn.mock.calls)).not.toContain('secret-uuid');
    expect(platformPingUrl({ HEALTHCHECK_PLATFORM_URL: `${URL_}/` })).toBe(URL_);
  });

  it('pings plainly when the database answers and /fail when it does not', async () => {
    const f = answer('OK');
    vi.stubGlobal('fetch', f);
    dbGet.mockResolvedValueOnce({ ok: 1 });
    expect(await pingPlatform(URL_)).toBe('ok');
    dbGet.mockRejectedValueOnce(new Error('down'));
    expect(await pingPlatform(URL_)).toBe('fail');
    expect((f.mock.calls as any[]).map(c => c[0])).toEqual([URL_, `${URL_}/fail`]);
  });

  it('reports a URL that matches no check, and never throws when the network is down', async () => {
    dbGet.mockResolvedValue({ ok: 1 });
    vi.stubGlobal('fetch', answer('OK (not found)'));
    expect(await pingPlatform(URL_)).toBe('unsent');
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('offline'); }));
    expect(await pingPlatform(URL_)).toBe('unsent');
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
