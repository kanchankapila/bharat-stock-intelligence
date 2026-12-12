import { describe, it, expect } from 'vitest';
import { readFileSync } from 'fs';
import { join } from 'path';
import { fetchEtMarketstatsAllPages } from '../etMarketstats';

// AF-20261209-19: page 1 held only 100 rows of lists with up to 4,033, so membership was an arbitrary top slice.
const def = { endpoint: 'technical-data', viewId: 1 } as any;
const mk = (total: number) => async (_d: any, size = 100, no = 1) => {
  const from = (no - 1) * size;
  const n = Math.max(0, Math.min(size, total - from));
  return {
    dataList: Array.from({ length: n }, (_, i) => ({ assetSymbol: `S${from + i}` })),
    headerFields: [],
    pageSummary: { totalRecords: total, totalpages: Math.ceil(total / size), pagesize: size, pageno: no },
  } as any;
};

describe('fetchEtMarketstatsAllPages', () => {
  it('collects every row across pages', async () => {
    const r = await fetchEtMarketstatsAllPages(def, { fetchPage: mk(2350) });
    expect(r.dataList.length).toBe(2350);
    expect(new Set(r.dataList.map((x: any) => x.assetSymbol)).size).toBe(2350);
  });

  it('makes one request for a short list', async () => {
    let calls = 0;
    const f = mk(80);
    await fetchEtMarketstatsAllPages(def, { fetchPage: async (...a: any[]) => { calls++; return (f as any)(...a); } });
    expect(calls).toBe(1);
  });

  it('throws when a later page fails instead of returning a partial list', async () => {
    const f = mk(2500);
    await expect(fetchEtMarketstatsAllPages(def, {
      fetchPage: async (d: any, s?: number, n?: number) => { if (n === 2) throw new Error('boom'); return (f as any)(d, s, n); },
    })).rejects.toThrow('boom');
  });

  it('refuses a list longer than the page cap', async () => {
    await expect(fetchEtMarketstatsAllPages(def, { fetchPage: mk(9000), maxPages: 5 })).rejects.toThrow(/partial membership/);
  });

  it('the sync uses the all-pages fetcher', () => {
    const src = readFileSync(join(__dirname, '..', 'etMarketstatsSync.ts'), 'utf8');
    expect(src).toContain('fetchEtMarketstatsAllPages(def');
    expect(src).not.toMatch(/await fetchEtMarketstatsScreener\(/);
  });
});
