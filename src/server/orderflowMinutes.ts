/**
 * One-minute order-flow summaries from the HeatCharting stream, in `orderflow_minute` (AF-20261221-07).
 * Buy/sell is a quote-rule estimate. Its one reader is the frozen test in
 * docs/audits/2026-12-21-orderflow-confirmation-preregistration.md.
 */
import { dbRun } from './dbAsync';

export type Aggressor = 'buy' | 'sell' | null;

export interface DepthSnapshot {
  bestBid?: number | null;
  bestAsk?: number | null;
  spreadBps?: number | null;
  top5Imbalance?: number | null;
  bidLevels?: number;
}

const BOOK_MAX_AGE_MS = 5_000;
const MINUTE_MS = 60_000;
const RETENTION_DAYS = 730; // the split cannot be refetched, so this is the only copy

interface Minute {
  symbol: string;
  minute: number;
  tradeFrames: number;
  buyQty: number;
  sellQty: number;
  unknownQty: number;
  lastPrice: number | null;
  depthFrames: number;
  spreadSum: number;
  imbalanceSum: number;
  closeImbalance: number | null;
  depthLevels: number | null;
  firstAt: number;
  lastAt: number;
}

const books = new Map<string, DepthSnapshot & { at: number }>();
let pending = new Map<string, Minute>();
let prunedOn = '';

export function resetOrderflowForTests(): void {
  books.clear();
  pending = new Map();
  prunedOn = '';
}

export function classifyAggressor(price: number, book?: Pick<DepthSnapshot, 'bestBid' | 'bestAsk'>): Aggressor {
  if (!book?.bestBid || !book.bestAsk) return null;
  const mid = (book.bestBid + book.bestAsk) / 2;
  return price > mid ? 'buy' : price < mid ? 'sell' : null;
}

function bucket(symbol: string, now: number): Minute {
  const minute = now - (now % MINUTE_MS);
  const key = `${symbol}|${minute}`;
  let m = pending.get(key);
  if (!m) {
    m = {
      symbol, minute, tradeFrames: 0, buyQty: 0, sellQty: 0, unknownQty: 0, lastPrice: null,
      depthFrames: 0, spreadSum: 0, imbalanceSum: 0, closeImbalance: null, depthLevels: null,
      firstAt: now, lastAt: now,
    };
    pending.set(key, m);
  }
  m.lastAt = Math.max(m.lastAt, now);
  return m;
}

export function recordDepth(symbol: string, depth: DepthSnapshot, now = Date.now()): void {
  books.set(symbol, { ...depth, at: now });
  const { spreadBps, top5Imbalance, bidLevels } = depth;
  if (!Number.isFinite(spreadBps) || !Number.isFinite(top5Imbalance)) return;
  const m = bucket(symbol, now);
  m.depthFrames += 1;
  m.spreadSum += spreadBps as number;
  m.imbalanceSum += top5Imbalance as number;
  m.closeImbalance = top5Imbalance as number;
  if (bidLevels) m.depthLevels = Math.max(m.depthLevels ?? 0, bidLevels);
}

/** Each stream frame carries the volume traded since the previous one and its last price. */
export function recordTrade(symbol: string, price: number | null | undefined, qty: number | null | undefined, now = Date.now()): Aggressor {
  const book = books.get(symbol);
  const priced = typeof price === 'number' && price > 0;
  const side = priced && book && now - book.at <= BOOK_MAX_AGE_MS ? classifyAggressor(price, book) : null;
  const m = bucket(symbol, now);
  const size = typeof qty === 'number' && qty > 0 ? qty : 0;
  m.tradeFrames += 1;
  if (side === 'buy') m.buyQty += size;
  else if (side === 'sell') m.sellQty += size;
  else m.unknownQty += size;
  if (priced) m.lastPrice = price;
  return side;
}

// A restart mid-minute writes the same key twice: quantities add, means re-weight, the later half closes.
const UPSERT = `
  INSERT INTO orderflow_minute AS o (symbol, minute, trade_frames, buy_qty, sell_qty, unknown_qty, last_price,
    depth_frames, spread_bps, top5_imbalance, close_imbalance, depth_levels, first_at, last_at)
  VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  ON CONFLICT (source, symbol, minute) DO UPDATE SET
    trade_frames = o.trade_frames + excluded.trade_frames,
    buy_qty = o.buy_qty + excluded.buy_qty,
    sell_qty = o.sell_qty + excluded.sell_qty,
    unknown_qty = o.unknown_qty + excluded.unknown_qty,
    last_price = CASE WHEN excluded.last_at >= o.last_at THEN COALESCE(excluded.last_price, o.last_price)
                      ELSE COALESCE(o.last_price, excluded.last_price) END,
    depth_frames = o.depth_frames + excluded.depth_frames,
    spread_bps = (COALESCE(o.spread_bps * o.depth_frames, 0) + COALESCE(excluded.spread_bps * excluded.depth_frames, 0))
                 / NULLIF(o.depth_frames + excluded.depth_frames, 0),
    top5_imbalance = (COALESCE(o.top5_imbalance * o.depth_frames, 0) + COALESCE(excluded.top5_imbalance * excluded.depth_frames, 0))
                     / NULLIF(o.depth_frames + excluded.depth_frames, 0),
    close_imbalance = CASE WHEN excluded.last_at >= o.last_at THEN COALESCE(excluded.close_imbalance, o.close_imbalance)
                           ELSE COALESCE(o.close_imbalance, excluded.close_imbalance) END,
    depth_levels = GREATEST(o.depth_levels, excluded.depth_levels),
    first_at = LEAST(o.first_at, excluded.first_at),
    last_at = GREATEST(o.last_at, excluded.last_at)`;

export async function flushOrderflowMinutes(now = Date.now()): Promise<void> {
  const done = [...pending].filter(([, m]) => m.minute + MINUTE_MS <= now);
  if (!done.length) return;
  for (const [key] of done) pending.delete(key);
  const iso = (t: number) => new Date(t).toISOString();
  for (const [key, m] of done) {
    try {
      await dbRun(UPSERT, [
        m.symbol, iso(m.minute), m.tradeFrames, m.buyQty, m.sellQty, m.unknownQty, m.lastPrice,
        m.depthFrames,
        m.depthFrames ? m.spreadSum / m.depthFrames : null,
        m.depthFrames ? m.imbalanceSum / m.depthFrames : null,
        m.closeImbalance, m.depthLevels, iso(m.firstAt), iso(m.lastAt),
      ]);
    } catch (e) {
      if (!pending.has(key)) pending.set(key, m);
      console.warn(`[OrderflowMinutes] write failed for ${m.symbol}, kept for the next flush:`, (e as Error).message);
    }
  }
  const today = new Date().toISOString().slice(0, 10);
  if (today !== prunedOn) {
    prunedOn = today;
    await dbRun(`DELETE FROM orderflow_minute WHERE minute < now() - interval '${RETENTION_DAYS} days'`)
      .catch((e: Error) => console.warn('[OrderflowMinutes] prune failed:', e.message));
  }
}
