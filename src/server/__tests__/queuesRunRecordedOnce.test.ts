import { readFileSync } from 'fs';
import { resolve } from 'path';
import { describe, expect, it } from 'vitest';

// StepTracker.finish() already writes the job-level heartbeat. A worker handler that records the
// same run again doubled job_run_history for six queues.ts jobs (read 2026-12-04).
const src = readFileSync(resolve(__dirname, '../queues.ts'), 'utf-8').replace(/\r/g, '');

// An inline `new StepTracker(x).runQuiet()` never calls finish(), so it records no run of its own.
const tracked = [...src.matchAll(/const T = new StepTracker\('([^']+)'\)/g)].map(m => {
  const finishAt = src.indexOf('T.finish()', m.index);
  return { name: m[1], at: m.index, finishAt, tail: src.slice(finishAt, finishAt + 300).split('\n').slice(0, 4).join('\n') };
});

function successHandler(name: string): string | undefined {
  return [...src.matchAll(/\.on\('completed',[\s\S]*?\n    \}\);/g)]
    .map(m => m[0])
    .find(body => body.includes(`recordHeartbeat('${name}', 'success'`));
}

describe('a queues.ts run is recorded once', () => {
  it('finds the tracked jobs it is guarding', () => {
    expect(tracked.length).toBeGreaterThanOrEqual(8);
  });

  it('a completed handler beside a StepTracker returns when the run is already recorded', () => {
    const doubled = tracked
      .filter(t => {
        const handler = successHandler(t.name);
        if (!handler) return false;
        const guard = handler.search(/monitorAlreadyRecorded\) return;/);
        return guard < 0 || guard > handler.indexOf('recordHeartbeat(')
          || !t.tail.includes('monitorAlreadyRecorded: verdict.monitorAlreadyRecorded');
      })
      .map(t => t.name);
    expect(doubled).toEqual([]);
  });

  it('a failed verdict is not also thrown into a failed handler that records it', () => {
    const doubled = tracked
      .filter(t => src.includes(`recordHeartbeat('${t.name}', 'failed'`) && /\bthrow\b/.test(t.tail))
      .map(t => t.name);
    expect(doubled).toEqual([]);
  });

  // finish() reports wall time since the tracker was made, so it has to be made before the work.
  it.each([
    ['stock-refresh', 'fetchAndPersistOHLCVData();'],
    ['live-screener-collect', 'await runLiveScreenerCollection()'],
    ['intraday-fetcher', "await runPython('intraday_fetcher.py'"],
  ])('%s starts its tracker before the main work', (name, work) => {
    const tracker = src.indexOf(`new StepTracker('${name}')`);
    expect(src.indexOf(work, tracker)).toBeGreaterThan(tracker);
    expect(src.indexOf(work, tracker)).toBeLessThan(src.indexOf('T.finish()', tracker));
  });
});
