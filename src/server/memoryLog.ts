/**
 * Writes this process's memory to the server log every 15 minutes, with its age.
 *
 * pm2 reports only the launcher, not this process, and a slow leak shows only in readings hours
 * apart within one process life. Restarts kept ending the readings taken by hand (AF-20261222-41).
 */
const INTERVAL_MS = 15 * 60_000;
const mb = (bytes: number) => Math.round(bytes / 1024 / 1024);

export function memoryLine(m: NodeJS.MemoryUsage, uptimeSeconds: number): string {
  return `[MEMORY] up=${(uptimeSeconds / 3600).toFixed(1)}h rss=${mb(m.rss)}MB `
    + `heapUsed=${mb(m.heapUsed)}MB heapTotal=${mb(m.heapTotal)}MB external=${mb(m.external)}MB`;
}

export function startMemoryLog(): void {
  setInterval(() => console.log(memoryLine(process.memoryUsage(), process.uptime())), INTERVAL_MS).unref();
}
