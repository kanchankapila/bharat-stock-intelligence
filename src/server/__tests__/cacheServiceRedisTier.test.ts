import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

const store = new Map<string, string>();
const failWrites = { on: false };

vi.mock('ioredis', () => ({
  default: class {
    private handlers: Record<string, () => void> = {};
    on(event: string, fn: () => void) { this.handlers[event] = fn; return this; }
    async connect() { this.handlers.connect?.(); }
    async get(key: string) { return store.get(key) ?? null; }
    async setex(key: string, _ttl: number, value: string) {
      if (failWrites.on) throw new Error('redis write failed');
      store.set(key, value);
    }
    async del(key: string) { return store.delete(key) ? 1 : 0; }
  },
}));

import { cacheDel, cacheGet, cacheSet, initCache } from '../cacheService';

const TWELVE_HOURS = 12 * 60 * 60;
const key = 'test:long-lived';

describe('in-process copy of a value that Redis also holds', () => {
  beforeAll(async () => { await initCache(); });
  afterEach(async () => {
    vi.useRealTimers();
    failWrites.on = false;
    await cacheDel(key);
  });

  it('leaves this process after five minutes, and the value is still served from Redis', async () => {
    vi.useFakeTimers();
    const value = { rows: [1, 2, 3] };
    await cacheSet(key, value, TWELVE_HOURS);
    expect(await cacheGet(key)).toBe(value);

    vi.advanceTimersByTime(5 * 60_000 + 1);

    const later = await cacheGet(key);
    expect(later).toEqual(value);
    expect(later).not.toBe(value);
  });

  it('stays for its full life when Redis refused the write', async () => {
    vi.useFakeTimers();
    failWrites.on = true;
    const value = { rows: [1] };
    await cacheSet(key, value, TWELVE_HOURS);

    vi.advanceTimersByTime(60 * 60_000);

    expect(await cacheGet(key)).toBe(value);
  });

  it('never outlives a shorter requested life', async () => {
    vi.useFakeTimers();
    await cacheSet(key, { a: 1 }, 60);
    store.delete(key);
    vi.advanceTimersByTime(61_000);
    expect(await cacheGet(key)).toBeNull();
  });
});
