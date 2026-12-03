import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';

// AF-20260927-12 (bugs-jobs-runtime.md): a runPython call without its third argument gets the
// runner's 5-minute default, and the step stays green until data growth pushes it past 300 s.
// Every scheduled call must name its budget.
const SERVER = path.join(__dirname, '..');
const sources = ['queues.ts', ...fs.readdirSync(path.join(SERVER, 'jobs'))
  .filter(f => f.endsWith('.ts') && !f.includes('.test.')).map(f => path.join('jobs', f))];

export function unbudgetedCalls(src: string): string[] {
  const out: string[] = [];
  const re = /\brunPython\(/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(src))) {
    let depth = 1, i = m.index + m[0].length, quote = '', start = i;
    const args: string[] = [];
    for (; i < src.length && depth; i++) {
      const c = src[i];
      if (quote) { if (c === quote && src[i - 1] !== '\\') quote = ''; continue; }
      if (c === "'" || c === '"' || c === '`') quote = c;
      else if ('([{'.includes(c)) depth++;
      else if (')]}'.includes(c)) depth--;
      else if (c === ',' && depth === 1) { args.push(src.slice(start, i)); start = i + 1; }
    }
    args.push(src.slice(start, i - 1));
    const given = args.map(a => a.trim()).filter(Boolean);
    if (given.length < 3) out.push(`line ${src.slice(0, m.index).split('\n').length}: runPython(${given.join(', ').slice(0, 60)})`);
  }
  return out;
}

describe('every scheduled runPython call names its budget', () => {
  it('flags a call that omits the third argument', () => {
    expect(unbudgetedCalls("await runPython('x.py', ['--a'])")).toHaveLength(1);
    expect(unbudgetedCalls("await runPython('x.py', ['--a'], 15 * 60_000)")).toHaveLength(0);
    // Final review 2026-12-03: these shapes were skipped (first argument not a quote) or
    // miscounted (a trailing comma read as a third argument).
    expect(unbudgetedCalls('await runPython(`x.py`, [])')).toHaveLength(1);
    expect(unbudgetedCalls('await runPython(script, args)')).toHaveLength(1);
    expect(unbudgetedCalls("await runPython('x.py', [],)")).toHaveLength(1);
    expect(unbudgetedCalls("await runPython(`${dir}/x.py`, [a, b], 60_000)")).toHaveLength(0);
  });

  it('finds no unbudgeted call in queues.ts or jobs/*.ts', () => {
    let scanned = 0;
    const bad: string[] = [];
    for (const rel of sources) {
      const src = fs.readFileSync(path.join(SERVER, rel), 'utf-8');
      scanned += (src.match(/\brunPython\(/g) ?? []).length;
      for (const b of unbudgetedCalls(src)) bad.push(`${rel} ${b}`);
    }
    expect(scanned).toBeGreaterThan(50);
    expect(bad).toEqual([]);
  });
});
