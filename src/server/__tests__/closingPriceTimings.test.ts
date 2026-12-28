import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { JOB_REGISTRY } from '../jobRegistry';
import { isClosingBarPass } from '../marketStatusService';

/**
 * AF-20261228-09. NSE's closing file was published at 16:33 IST on all 8 sessions measured, and the last 15-minute bars
 * settle after the close. Every daily job that reads the day's closes must start after the official closes are stored.
 */
const read = (...p: string[]) => readFileSync(join(__dirname, '..', ...p), 'utf8');
const queues = read('queues.ts');
const all = [queues, ...['operations', 'dl', 'confluence', 'sync', 'agents'].map(f => read('jobs', `${f}.jobs.ts`))].join('\n');
const FILE_OUT = 16 * 60 + 33;

/** Minutes after midnight IST of a job's daily schedule, read from the registration itself. */
function startsAt(jobId: string): number {
  const at = all.indexOf(`jobId: '${jobId}'`);
  expect(at, `${jobId} is registered`).toBeGreaterThan(0);
  const m = [...all.slice(0, at).matchAll(/pattern: '(\d+) (\d+) \* \* 1-5'/g)].pop()!;
  return (Number(m[2]) * 60 + Number(m[1]) + 330) % 1440;
}

describe('closing price timings', () => {
  const official = startsAt('ohlcv-official-close');

  it('stores the official closes after the exchange publishes them, not hours later', () => {
    expect(official).toBeGreaterThan(FILE_OUT);
    expect(official).toBeLessThan(FILE_OUT + 15);
    expect(queues).toContain("['--closing-file']");
  });

  it.each(['stuck-signal-resolver', 'mover-capture-daily', 'dl-feature-daily'])('%s starts after the official closes', (id) => {
    expect(startsAt(id)).toBeGreaterThanOrEqual(official + 10);
  });

  it('reports under its own name, so its success cannot hide a failed gap-fill', () => {
    for (const s of ['success', 'failed']) expect(queues).toContain(`recordHeartbeat('ohlcv-official-close', '${s}'`);
    expect(JOB_REGISTRY.find(j => j.jobName === 'ohlcv-official-close')?.cronPattern).toBe('10 11 * * 1-5');
  });

  it('fetches the 15-minute bars once more after the close, and only then', () => {
    const ist = (h: number, m: number) => new Date(Date.UTC(2026, 11, 28, h, m) - 330 * 60_000);
    expect(isClosingBarPass(ist(16, 0))).toBe(true);
    for (const t of [ist(15, 30), ist(15, 45), ist(16, 15), ist(9, 0)]) expect(isClosingBarPass(t)).toBe(false);
    const body = queues.slice(queues.indexOf('async function processIntradayFetcher'), queues.indexOf('async function processMoverCapture'));
    expect(body).toMatch(/isClosingBarPass\(new Date\(\)\) && !\(await shouldSkipOnTradingHoliday/);
    expect(JOB_REGISTRY.find(j => j.jobName === 'intraday-fetcher')!.lateDeadlineCronPatterns).toContain('30 10 * * 1-5');
  });

  // AF-20261228-11: NSE stamped the futures file as late as 19:52, after the evening pipeline had read it at 19:26.
  it('reads the futures and options files again after their latest publication, and grades the news leads', () => {
    expect(startsAt('q2-drift-shadow-arm-daily')).toBeGreaterThan(20 * 60 + 30);
    const body = queues.slice(queues.indexOf("new StepTracker('q2-drift-shadow-arm')"), queues.indexOf("recordHeartbeat('q2-drift-shadow-arm', 'success'"));
    const order = ['nse_fo_bhav_history_fetcher.py', 'nse_fo_market_positioning_fetcher.py', 'news_leads_shadow.py'].map(f => body.indexOf(f));
    expect(order[0]).toBeGreaterThan(0);
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });
});
