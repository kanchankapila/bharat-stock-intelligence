/**
 * The browser pop-ups. They name the Shortlist (shortlist.ts), the same stocks as the home page, Alpha, Best Picks and Telegram: until
 * 2026-12-31 they read the ranking's own top 30, a second list on every page (AF-20261231-08).
 * Never `source: 'AI'`: that would make websocketService.broadcastNewSignal send Telegram too, and Telegram already carries this list.
 */
import { loadLiveQuotes } from './liveQuotes';
import { fetchEntryBlocks } from './planGuard';
import { fetchShortlist } from './shortlist';
import type { SignalAlert } from './websocketService';

export interface BroadcastTarget {
  broadcastNewSignal: (alert: any) => void;
}

/** The stocks among these not to open a new position in now (planGuard.fetchEntryBlocks). */
const blockedNow = async (symbols: string[]) => fetchEntryBlocks(symbols, await loadLiveQuotes());

/** Sends alerts, best effort, leaving out a Buy in a "do not enter" stock. Returns how many were sent. */
export async function sendAlerts(ws: BroadcastTarget, alerts: SignalAlert[]): Promise<number> {
  const isBuy = (a: SignalAlert) => a.signal?.signalType === 'BUY';
  const blocked = await blockedNow(alerts.filter(isBuy).map((a) => a.symbol));
  return push(ws, alerts.filter((a) => !(isBuy(a) && blocked.has(a.symbol))));
}

function push(ws: BroadcastTarget, alerts: SignalAlert[]): number {
  let sent = 0;
  for (const a of alerts) {
    try {
      ws.broadcastNewSignal(a);
      sent++;
    } catch (e) {
      console.warn(`[UnifiedSignalBroadcast] broadcast failed for ${a.symbol}:`, (e as Error).message);
    }
  }
  return sent;
}

/** The Shortlist as one message, for a page that opens. */
export async function fetchPicksSnapshot(): Promise<SignalAlert | null> {
  const { session, places } = await fetchShortlist();
  if (!session || !places.length) return null;
  return {
    type: 'picks_snapshot', symbol: '', timestamp: new Date().toISOString(), source: 'SHORTLIST', day: session,
    picks: places.map((p) => ({ symbol: p.symbol, classification: null, entry: p.entryLow, target: p.target, stop: p.stop })),
  };
}

// A retried ranker job must not announce the same stocks twice. One process owns the WebSocket server, so memory is enough.
let announced = new Set<string>();
export function resetBroadcastDedupForTests(): void { announced = new Set(); }

/** Announces the stocks that joined the Shortlist tonight. Never throws: the ranking is already stored when this runs. */
export async function broadcastShortlistJoins(ws: BroadcastTarget): Promise<number> {
  const list = await fetchShortlist().catch((e) => {
    console.warn('[UnifiedSignalBroadcast] Shortlist unavailable:', (e as Error).message);
    return null;
  });
  if (!list?.upToDate) return 0;
  const fresh = list.places.filter((p) => p.isNew && !announced.has(`${list.session} ${p.symbol}`));
  for (const p of fresh) announced.add(`${list.session} ${p.symbol}`);
  const now = new Date().toISOString();
  return push(ws, fresh.map((p) => ({
    type: 'new_signal', symbol: p.symbol, timestamp: now, source: 'SHORTLIST', generatedAt: now,
    signal: {
      signalType: 'BUY', entryPrice: p.entryLow, targetPrice: p.target, stopLoss: p.stop,
      confidence: Math.round(p.score ?? 0), reasoning: p.reason ?? '',
    },
  })));
}
