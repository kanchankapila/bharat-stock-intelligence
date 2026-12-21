/**
 * Optional bridge that forwards parsed HeatCharting SSE events from
 * `heatcharting_client.py --stream` to connected `/signals` WebSocket clients.
 *
 * Only active when `HEATCHARTING_COOKIE` is configured in the environment.
 */
import { spawn, type ChildProcess } from 'child_process';
import type { Request, Response } from 'express';
import path from 'path';
import { wsSignalService } from './websocketService';
import { readHeatChartingCookie } from './heatchartingAuth';
import { isMarketOpen } from './marketStatusService';
import { isAuthorizedInternalOrUser, isLoopbackRequest, makeRateLimiter } from './internalAuth';
import { recordDepth, recordTrade, flushOrderflowMinutes } from './orderflowMinutes';

const getNormalizedCookie = () => readHeatChartingCookie();
const rateLimited = makeRateLimiter({ windowMs: 60_000, max: 30 });

// Same gate as /mcapi (AF-20261204-05). The limiter guards the owner's paid session against remote
// callers only: every local tab shares the loopback address, and one Live Orderflow tab alone polls
// several times a minute (it returned 429 to the app itself on 2026-12-04).
async function refused(req: Request, res: Response, spendsSession = true): Promise<boolean> {
  if (!(await isAuthorizedInternalOrUser(req))) {
    res.status(401).json({ error: 'Unauthorized' });
    return true;
  }
  if (spendsSession && !isLoopbackRequest(req) && rateLimited(req)) {
    res.status(429).json({ error: 'Too many requests' });
    return true;
  }
  return false;
}

export async function handleHeatChartingNifty50(req: Request, res: Response): Promise<void> {
  if (await refused(req, res)) return;
  const cookie = getNormalizedCookie();
  if (!cookie) {
    res.status(503).json({ configured: false, error: 'HEATCHARTING_COOKIE is not configured in .env' });
    return;
  }
  try {
    const resp = await fetch('https://heatcharting.com/app/in/nifty50', {
      headers: { Cookie: cookie, Referer: 'https://heatcharting.com/chart/IN:NSE_EQ:1333' },
    });
    if (!resp.ok) {
      res.status(resp.status).json({ configured: true, error: `HeatCharting returned HTTP ${resp.status}` });
      return;
    }
    const data = await resp.json() as { symbols?: unknown[] };
    res.json({ configured: true, symbols: Array.isArray(data.symbols) ? data.symbols : [] });
  } catch (err: any) {
    res.status(502).json({ configured: true, error: err?.message || 'Failed to reach HeatCharting' });
  }
}

export async function handleHeatChartingHistory(req: Request, res: Response): Promise<void> {
  if (await refused(req, res)) return;
  const cookie = getNormalizedCookie();
  if (!cookie) {
    res.status(503).json({ configured: false, error: 'HEATCHARTING_COOKIE is not configured in .env' });
    return;
  }
  const sym = typeof req.query.sym === 'string' && req.query.sym.trim() ? req.query.sym.trim() : 'IN:NSE_EQ:1333';
  const ms = typeof req.query.ms === 'string' && /^\d+$/.test(req.query.ms) ? req.query.ms : '300000';
  const want = typeof req.query.want === 'string' && /^\d+$/.test(req.query.want) ? req.query.want : '120';
  try {
    const qs = new URLSearchParams({ sym, ms, want }).toString();
    const resp = await fetch(`https://heatcharting.com/app/in/history?${qs}`, {
      headers: { Cookie: cookie, Referer: `https://heatcharting.com/chart/${encodeURIComponent(sym)}` },
    });
    if (!resp.ok) {
      res.status(resp.status).json({ error: `HeatCharting returned HTTP ${resp.status}` });
      return;
    }
    const raw = await resp.json() as { provider?: string; bars?: Array<Record<string, any>> };
    const bars = Array.isArray(raw.bars)
      ? raw.bars.map((b) => {
          const v = typeof b.v === 'number' ? b.v : null;
          const bv = typeof b.bv === 'number' ? b.bv : null;
          return {
            t: b.t,
            o: b.o,
            h: b.h,
            l: b.l,
            c: b.c,
            v,
            bv,
            sell_volume: v !== null && bv !== null ? Math.max(0, v - bv) : null,
            orderflow_delta: v !== null && bv !== null ? 2 * bv - v : null,
            oi: b.oi ?? null,
          };
        })
      : [];
    res.json({ sym, provider: raw.provider ?? null, bars });
  } catch (err: any) {
    res.status(502).json({ error: err?.message || 'Failed to reach HeatCharting' });
  }
}

export interface HeatChartingStreamEvent {
  k?: string;
  cid?: number;
  status?: {
    connected?: boolean;
    provider?: string;
    liveProvider?: string;
    feed?: string;
    upstox?: { connected?: boolean; lastMinute?: number };
  };
  hc_sym?: string;
  s?: string;
  symbol?: string;
  best_bid?: number | null;
  best_ask?: number | null;
  mid_price?: number | null;
  spread_bps?: number | null;
  top5_imbalance?: number | null;
  total_imbalance?: number | null;
  bid_levels?: number;
  ask_levels?: number;
  ltp?: number | null;
  price?: number | null;
  qty?: number | null;
  side?: string | null;
}

const bridgeState: {
  running: boolean;
  lastHelloAt: string | null;
  lastEventAt: string | null;
  upstreamStatus: HeatChartingStreamEvent['status'] | null;
  recentEvents: Array<{
    type: 'market_depth' | 'market_quote' | 'market_trade';
    symbol: string;
    price?: number;
    marketFlow: Record<string, unknown>;
    timestamp: string;
  }>;
} = {
  running: false,
  lastHelloAt: null,
  lastEventAt: null,
  upstreamStatus: null,
  recentEvents: [],
};

// Recent events are the paid feed's data: same gate as the other routes (AF-20261204-05).
export async function handleHeatChartingStatus(req: Request, res: Response): Promise<void> {
  if (await refused(req, res, false)) return;
  res.json({
    configured: Boolean(getNormalizedCookie()),
    ...bridgeState,
  });
}

// The NSE symbol, or null: HeatCharting's numeric security id is never served as a symbol.
export function extractSymbol(hcSym: string, symbolMap?: Record<string, string>): string | null {
  return symbolMap?.[hcSym] ?? null;
}

export function forwardHeatChartingEvent(
  ev: HeatChartingStreamEvent,
  symbolMap?: Record<string, string>,
): boolean {
  if (ev.k === 'hello') {
    bridgeState.lastHelloAt = new Date().toISOString();
    bridgeState.upstreamStatus = ev.status ?? null;
    return false;
  }

  const hcSym = ev.hc_sym || ev.s;
  if (!hcSym) return false;
  const symbol = ev.symbol || extractSymbol(hcSym, symbolMap);
  if (!symbol) return false;

  const recordEvent = (
    type: 'market_depth' | 'market_quote' | 'market_trade',
    marketFlow: Record<string, unknown>,
    price?: number,
  ) => {
    const timestamp = new Date().toISOString();
    bridgeState.lastEventAt = timestamp;
    bridgeState.recentEvents = [
      { type, symbol, price, marketFlow, timestamp },
      ...bridgeState.recentEvents,
    ].slice(0, 40);
  };

  if (ev.k === 'd' || ev.k === 'd5') {
    const flow = {
      hcSym,
      bestBid: ev.best_bid ?? null,
      bestAsk: ev.best_ask ?? null,
      midPrice: ev.mid_price ?? null,
      spreadBps: ev.spread_bps ?? null,
      top5Imbalance: ev.top5_imbalance ?? null,
      totalImbalance: ev.total_imbalance ?? null,
      bidLevels: ev.bid_levels,
      askLevels: ev.ask_levels,
    };
    recordDepth(symbol, flow);
    recordEvent('market_depth', flow, ev.mid_price ?? undefined);
    wsSignalService.broadcastMarketFlow('market_depth', symbol, flow, ev.mid_price ?? undefined);
    return true;
  }

  if (ev.k === 'q') {
    const flow = { hcSym };
    recordEvent('market_quote', flow, ev.ltp ?? undefined);
    wsSignalService.broadcastMarketFlow('market_quote', symbol, flow, ev.ltp ?? undefined);
    return true;
  }

  if (ev.k === 't') {
    const inferred = recordTrade(symbol, ev.price, ev.qty);
    const flow = { hcSym, qty: ev.qty ?? null, side: ev.side ?? inferred, sideInferred: !ev.side && inferred !== null };
    recordEvent('market_trade', flow, ev.price ?? undefined);
    wsSignalService.broadcastMarketFlow('market_trade', symbol, flow, ev.price ?? undefined);
    return true;
  }

  return false;
}

export function startHeatChartingBridge(
  options: {
    symbols?: string[];
    nifty50?: boolean;
    exchange?: 'NSE_EQ' | 'BSE_EQ';
    durationSec?: number;
    pythonBin?: string;
  } = {},
): void {
  if (!readHeatChartingCookie()) return;
  stopping = false;
  // The stream runs only while the market is open (holiday-aware), checked once a minute.
  const sync = async () => {
    void flushOrderflowMinutes();
    marketOpen = await isMarketOpen();
    if (stopping) return;
    if (marketOpen) {
      if (!current && !respawnTimer) spawnStream(options);
    } else {
      endStream();
    }
  };
  if (watchTimer) clearInterval(watchTimer);
  watchTimer = setInterval(() => void sync(), 60_000);
  void sync();
}

let current: ChildProcess | null = null;
let stopping = false;
let marketOpen = false;
let watchTimer: ReturnType<typeof setInterval> | null = null;
let respawnTimer: ReturnType<typeof setTimeout> | null = null;
let failures = 0;

function endStream(): void {
  if (respawnTimer) clearTimeout(respawnTimer);
  respawnTimer = null;
  failures = 0;
  if (current && !current.killed) current.kill();
}

/** Kill the stream and do not respawn it (server shutdown). */
export function stopHeatChartingBridge(): void {
  stopping = true;
  if (watchTimer) clearInterval(watchTimer);
  watchTimer = null;
  endStream();
  void flushOrderflowMinutes(Infinity);
}

function spawnStream(options: Parameters<typeof startHeatChartingBridge>[0] = {}): ChildProcess {
  const pythonBin = options.pythonBin || path.resolve(process.cwd(), 'backend-python', 'venv', 'Scripts', 'python.exe');
  const script = path.resolve(process.cwd(), 'src', 'server', 'heatcharting_client.py');
  const args = [
    script,
    '--stream',
    ...(options.nifty50 ? ['--nifty50'] : ['--exchange', options.exchange ?? 'NSE_EQ', '--symbols', ...(options.symbols ?? ['HDFCBANK'])]),
    ...(options.durationSec ? ['--duration', String(options.durationSec)] : []),
  ];

  const child = spawn(pythonBin, args, { stdio: ['ignore', 'pipe', 'pipe'] });
  bridgeState.running = true;
  child.on('exit', () => {
    bridgeState.running = false;
  });
  let buffer = '';
  child.stdout?.on('data', (chunk: Buffer) => {
    buffer += chunk.toString('utf-8');
    let idx: number;
    while ((idx = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, idx).trim();
      buffer = buffer.slice(idx + 1);
      if (!line) continue;
      try {
        forwardHeatChartingEvent(JSON.parse(line) as HeatChartingStreamEvent);
        failures = 0;
      } catch {
        // ignore non-JSON log lines
      }
    }
  });
  child.stderr?.on('data', (chunk: Buffer) => {
    const msg = chunk.toString('utf-8').trim();
    if (msg) console.warn(`[HeatChartingBridge] ${msg}`);
  });
  // The stream exiting (crash, kill from outside) used to leave the feed dead until the next server
  // restart with no signal. Respawn with a growing delay; a stop for shutdown ends it for good.
  child.on('exit', (code, signal) => {
    if (current === child) current = null;
    if (stopping || !marketOpen) return;
    failures += 1;
    const delay = Math.min(30_000 * 2 ** (failures - 1), 300_000);
    console.warn(`[HeatChartingBridge] stream exited (code ${code}, signal ${signal}); respawning in ${delay / 1000}s`);
    respawnTimer = setTimeout(() => {
      respawnTimer = null;
      if (!stopping) spawnStream(options);
    }, delay);
  });
  current = child;
  console.log(`[HeatChartingBridge] Started ${options.nifty50 ? 'Nifty 50' : (options.symbols ?? []).join(',')} SSE bridge`);
  return child;
}
