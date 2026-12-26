import type { Server } from 'http';
import type { AddressInfo } from 'net';
import express from 'express';
import { createTRPCClient } from '@trpc/client';
import * as trpcExpress from '@trpc/server/adapters/express';
import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import { createTrpcLinks } from '../../lib/trpcLinks';
import { createContext } from '../context';
import { dbAll, dbRun } from '../dbAsync';
import { registerAuthRoutes, setPassword } from '../session';
import { adminProcedure, protectedProcedure, router } from '../trpc';

const PW = 'correct horse battery';
const testRouter = router({
  mine: protectedProcedure.query(({ ctx }) => ctx.uid),
  admin: adminProcedure.query(() => 'ok'),
});

describe('sign-in with accounts in Postgres', () => {
  let server: Server;
  let base: string;

  // A fresh app per test: the login limiter counts per app.
  beforeEach(async () => {
    server?.close();
    const app = express();
    app.use(express.json());
    registerAuthRoutes(app);
    app.use('/api/trpc', trpcExpress.createExpressMiddleware({ router: testRouter, createContext }));
    await new Promise<void>(resolve => { server = app.listen(0, '127.0.0.1', resolve); });
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  beforeAll(async () => {
    await setPassword('Owner@example.com', PW, true);
    await setPassword('reader@example.com', PW, false);
  }, 20_000);
  afterAll(async () => {
    server.closeAllConnections(); server.close();
    await dbRun('DELETE FROM user_sessions');
    await dbRun("DELETE FROM users WHERE email IN ('Owner@example.com', 'reader@example.com')");
  });

  const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
    fetch(`${base}/api/auth/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) });
  const cookieFor = async (email: string, password = PW) =>
    (await post('login', { email, password })).headers.get('set-cookie')!.split(';')[0];
  const me = async (cookie: string) => (await (await fetch(`${base}/api/auth/me`, { headers: { cookie } })).json()).user;
  // The page's own client: a cookie travels with it, exactly as in the browser.
  const call = (cookie: string, proc: 'mine' | 'admin') => {
    const realFetch = globalThis.fetch;
    globalThis.fetch = (url, init) => realFetch(url, { ...init, headers: { ...(init?.headers as object), cookie } });
    const client = createTRPCClient<typeof testRouter>({ links: createTrpcLinks(`${base}/api/trpc`) as any });
    return client[proc].query().catch(e => e.data?.code).finally(() => { globalThis.fetch = realFetch; });
  };

  it('signs in with any letter case in the email, sets a protected cookie, and the page client is then let through', async () => {
    const res = await post('login', { email: 'owner@EXAMPLE.com', password: PW });
    expect(res.status).toBe(200);
    const setCookie = res.headers.get('set-cookie')!;
    expect(setCookie).toMatch(/HttpOnly/);
    expect(setCookie).toMatch(/SameSite=Strict/);
    const cookie = setCookie.split(';')[0];
    expect(await me(cookie)).toMatchObject({ email: 'Owner@example.com', isAdmin: true });
    expect(await call(cookie, 'mine')).toEqual(expect.stringMatching(/^[0-9a-f-]{36}$/));
    expect(await call(cookie, 'admin')).toBe('ok');
  });

  it('refuses a non-admin, a stranger and a made-up session', async () => {
    expect(await call(await cookieFor('reader@example.com'), 'admin')).toBe('FORBIDDEN');
    expect(await call('', 'mine')).toBe('UNAUTHORIZED');
    expect(await call('bsi_session=made-up', 'mine')).toBe('UNAUTHORIZED');
  });

  it('answers a wrong password and an unknown email the same way', async () => {
    const wrong = await post('login', { email: 'owner@example.com', password: 'not the password' });
    const unknown = await post('login', { email: 'nobody@example.com', password: PW });
    expect([wrong.status, unknown.status]).toEqual([401, 401]);
    expect(await wrong.json()).toEqual(await unknown.json());
    expect(wrong.headers.get('set-cookie')).toBeNull();
  });

  it('stores neither the password nor the session token', async () => {
    const token = (await cookieFor('owner@example.com')).split('=')[1];
    const stored = JSON.stringify([await dbAll('SELECT * FROM users'), await dbAll('SELECT * FROM user_sessions')]);
    expect(stored).not.toContain(PW);
    expect(stored).not.toContain(token);
  });

  it('ends a session on sign-out, on expiry and on a password reset', async () => {
    const out = await cookieFor('owner@example.com');
    expect((await post('logout', {}, { cookie: out })).status).toBe(200);
    expect(await me(out)).toBeNull();

    const expired = await cookieFor('owner@example.com');
    await dbRun("UPDATE user_sessions SET expires_at = now() - interval '1 second'");
    expect(await me(expired)).toBeNull();

    const before = await cookieFor('owner@example.com');
    expect(await setPassword('owner@example.com', `${PW} 2`, true)).toBe('updated');
    expect(await me(before)).toBeNull();
    expect((await post('login', { email: 'owner@example.com', password: PW })).status).toBe(401);
    await setPassword('owner@example.com', PW, true);
  }, 20_000);

  it('refuses another site, a short password, and an eleventh attempt', async () => {
    expect((await post('login', { email: 'owner@example.com', password: PW }, { origin: 'http://evil.example' })).status).toBe(403);
    await expect(setPassword('owner@example.com', 'short', true)).rejects.toThrow(/12 to 200/);
    const statuses: number[] = [];
    for (let i = 0; i < 11; i++) statuses.push((await post('login', { email: 'x@example.com' })).status);
    expect(statuses.slice(0, 10).every(s => s === 400)).toBe(true);
    expect(statuses[10]).toBe(429);
  });
});
