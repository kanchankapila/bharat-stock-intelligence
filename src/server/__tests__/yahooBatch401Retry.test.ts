/**
 * A 401 from Yahoo's v7 quote endpoint means the cookie/crumb pair is no longer valid (or the
 * handshake timed out and the batch went out crumb-less). 2026-12-13 01:35 IST: all three
 * handshake attempts aborted, 8 parallel batches got 401, 400 symbols were skipped -- and the
 * handshake succeeded one second later. The batch must drop the dead session, re-handshake and
 * retry once instead of returning an empty map.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchBatchYahooFinance } from '../liveStockData';

function handshakeResponse(url: string, crumb: string): Response | null {
  if (url.startsWith('https://fc.yahoo.com')) {
    const h = new Headers();
    h.append('set-cookie', 'A3=abc; Path=/');
    return new Response('', { headers: h });
  }
  if (url.includes('/v1/test/getcrumb')) return new Response(crumb, { status: 200 });
  return null;
}

describe('fetchBatchYahooFinance 401 recovery', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('re-handshakes and retries once when the quote call answers 401', async () => {
    let crumb = 'old-crumb';
    let quoteCalls = 0;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const hs = handshakeResponse(url, crumb);
      if (hs) {
        if (url.includes('getcrumb')) crumb = 'fresh-crumb';
        return hs;
      }
      quoteCalls++;
      if (!url.includes('crumb=fresh-crumb')) return new Response('', { status: 401 });
      return new Response(JSON.stringify({ quoteResponse: { result: [
        { symbol: 'TCS.NS', regularMarketPrice: 4000, regularMarketPreviousClose: 3990 },
      ] } }), { status: 200 });
    }));

    const out = await fetchBatchYahooFinance(['TCS']);
    expect(out.get('TCS')?.price).toBe(4000);
    expect(quoteCalls).toBe(2);
  });

  it('gives up after one retry (no loop) when Yahoo keeps answering 401', async () => {
    let quoteCalls = 0;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const hs = handshakeResponse(url, 'c');
      if (hs) return hs;
      quoteCalls++;
      return new Response('', { status: 401 });
    }));

    const out = await fetchBatchYahooFinance(['TCS']);
    expect(out.size).toBe(0);
    expect(quoteCalls).toBe(2);
  });
});
