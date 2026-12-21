import { describe, it, expect, vi, afterEach } from 'vitest';
import { createServer, type Server } from 'http';
import { WebSocket } from 'ws';

vi.mock('../telegramService', () => ({ telegramService: {} }));
vi.mock('../firebaseAdmin', () => ({ verifyIdToken: vi.fn() }));

const { WebSocketSignalService } = await import('../websocketService');

let server: Server;
let service: InstanceType<typeof WebSocketSignalService>;
const sockets: WebSocket[] = [];

async function start(): Promise<void> {
  server = createServer();
  service = new WebSocketSignalService();
  service.initialize(server);
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', () => r()));
}

async function connect(): Promise<{ ws: WebSocket; got: any[] }> {
  const ws = new WebSocket(`ws://127.0.0.1:${(server.address() as any).port}/signals`);
  const got: any[] = [];
  ws.on('message', (d) => got.push(JSON.parse(d.toString())));
  sockets.push(ws);
  await new Promise<void>((r, j) => { ws.once('open', () => r()); ws.once('error', j); });
  return { ws, got };
}

const settle = () => new Promise((r) => setTimeout(r, 60));

afterEach(async () => {
  sockets.splice(0).forEach((s) => s.terminate());
  service.shutdown();
  await new Promise<void>((r) => server.close(() => r()));
});

describe('/signals topics', () => {
  it('sends market ticks only to sockets that asked for them, and signals to everyone', async () => {
    await start();
    const alertsOnly = await connect();
    const flow = await connect();
    flow.ws.send(JSON.stringify({ type: 'subscribe', topics: ['market'] }));
    await settle();

    service.broadcastMarketFlow('market_depth', 'RELIANCE', { hcSym: 'x' });
    service.broadcastNewSignal({ type: 'new_signal', symbol: 'INFY', timestamp: '' });
    await settle();

    expect(alertsOnly.got.map((m) => m.type)).toEqual(['new_signal']);
    expect(flow.got.map((m) => m.type)).toEqual(['subscribed', 'market_depth', 'new_signal']);
  });

  it('replays the latest picks to a socket that connects later', async () => {
    await start();
    service.setSnapshotProvider(async () => ({ type: 'picks_snapshot', symbol: '', timestamp: '', day: '2026-12-21', picks: [] }));
    const late = await connect();
    await settle();
    expect(late.got.map((m) => [m.type, m.day])).toEqual([['picks_snapshot', '2026-12-21']]);
  });

  it('stays connected when the replay query fails', async () => {
    await start();
    service.setSnapshotProvider(async () => { throw new Error('db down'); });
    const late = await connect();
    await settle();
    expect(late.ws.readyState).toBe(WebSocket.OPEN);
    expect(late.got).toEqual([]);
  });
});
