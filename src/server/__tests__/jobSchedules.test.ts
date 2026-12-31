import fs from 'fs';
import path from 'path';
import ts from 'typescript';
import { beforeAll, describe, expect, it, vi } from 'vitest';

/**
 * Runs the real initQueues() against a fake BullMQ, then reads what it registered: every schedule, and what each
 * worker records when a run ends (AF-20261231-01). Nothing here can reach Redis, the database or Telegram.
 */
const seen = vi.hoisted(() => ({
  schedules: [] as Array<{ queue: string; id: string; repeat: any; template: any }>,
  workers: [] as Array<{ queue: string; on: Record<string, (...a: any[]) => any> }>,
  recorded: [] as any[][],
}));

vi.mock('bullmq', () => ({
  Queue: class {
    constructor(public name: string) {}
    getJobSchedulers = async () => []; removeJobScheduler = async () => true;
    upsertJobScheduler = async (id: string, repeat: any, template: any) => { seen.schedules.push({ queue: this.name, id, repeat, template }); };
    getJobs = async () => []; add = async () => ({}); drain = async () => {}; on = () => this;
    getActiveCount = async () => 1; getWaitingCount = async () => 0; getDelayedCount = async () => 0;
    getJobCounts = async () => ({}); close = async () => {};
  },
  Worker: class {
    handlers: Record<string, any> = {};
    constructor(queue: string) { seen.workers.push({ queue, on: this.handlers }); }
    on(event: string, fn: any) { this.handlers[event] = fn; return this; }
  },
  QueueEvents: class { on() { return this; } },
}));
vi.mock('ioredis', () => {
  class Redis { on() { return this; } connect = async () => {}; config = async () => 'OK'; quit = async () => 'OK'; disconnect() {} }
  return { default: Redis, Redis };
});
vi.mock('../dbAsync', () => ({ dbGet: vi.fn(async () => undefined), dbAll: vi.fn(async () => []), dbRun: vi.fn(async () => ({})) }));
vi.mock('../jobHeartbeat', async (real) => ({
  ...(await real<object>()), startHeartbeatMonitor: vi.fn(),
  bullJobDurationMs: (job: any) => (job?.processedOn ? 'ms' : undefined),
  recordHeartbeat: vi.fn(async (...a: any[]) => { seen.recorded.push(['heartbeat', ...a]); }),
}));
vi.mock('../monitoringService', async (real) => ({
  ...(await real<object>()), updateMonitorState: vi.fn((...a: any[]) => { seen.recorded.push(['monitor', ...a]); }),
}));
vi.mock('../telegramService', async (real) => ({ ...(await real<object>()), telegramService: { sendMarkdownMessage: vi.fn(async () => true) } }));
vi.mock('../jobWatchdog', () => ({ startJobWatchdog: vi.fn(), buildDailyDigest: vi.fn() }));

import { JOB_REGISTRY } from '../jobRegistry';
import { CRON, EVERY } from '../jobSchedules';
import { recordCompletedRun } from '../jobs/registerJob';
import { initQueues } from '../queues';

/** What a worker records when a run of `jobName` ends with this result, or fails. */
async function verdict(worker: (typeof seen.workers)[number], jobName: string, result: any, error?: Error, data: any = {}) {
  seen.recorded.length = 0;
  const job = { name: jobName, id: '1', data, processedOn: 1, returnvalue: result };
  if (error) await worker.on.failed?.(job, error); else await worker.on.completed?.(job, result);
  return seen.recorded.map((r) => r.map((v) => (typeof v === 'number' ? 'ms' : v)));
}

const RESULTS: Record<string, any> = {
  nothing: undefined, skipped: { skipped: true }, recorded: { monitorAlreadyRecorded: true, success: true },
  failed: { success: false, failedSteps: ['a', 'b'] }, failedRecorded: { success: false, monitorAlreadyRecorded: true }, ok: { success: true, count: 3 },
  mainCycle: { mainCycle: true },
};

beforeAll(async () => {
  delete process.env.SCHEDULER_PAUSED;
  process.env.LM_STUDIO_BASE_URL = 'http://127.0.0.1:1'; // without a model, company-profiles-sync is not scheduled
  for (const m of ['log', 'warn', 'error'] as const) vi.spyOn(console, m).mockImplementation(() => {});
  expect(await initQueues()).toBe(true);
}, 120_000);

/** Schedules typed as text or numbers in a source file: a five-field cron string, or an `every`/`everyMs` (or a repeat's `offset`) with a number in it. */
function typedSchedules(name: string, text: string): string[] {
  const file = ts.createSourceFile(name, text, ts.ScriptTarget.Latest, true);
  const found: string[] = [];
  const hasNumber = (n: ts.Node): boolean => ts.isNumericLiteral(n) || !!ts.forEachChild(n, (c) => hasNumber(c) || undefined);
  const visit = (n: ts.Node): void => {
    const cron = ts.isStringLiteralLike(n) && /^[\d*,/-]+(\s+[\d*,/-]+){4}$/.test(n.text);
    const gap = ts.isPropertyAssignment(n) && hasNumber(n.initializer) && (/^(every|everyMs)$/.test(n.name.getText())
      || (n.name.getText() === 'offset' && ts.isPropertyAssignment(n.parent.parent) && n.parent.parent.name.getText() === 'repeat')); // not a page's offset
    if (cron || gap) found.push(`${name}:${file.getLineAndCharacterOfPosition(n.getStart()).line + 1} ${n.getText()}`);
    ts.forEachChild(n, visit);
  };
  visit(file);
  return found;
}

describe('a job time is typed only in jobSchedules.ts', () => {
  it('no other server file types one', () => {
    const root = path.resolve(__dirname, '..');
    const files = (fs.readdirSync(root, { recursive: true }) as string[])
      .filter((f) => f.endsWith('.ts') && !/node_modules|__tests__|\.test\.ts$|\.d\.ts$|^jobSchedules\.ts$/.test(f));
    expect(files.length).toBeGreaterThan(100);
    expect(files.flatMap((f) => typedSchedules(f, fs.readFileSync(path.join(root, f), 'utf8')))).toEqual([]);
  });

  it('the scan sees every way a time was typed before', () => {
    for (const planted of ["x = { repeat: { pattern: '20 13 * * 1-5', tz: 'Etc/UTC' } }", "x = { cronPatterns: ['*/15 4-9 * * 1-5'] }",
      'x = { repeat: { every: 15 * 60 * 1000 } }', 'x = { everyMs: 900000 }', "x = { repeat: { ...EVERY['news-sentiment'], offset: 30 * 60_000 } }"]) {
      expect(typedSchedules('planted.ts', planted), planted).toHaveLength(1);
    }
    expect(typedSchedules('ok.ts', "x = { repeat: { pattern: CRON['ml-daily-ops'] }, everyMs: EVERY['news-sentiment'].every } // '20 13 * * 1-5'")).toEqual([]);
  });

  it('a job in JOB_REGISTRY is judged on its own time', () => {
    const own = JOB_REGISTRY.filter((j) => j.jobName in CRON || j.jobName in EVERY);
    expect(own.length).toBeGreaterThan(50);
    for (const j of own) expect(j.cronPattern ?? j.everyMs, j.jobName).toBe((CRON as any)[j.jobName] ?? (EVERY as any)[j.jobName].every);
  });
});

describe('what a finished run records', () => {
  it.each([
    ['a skip: nothing, so it cannot hide an earlier failure', { skipped: true }, [], false],
    ['a run its StepTracker already recorded: nothing more', { success: false, monitorAlreadyRecorded: true }, [], true],
    ['failed steps: a failure that names them', { success: false, failedSteps: ['a', 'b'] }, [['j', 'failed', '2 step(s) failed: a, b', 7]], true],
    ['success: false alone: a failure', { success: false }, [['j', 'failed', undefined, 7]], true],
    ['no result: a success', undefined, [['j', 'success', undefined, 7]], true],
  ])('%s', (_what, result, expected, ran) => {
    const calls: any[][] = [];
    expect(recordCompletedRun('j', result, 7, (...a) => { calls.push(a); })).toBe(ran);
    expect(calls).toEqual(expected);
  });

  it('is the same for every worker', async () => {
    const silent: string[] = [];
    let checked = 0;
    for (const w of seen.workers) {
      for (const name of new Set([...seen.schedules.filter((s) => s.queue === w.queue).map((s) => s.template?.name), 'other'])) {
        const ran = await verdict(w, name, { success: true, mainCycle: true });
        if (!ran.length) { silent.push(w.queue); continue; }
        checked++;
        const [recorder, monitor] = ran[0];
        const at = `${w.queue} ${name}`;
        expect(ran, at).toEqual([[recorder, monitor, 'success', undefined, 'ms']]);
        expect(await verdict(w, name, { skipped: true, mainCycle: true }), at).toEqual([]);
        expect(await verdict(w, name, { success: false, monitorAlreadyRecorded: true, mainCycle: true }), at).toEqual([]);
        expect(await verdict(w, name, { success: false, failedSteps: ['a', 'b'], mainCycle: true }), at)
          .toEqual([[recorder, monitor, 'failed', '2 step(s) failed: a, b', 'ms']]);
      }
    }
    expect(checked).toBeGreaterThan(60);
    // These record a finished run from inside their processor, or (the two backtests) keep no job record.
    expect([...new Set(silent)].sort()).toEqual(['closed-day-early-batch', 'factor-backtest', 'intraday-preopen', 'market-regime-refresh',
      'ml-daily-ops', 'ml-nightly-extras', 'ml-weekly-data', 'ml-weekly-retrain', 'preopen-snapshot', 'quant-eod-sync', 'walk-forward-optimize']);
  });
});

describe('what initQueues() registers', () => {
  it('is the whole list, each time once', () => {
    const time = (r: any) => r.pattern ?? `every ${r.every} offset ${r.offset ?? 0}`;
    expect(seen.schedules.map((s) => time(s.repeat)).sort()).toEqual([...Object.values(CRON).map((pattern) => time({ pattern })), ...Object.values(EVERY).map(time)].sort());
    expect(seen.schedules.filter((s) => s.repeat.pattern && s.repeat.tz !== 'Etc/UTC')).toEqual([]);
  });

  it('writes the full record when asked, to compare two versions of the code', async () => {
    const out = process.env.JOB_CONTRACT_OUT;
    if (!out) return;
    const lines = seen.schedules.map((s) => `schedule ${s.queue} | ${s.id} | ${JSON.stringify({ ...s.repeat, startDate: undefined })} | ${JSON.stringify(s.template)}`);
    for (const [i, w] of seen.workers.entries()) {
      const names = [...new Set([...seen.schedules.filter((s) => s.queue === w.queue).map((s) => s.template?.name), 'other'])];
      for (const n of names) {
        const at = async (k: string, r: any, e?: Error, d?: any) => lines.push(`worker ${i} ${w.queue} | ${n} | ${k} | ${JSON.stringify(await verdict(w, n, r, e, d))}`);
        for (const [k, r] of Object.entries(RESULTS)) if (r || w.queue !== 'stock-refresh') await at(k, r);
        await at('threw', undefined, new Error('boom')); await at('threw one symbol', undefined, new Error('boom'), { symbol: 'TCS' });
      }
    }
    fs.writeFileSync(out, lines.join('\n') + '\n');
  });
});
