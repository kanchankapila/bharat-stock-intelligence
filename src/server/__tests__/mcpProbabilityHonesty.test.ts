import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

describe('stock profile probability disclosure', () => {
  it('does not present the unvalidated model output as a trade win probability', () => {
    const source = readFileSync(new URL('../mcpServer.ts', import.meta.url), 'utf8');
    expect(source.includes('**Win Probability:**')).toBe(false);
    expect(source.includes('Win probability unavailable: model outputs are not validated')).toBe(true);
  });

  it('takes the profile verdict from unified_recommendations, not from a component score', () => {
    const source = readFileSync(new URL('../mcpServer.ts', import.meta.url), 'utf8');
    expect(source).toMatch(/FROM unified_recommendations[\s\S]{0,200}MAX\(computed_at\)/);
    expect(source).not.toMatch(/score\.(classification|confidence)/);
  });

  it('prints debt to equity as a ratio, not the stored percent', () => {
    const source = readFileSync(new URL('../mcpServer.ts', import.meta.url), 'utf8');
    expect(source).toContain('fundamentals.debt_to_equity / 100');
  });
});
