import { describe, it, expect, vi } from 'vitest';

const { mockWebSocketServer } = vi.hoisted(() => ({
  mockWebSocketServer: vi.fn(function () { return { on: vi.fn(), close: vi.fn() }; }),
}));

vi.mock('../telegramService', () => ({ telegramService: {} }));
vi.mock('../firebaseAdmin', () => ({ verifyIdToken: vi.fn() }));
vi.mock('ws', () => ({ WebSocketServer: mockWebSocketServer, WebSocket: { OPEN: 1 } }));

const { WebSocketSignalService } = await import('../websocketService');

function accepts(remoteAddress: string, origin?: string): boolean {
  const service = new WebSocketSignalService();
  service.initialize({} as any);
  const opts = (mockWebSocketServer.mock.calls.at(-1) as any)[0];
  service.shutdown();
  return opts.verifyClient({ origin, req: { socket: { remoteAddress } } });
}

describe('/signals upgrade gate', () => {
  it('refuses a peer that is not on this host', () => {
    expect(accepts('192.168.1.20')).toBe(false);
    expect(accepts('192.168.1.20', 'http://localhost:3000')).toBe(false);
  });

  it('refuses a web page from another origin, even on this host', () => {
    expect(accepts('127.0.0.1', 'http://unrelated.example')).toBe(false);
    expect(accepts('127.0.0.1', 'null')).toBe(false);
  });

  it('accepts the local app and local non-browser clients', () => {
    expect(accepts('127.0.0.1', 'http://localhost:3000')).toBe(true);
    expect(accepts('::1', 'http://[::1]:3000')).toBe(true);
    expect(accepts('::ffff:127.0.0.1')).toBe(true);
  });
});

describe('/signals broadcast logging', () => {
  it('does not log one line per market tick, and still logs a signal', () => {
    const service = new WebSocketSignalService();
    service.initialize({} as any);
    const client = { readyState: 1, send: vi.fn() };
    (service as any).clients.add(client);
    (service as any).marketClients.add(client);
    const log = vi.spyOn(console, 'log').mockImplementation(() => {});

    service.broadcastMarketFlow('market_depth', 'RELIANCE', { hcSym: 'x' });
    expect(client.send).toHaveBeenCalledTimes(1);
    expect(log).not.toHaveBeenCalled();

    service.broadcastNewSignal({ type: 'new_signal', symbol: 'INFY', timestamp: '' });
    expect(log).toHaveBeenCalledTimes(1);
    log.mockRestore();
    service.shutdown();
  });
});
