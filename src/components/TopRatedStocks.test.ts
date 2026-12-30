import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

describe('TopRatedStocks error honesty', () => {
  it('does not render a failed query as a legitimate empty ranking', () => {
    const source = readFileSync(new URL('./TopRatedStocks.tsx', import.meta.url), 'utf8');
    expect(source).toContain('isError: boolean');
    expect(source).toMatch(/stocks\.length === 0 && !isLoading && !isError/);
    expect(source).toContain('Could not load this ranking');
  });

  it('names the 15-session list by its real holding period, not as long term', () => {
    const source = readFileSync(new URL('./TopRatedStocks.tsx', import.meta.url), 'utf8');
    expect(source).toContain('title="Positional (up to 15 sessions)"');
    expect(source).not.toMatch(/Institutional|Long[ -]term|LT Coverage/i);
  });
});
