/**
 * HeatCharting session cookie: where it is read from and how it is proven valid (AF-20261204-05).
 *
 * - `/app/auth/me` answers 200 `{"user":null}` for a missing or invalid cookie, so a session is valid
 *   only when `user` is non-null; `resp.ok` alone accepts anything.
 * - The cookie is read from `.env` on every call (ahead of the process variable), so a refresh by
 *   `scripts/heatcharting_auth_sync.ts` reaches the routes and the stream without a server restart.
 */
import fs from 'fs';
import path from 'path';
import dotenv from 'dotenv';

const BASE_URL = 'https://heatcharting.com';

export function normalizeHeatChartingCookie(raw: string | undefined | null): string | null {
  const v = raw?.trim().replace(/^['"]|['"]$/g, '');
  if (!v) return null;
  return v.includes('=') ? v : `hc_sess=${v}`;
}

export function readHeatChartingCookie(envPath = path.resolve(process.cwd(), '.env')): string | null {
  try {
    const fromFile = dotenv.parse(fs.readFileSync(envPath, 'utf-8')).HEATCHARTING_COOKIE;
    const c = normalizeHeatChartingCookie(fromFile);
    if (c) return c;
  } catch {
    // no .env: fall back to the process variable
  }
  return normalizeHeatChartingCookie(process.env.HEATCHARTING_COOKIE);
}

export async function heatChartingUser(
  cookie: string,
  fetchImpl: typeof fetch = fetch,
): Promise<Record<string, unknown> | null> {
  try {
    const resp = await fetchImpl(`${BASE_URL}/app/auth/me`, { headers: { Cookie: cookie }, cache: 'no-store' });
    if (!resp.ok) return null;
    const body = await resp.json() as { user?: Record<string, unknown> | null };
    return body.user ?? null;
  } catch {
    return null;
  }
}

/** Headless sign-in for an account that has a password (the site's own form posts the same body).
 *  A login that answers with a `ticket` wants an emailed code: report it, do not guess. */
export async function loginWithPassword(
  login: string,
  password: string,
  fetchImpl: typeof fetch = fetch,
): Promise<{ cookie: string } | { needsCode: true } | null> {
  const resp = await fetchImpl(`${BASE_URL}/app/auth/login`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ login, password }),
    redirect: 'manual',
  });
  const setCookie = resp.headers.get('set-cookie') ?? '';
  const m = /(?:^|[;,]\s*)hc_sess=([^;]+)/.exec(setCookie);
  if (m) return { cookie: `hc_sess=${m[1]}` };
  const body = await resp.json().catch(() => ({})) as { ticket?: unknown };
  return body.ticket ? { needsCode: true } : null;
}
