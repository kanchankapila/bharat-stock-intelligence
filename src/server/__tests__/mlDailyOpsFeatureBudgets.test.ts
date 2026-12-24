import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const queuesSource = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');

describe('ml-daily-ops full-universe feature budgets', () => {
  it.each(['sector_global_corr.py', 'hv_features.py'])(
    '%s retains lock-contention headroom',
    (script) => {
      const escaped = script.replace('.', '\\.');
      const match = queuesSource.match(
        new RegExp(`runPython\\('${escaped}', \\[\\], ([^\\n]+)\\)`),
      );

      expect(match, `${script} runPython call not found`).not.toBeNull();
      expect(match![1].trim()).toBe('10 * 60_000');
    },
  );

  it.each(['5', '15'])(
    'gives performance_tracker horizon %s at least the measured 30-minute budget',
    (horizon) => {
      const match = queuesSource.match(
        new RegExp(`runPython\\('performance_tracker\\.py', \\['--horizon', '${horizon}'\\], ([^\\n)]+)\\)`),
      );

      expect(match, `performance_tracker horizon ${horizon} runPython call not found`).not.toBeNull();
      expect(match![1].trim()).toBe('30 * 60_000');
    },
  );
});

// AF-20261225-03: hv_features divides iv_rank by hv_20d; run before the stock chains it found no iv_rank for the day.
it('hv_features runs after the option chains have given the day its iv_rank', () => {
  const hv = [...queuesSource.matchAll(/runPython\('hv_features\.py'/g)].map((m) => m.index!);
  const chain = queuesSource.indexOf("runPython('stock_option_chain_fetcher.py'");
  const iv = queuesSource.indexOf("runPython('iv_features.py', []");
  expect(hv).toHaveLength(1);
  expect(chain).toBeGreaterThan(0);
  expect(iv).toBeGreaterThan(chain);
  expect(hv[0]).toBeGreaterThan(iv);
});
