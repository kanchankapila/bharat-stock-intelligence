import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

// AF-20261222-08: schedules are Job Schedulers and the stored entries are in that form. BullMQ 6 is the
// tested major; a 7 needs its own breaking-change review and a rehearsal against a copy of the schedules
// (research/out/bullmq-v6-migration-20261222/README.md). Replaces the v5 pin of AF-20261004-05.
const ROOT = join(__dirname, '..', '..', '..');
const read = (f: string) => JSON.parse(readFileSync(join(ROOT, f), 'utf8'));

describe('bullmq stays on the rehearsed major', () => {
  it('package.json allows major 6 only', () => {
    expect(read('package.json').dependencies.bullmq).toMatch(/^[\^~]?6\./);
  });

  it('the lockfile resolves one bullmq, on major 6', () => {
    const copies = Object.entries(read('package-lock.json').packages as Record<string, { version: string }>)
      .filter(([path]) => path.endsWith('node_modules/bullmq')).map(([, p]) => p.version);
    expect(copies).toHaveLength(1);
    expect(copies[0]).toMatch(/^6\./);
  });

  it('ioredis is a direct dependency, because bullmq 6 no longer installs it', () => {
    expect(read('package.json').dependencies.ioredis).toBeTruthy();
  });
});
