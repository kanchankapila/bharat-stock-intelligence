import { describe, it, expect, vi } from 'vitest';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { readHeatChartingCookie, heatChartingUser, loginWithPassword } from '../heatchartingAuth';

// AF-20261204-05: /app/auth/me answers 200 {"user":null} for a missing or invalid cookie, so a check on
// resp.ok accepted any hc_sess; and a cookie refreshed in .env was invisible until a server restart.
const json = (body: unknown, init: ResponseInit = {}) =>
  new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' }, ...init });

describe('heatchartingAuth', () => {
  it('a 200 with user null is not a session', async () => {
    const f = vi.fn().mockResolvedValue(json({ user: null, unread: 0 }));
    expect(await heatChartingUser('hc_sess=bad', f as any)).toBeNull();
    const g = vi.fn().mockResolvedValue(json({ user: { handle: 'me', plan: 'pro' } }));
    expect(await heatChartingUser('hc_sess=good', g as any)).toEqual({ handle: 'me', plan: 'pro' });
  });

  it('reads the cookie from .env on every call, ahead of a stale process variable', () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hc-'));
    const env = path.join(dir, '.env');
    const old = process.env.HEATCHARTING_COOKIE;
    process.env.HEATCHARTING_COOKIE = 'hc_sess=stale';
    try {
      fs.writeFileSync(env, 'OTHER=1\nHEATCHARTING_COOKIE="fresh123"\n');
      expect(readHeatChartingCookie(env)).toBe('hc_sess=fresh123');
      fs.writeFileSync(env, 'OTHER=1\n');
      expect(readHeatChartingCookie(env)).toBe('hc_sess=stale');
    } finally {
      if (old === undefined) delete process.env.HEATCHARTING_COOKIE; else process.env.HEATCHARTING_COOKIE = old;
    }
  });

  it('password login returns the hc_sess cookie, or says a code is needed', async () => {
    const ok = vi.fn().mockResolvedValue(json({ user: { handle: 'me' } }, {
      headers: { 'content-type': 'application/json', 'set-cookie': 'hc_sess=abc; Path=/; HttpOnly' },
    }));
    expect(await loginWithPassword('me@x.com', 'pw', ok as any)).toEqual({ cookie: 'hc_sess=abc' });
    expect(ok.mock.calls[0][0]).toBe('https://heatcharting.com/app/auth/login');
    const code = vi.fn().mockResolvedValue(json({ ticket: 't1' }));
    expect(await loginWithPassword('me@x.com', 'pw', code as any)).toEqual({ needsCode: true });
  });
});
