import log from './logger';
import { dbGet } from './dbAsync';

/**
 * Tells a service outside this machine that the platform is alive. Every other monitor here runs
 * inside bharat-server, so none of them can report the laptop being asleep, off or without pm2
 * (AF-20260917-14). The service raises the alert when these pings stop. HEALTHCHECK_PLATFORM_URL is
 * the check's own ping URL (Healthchecks.io: https://hc-ping.com/<uuid>); unset means off. The
 * request carries nothing about the platform. scripts/backup_pg.py pings its own check.
 */
const INTERVAL_MS = 5 * 60_000;
const TIMEOUT_MS = 10_000;

export function platformPingUrl(env: NodeJS.ProcessEnv = process.env): string | null {
  const raw = env.HEALTHCHECK_PLATFORM_URL?.trim();
  if (!raw) return null;
  try {
    if (new URL(raw).protocol === 'https:') return raw.replace(/\/+$/, '');
  } catch { /* reported below */ }
  // The URL works as a password for the check, so it is never printed.
  log.warn('[EXTERNAL-HEARTBEAT] HEALTHCHECK_PLATFORM_URL is not a valid https URL; the outside alert is off.');
  return null;
}

/** One ping: plain when the database answers, /fail when it does not. */
export async function pingPlatform(url: string): Promise<'ok' | 'fail' | 'unsent'> {
  let timer: NodeJS.Timeout | undefined;
  const healthy = await Promise.race([
    dbGet('SELECT 1 AS ok').then(() => true, () => false),
    new Promise<boolean>(resolve => { timer = setTimeout(() => resolve(false), TIMEOUT_MS); }),
  ]);
  clearTimeout(timer);
  try {
    const res = await fetch(healthy ? url : `${url}/fail`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
    // Healthchecks.io answers 200 "OK (not found)" for a URL that matches no check.
    const body = await res.text();
    if (!res.ok || /not found/i.test(body)) throw new Error(`HTTP ${res.status} ${body.slice(0, 40)}`);
    return healthy ? 'ok' : 'fail';
  } catch (err) {
    log.warn(`[EXTERNAL-HEARTBEAT] ping not delivered: ${(err as Error).message}`);
    return 'unsent';
  }
}

export function startExternalHeartbeat(): void {
  const url = platformPingUrl();
  if (!url) {
    log.info('[EXTERNAL-HEARTBEAT] off: HEALTHCHECK_PLATFORM_URL is not set.');
    return;
  }
  void pingPlatform(url);
  setInterval(() => { void pingPlatform(url); }, INTERVAL_MS).unref();
  log.info('[EXTERNAL-HEARTBEAT] on: pinging every 5 minutes.');
}
