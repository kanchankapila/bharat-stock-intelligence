/** AF-20261222-80: nothing on a schedule may rewrite live weights without a forward test. */
import { describe, expect, it } from 'vitest';
import fs from 'fs';
import path from 'path';

const read = (p: string) => fs.readFileSync(path.join(process.cwd(), p), 'utf8');

describe('no scheduled job rewrites live weights', () => {
  it.each(['src/server/queues.ts', ...fs.readdirSync('src/server/jobs').map(f => `src/server/jobs/${f}`)])('%s', file => {
    expect(read(file)).not.toMatch(/runPython\(\s*'(strategy|backtest)_optimizer\.py'/);
  });

  it('the optimizer agent only reports', () => {
    const src = read('src/server/agents/optimizer_agent.py');
    expect(src).not.toMatch(/UPDATE\s+screener_master/i);
    expect(src).not.toMatch(/requests\.post|\/optimize/);
  });
});
