import { afterEach, describe, expect, it, vi } from 'vitest';
import { cacheDel, cacheGet, cacheSet } from '../cacheService';

describe('in-process cache tier', () => {
  const key = 'test:cache-memory';

  afterEach(async () => {
    vi.restoreAllMocks();
    await cacheDel(key);
  });

  it('keeps one copy of a value: no serialised duplicate when Redis is not in use', async () => {
    const stringify = vi.spyOn(JSON, 'stringify');
    const value = { rows: Array.from({ length: 100 }, (_, i) => ({ i })) };

    await cacheSet(key, value, 60);

    expect(stringify).not.toHaveBeenCalled();
    expect(await cacheGet(key)).toBe(value);
  });
});
