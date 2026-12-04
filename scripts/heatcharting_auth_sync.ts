/**
 * Refreshes HEATCHARTING_COOKIE in `.env`. The routes and the stream re-read `.env`, so nothing restarts.
 *
 *   1. HEATCHARTING_LOGIN + HEATCHARTING_PASSWORD set (an account with a password; set one with the
 *      site's "Forgot password"): headless POST /app/auth/login, no browser. Schedulable.
 *   2. Otherwise a persistent Playwright Chromium profile (.cache/heatcharting-playwright, git-ignored):
 *      interactive Google sign-in the first time; `--headless` reuses that profile for a scheduled refresh
 *      while the Google session in it lasts.
 * A cookie is accepted only when /app/auth/me returns a user: it answers 200 {"user":null} for any
 * invalid cookie (AF-20261204-05). Exit 0 written, 1 no valid session, 2 a login code is needed.
 *
 * Usage:
 *   npm run sync:heatcharting-cookie
 *   npm run sync:heatcharting-cookie -- --headless
 */
import 'dotenv/config';
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import { heatChartingUser, loginWithPassword } from '../src/server/heatchartingAuth';

const ENV_PATH = path.resolve(process.cwd(), '.env');
const PROFILE_DIR = path.resolve(process.cwd(), '.cache', 'heatcharting-playwright');
const TARGET_URL = 'https://heatcharting.com/chart/IN:NSE_EQ:1333';

function upsertEnvVar(envPath: string, key: string, value: string): void {
  const existing = fs.existsSync(envPath) ? fs.readFileSync(envPath, 'utf-8') : '';
  const line = `${key}=${value}`;
  const regex = new RegExp(`^${key}=.*$`, 'm');
  const updated = regex.test(existing)
    ? existing.replace(regex, line)
    : `${existing.replace(/\s*$/, '')}\n${line}\n`;
  fs.writeFileSync(envPath, updated, 'utf-8');
}

async function viaPassword(): Promise<string | null | 'code'> {
  const login = process.env.HEATCHARTING_LOGIN;
  const password = process.env.HEATCHARTING_PASSWORD;
  if (!login || !password) return null;
  const r = await loginWithPassword(login, password);
  if (r && 'needsCode' in r) return 'code';
  return r && (await heatChartingUser(r.cookie)) ? r.cookie : null;
}

async function viaBrowser(headless: boolean): Promise<string | null> {
  fs.mkdirSync(PROFILE_DIR, { recursive: true });
  const context = await chromium.launchPersistentContext(PROFILE_DIR, { headless, viewport: { width: 1280, height: 800 } });
  try {
    const page = context.pages()[0] || await context.newPage();
    await page.goto(TARGET_URL, { waitUntil: 'domcontentloaded' });
    if (!headless) console.log('[HeatChartingAuth] Complete the Google sign-in in the browser window if asked.');
    const deadline = Date.now() + (headless ? 30_000 : 180_000);
    while (Date.now() < deadline) {
      const sess = (await context.cookies('https://heatcharting.com')).find((c) => c.name === 'hc_sess' && c.value);
      if (sess && await heatChartingUser(`hc_sess=${sess.value}`)) return `hc_sess=${sess.value}`;
      await page.waitForTimeout(1500);
    }
    return null;
  } finally {
    await context.close();
  }
}

async function main(): Promise<void> {
  const pw = await viaPassword();
  if (pw === 'code') {
    console.error('[HeatChartingAuth] Login wants an emailed code; sign in once interactively.');
    process.exitCode = 2;
    return;
  }
  const cookie = pw ?? await viaBrowser(process.argv.includes('--headless'));
  if (!cookie) {
    console.error('[HeatChartingAuth] No signed-in HeatCharting session.');
    process.exitCode = 1;
    return;
  }
  upsertEnvVar(ENV_PATH, 'HEATCHARTING_COOKIE', cookie);
  console.log(`[HeatChartingAuth] Updated HEATCHARTING_COOKIE in ${ENV_PATH}; the routes and stream pick it up without a restart.`);
}

main().catch((err) => {
  console.error('[HeatChartingAuth] Failed:', err?.message || err);
  process.exit(1);
});
