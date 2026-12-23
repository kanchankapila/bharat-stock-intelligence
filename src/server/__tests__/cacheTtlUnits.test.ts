import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';

const SERVER_DIR = path.join(process.cwd(), 'src/server');
const ONE_DAY_S = 86_400;

/** Literal lifetimes passed to fetchWithCache(key, fetcher, ttlSeconds). */
function literalLifetimes(file: string, text: string): Array<{ at: string; ttl: number }> {
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  const found: Array<{ at: string; ttl: number }> = [];
  const visit = (node: ts.Node): void => {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 'fetchWithCache') {
      const ttl = node.arguments[2];
      if (ttl && ts.isNumericLiteral(ttl)) {
        const line = source.getLineAndCharacterOfPosition(node.getStart()).line + 1;
        found.push({ at: `${file}:${line}`, ttl: Number(ttl.text) });
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return found;
}

describe('fetchWithCache lifetimes are in seconds', () => {
  it('no call keeps an answer for more than a day, which is what milliseconds would do', () => {
    const lifetimes = (readdirSync(SERVER_DIR, { recursive: true }) as string[])
      .filter((f) => f.endsWith('.ts') && !f.includes('__tests__'))
      .flatMap((f) => literalLifetimes(f, readFileSync(path.join(SERVER_DIR, f), 'utf8')));

    expect(lifetimes.length).toBeGreaterThan(50);
    expect(lifetimes.filter((l) => l.ttl > ONE_DAY_S)).toEqual([]);
  });
});
