import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, it, expect, beforeEach, afterAll, vi } from 'vitest';

const { fetchShortlist } = vi.hoisted(() => ({ fetchShortlist: vi.fn() }));
vi.mock('../liveQuotes', () => ({ loadLiveQuotes: async () => ({ quotes: new Map(), asOf: null, marketOpen: false }) }));
vi.mock('../shortlist', () => ({ fetchShortlist }));

const { dbRun } = await import('../dbAsync');
const { broadcastShortlistJoins, fetchPicksSnapshot, sendAlerts, resetBroadcastDedupForTests } = await import('../unifiedSignalBroadcast');

const cleanup = () => dbRun(`DELETE FROM nse_corporate_announcements WHERE symbol = 'ZZWSBROADCAST1'`);
const place = (symbol: string, isNew: boolean) => ({ symbol, isNew, entryLow: isNew ? 100 : null, target: 110, stop: 95, score: 87.6, reason: 'r' });
const list = (over = {}) => ({ session: '2026-12-31', rankedFor: '2026-12-31', upToDate: true, record: null, places: [place('AAA', true), place('BBB', false)], ...over });

/** Makes a stock "do not enter": it announced a bonus today. */
async function announceBonus(symbol: string) {
  await dbRun(
    `INSERT INTO nse_corporate_announcements (seq_id, symbol, category, summary, announced_at, disseminated_at)
     VALUES (?, ?, 'Bonus', 'x', now(), now())`, [`bonus-${symbol}`, symbol]);
}

beforeEach(async () => {
  await cleanup();
  resetBroadcastDedupForTests();
  fetchShortlist.mockReset().mockResolvedValue(list());
});
afterAll(cleanup);

describe('sendAlerts', () => {
  const alert = (symbol: string, signalType: string) => ({
    type: 'new_signal' as const, symbol, timestamp: 't', source: 'technical_scan',
    signal: { signalType, entryPrice: 100, targetPrice: 110, stopLoss: 95, confidence: 70, reasoning: '' },
  });

  it('drops a Buy in a "do not enter" stock and still sends a Sell in it (AF-20261231-02)', async () => {
    await announceBonus('ZZWSBROADCAST1');
    const got: string[] = [];
    const sent = await sendAlerts(
      { broadcastNewSignal: (a) => got.push(`${a.symbol} ${a.signal.signalType}`) },
      [alert('ZZWSBROADCAST1', 'BUY'), alert('ZZWSBROADCAST1', 'SELL'), alert('ZZWSBROADCAST2', 'BUY')],
    );
    expect(got).toEqual(['ZZWSBROADCAST1 SELL', 'ZZWSBROADCAST2 BUY']);
    expect(sent).toBe(2);
  });

  it('is the only way the AI and technical-scan senders reach the pop-up', () => {
    for (const f of ['queues.ts', 'technicalSignalsService.ts']) {
      const src = readFileSync(join(__dirname, '..', f), 'utf8');
      expect(src.includes('broadcastNewSignal('), f).toBe(false);
      expect(src.includes('await sendAlerts(wsSignalService'), f).toBe(true);
    }
  });
});

describe('the pop-ups name the Shortlist and nothing else (AF-20261231-08)', () => {
  const run = async () => { const got: any[] = []; const sent = await broadcastShortlistJoins({ broadcastNewSignal: (a) => got.push(a) }); return { got, sent }; };

  it('a page that opens gets every stock on the list', async () => {
    expect(await fetchPicksSnapshot()).toMatchObject({ type: 'picks_snapshot', day: '2026-12-31', picks: [{ symbol: 'AAA' }, { symbol: 'BBB', entry: null }] });
    fetchShortlist.mockResolvedValue(list({ places: [] }));
    expect(await fetchPicksSnapshot()).toBeNull();
  });

  it('announces only the stocks that joined, once, and never as an AI alert', async () => {
    const { got, sent } = await run();
    expect(sent).toBe(1);
    expect(got[0]).toMatchObject({ symbol: 'AAA', source: 'SHORTLIST', signal: { signalType: 'BUY', entryPrice: 100, stopLoss: 95, confidence: 88 } });
    expect((await run()).sent).toBe(0);
    fetchShortlist.mockResolvedValue(list({ session: '2027-01-01' }));
    expect((await run()).sent).toBe(1);
  });

  it('announces nothing from an old list, and never fails the ranker job', async () => {
    fetchShortlist.mockResolvedValue(list({ upToDate: false }));
    expect((await run()).sent).toBe(0);
    fetchShortlist.mockRejectedValue(new Error('db'));
    expect((await run()).sent).toBe(0);
    fetchShortlist.mockResolvedValue(list());
    expect(await broadcastShortlistJoins({ broadcastNewSignal: () => { throw new Error('closed'); } })).toBe(0);
  });
});
