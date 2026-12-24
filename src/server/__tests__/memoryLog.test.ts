import { readFileSync } from 'node:fs';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { memoryLine, startMemoryLog } from '../memoryLog';

const MB = 1024 * 1024;

describe('server memory log', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('prints the process age and its memory in MB', () => {
    const usage = { rss: 600 * MB, heapUsed: 300 * MB, heapTotal: 400 * MB, external: 50 * MB, arrayBuffers: 0 };
    expect(memoryLine(usage, 9000)).toBe('[MEMORY] up=2.5h rss=600MB heapUsed=300MB heapTotal=400MB external=50MB');
  });

  it('writes one line every 15 minutes', () => {
    vi.useFakeTimers();
    const log = vi.spyOn(console, 'log').mockImplementation(() => {});
    startMemoryLog();
    vi.advanceTimersByTime(60 * 60_000);
    expect(log.mock.calls.filter(([l]) => String(l).startsWith('[MEMORY]'))).toHaveLength(4);
  });

  it('is started by the server', () => {
    expect(readFileSync(path.join(process.cwd(), 'server.ts'), 'utf8')).toMatch(/^\s*startMemoryLog\(\);/m);
  });
});
