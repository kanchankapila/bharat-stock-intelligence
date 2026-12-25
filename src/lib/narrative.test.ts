import { describe, expect, it } from 'vitest';
import { narrativeText } from './narrative';

describe('narrativeText', () => {
  it('never shows the raw connection error', () => {
    const shown = narrativeText("[Narrative unavailable: HTTPConnectionPool(host='localhost', port=11434)]");
    expect(shown).not.toMatch(/HTTPConnectionPool|\[/);
    expect(shown).toMatch(/could not be produced/);
  });
  it('tells a missing summary from a failed one, and passes a real one through', () => {
    expect(narrativeText(null)).toMatch(/No written summary/);
    expect(narrativeText('Banks led today.')).toBe('Banks led today.');
  });
});
