import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

// Comments that state a fact the code does not maintain. Both were wrong for weeks.
const read = (p: string) => readFileSync(resolve(__dirname, '..', p), 'utf8');

describe('source comment claims', () => {
  it('queues.ts names FILTER_CATALOG instead of hand-counting filters (AF-20261209-17)', () => {
    // 28 and then 71 were written here while the catalog held 70.
    expect(read('queues.ts').match(/\b\d+ (live )?filters\b/g)).toBeNull();
  });

  it('factor_edge.py does not call median-relative excess beta-neutral (AF-20261209-30)', () => {
    expect(read('factor_edge.py')).not.toMatch(/strips? out (the )?market beta/);
  });
});
