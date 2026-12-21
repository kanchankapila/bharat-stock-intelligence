import { useState, useEffect, useRef } from 'react';

export interface MarketFlowPayload {
  hcSym: string;
  bestBid?: number | null;
  bestAsk?: number | null;
  midPrice?: number | null;
  spreadBps?: number | null;
  top5Imbalance?: number | null;
  totalImbalance?: number | null;
  bidLevels?: number;
  askLevels?: number;
  qty?: number | null;
  side?: string | null;
  sideInferred?: boolean;
}

export interface SignalAlert {
  type: 'new_signal' | 'price_cross' | 'technical_breakthrough' | 'portfolio_move' | 'market_depth' | 'market_quote' | 'market_trade' | 'picks_snapshot';
  symbol: string;
  timestamp: string;
  price?: number;
  level?: string;
  indicator?: string;
  value?: number;
  source?: string;
  generatedAt?: string;
  marketFlow?: MarketFlowPayload;
  day?: string;
  picks?: { symbol: string }[];
  signal?: {
    signalType: string;
    entryPrice: number | null;
    targetPrice: number | null;
    stopLoss: number | null;
    confidence: number;
    reasoning: string;
  };
}

interface UseWebSocketProps {
  url: string;
  onMessage?: (message: SignalAlert) => void;
  topics?: string[]; // 'market' adds the live ticks; alerts always arrive
}

export function alertText(message: SignalAlert): { title: string; body: string } {
  if (message.type === 'picks_snapshot') {
    const names = (message.picks ?? []).map((p) => p.symbol);
    const rest = names.length - 3;
    return { title: `Top picks ranked ${message.day}`, body: names.slice(0, 3).join(', ') + (rest > 0 ? ` and ${rest} more` : '') };
  }
  const direction = message.signal?.signalType ? `${message.signal.signalType} ` : '';
  return {
    title: `Live Alert: ${message.symbol}`,
    body: message.type === 'new_signal'
      ? `New ${direction}signal (${message.source || 'AI'})`
      : message.level || 'Status update',
  };
}

// Market ticks arrive about 120 a second. They go to onMessage only: as `lastMessage` they re-rendered
// the app shell on every frame and buried real alerts under a toast that never closed.
export function dispatchFrame(
  raw: string,
  setAlert: (message: SignalAlert) => void,
  onMessage?: (message: SignalAlert) => void,
): void {
  try {
    const data: SignalAlert = JSON.parse(raw);
    // Ignore server-side ping frames
    if (['__ping__', 'subscribed'].includes(data.type)) return;
    if (!data.type.startsWith('market_')) setAlert(data);
    onMessage?.(data);
  } catch { /* malformed frame — ignore */ }
}

// Quote and trade frames carry no book fields, so only depth frames may replace a book.
export function applyDepth<T extends { type: SignalAlert['type']; flow?: MarketFlowPayload }>(
  book: Record<string, T>,
  entry: T,
): Record<string, T> {
  const hcSym = entry.flow?.hcSym;
  return entry.type === 'market_depth' && hcSym ? { ...book, [hcSym]: entry } : book;
}

const BASE_DELAY_MS  = 1_000;
const MAX_DELAY_MS   = 30_000;

export function useWebSocket({ url, onMessage, topics }: UseWebSocketProps) {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<SignalAlert | null>(null);

  const wsRef               = useRef<WebSocket | null>(null);
  const reconnectCountRef   = useRef(0);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const destroyedRef        = useRef(false);
  const onMessageRef        = useRef(onMessage);
  onMessageRef.current      = onMessage;

  useEffect(() => {
    destroyedRef.current    = false;
    reconnectCountRef.current = 0;
    connect();

    return () => {
      destroyedRef.current = true;
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      wsRef.current?.close();
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url]);

  const connect = () => {
    if (destroyedRef.current) return;
    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (destroyedRef.current) { ws.close(); return; }
        setIsConnected(true);
        if (topics) ws.send(JSON.stringify({ type: 'subscribe', topics }));
        reconnectCountRef.current = 0;
      };

      ws.onmessage = (event) => dispatchFrame(event.data as string, setLastMessage, onMessageRef.current);

      ws.onclose = () => {
        // A socket closed by cleanup reports late: reconnecting it would leave two live sockets.
        if (wsRef.current !== ws) return;
        setIsConnected(false);
        scheduleReconnect();
      };

      ws.onerror = () => {
        // onerror is always followed by onclose — let onclose handle the reconnect
      };
    } catch {
      scheduleReconnect();
    }
  };

  const scheduleReconnect = () => {
    if (destroyedRef.current) return;
    // Exponential backoff: 1s, 2s, 4s, 8s, 16s, 30s (cap), 30s, 30s, …
    const delay = Math.min(BASE_DELAY_MS * 2 ** reconnectCountRef.current, MAX_DELAY_MS);
    reconnectCountRef.current += 1;
    reconnectTimeoutRef.current = setTimeout(connect, delay);
  };

  const sendMessage = (msg: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
    }
  };

  return { isConnected, lastMessage, sendMessage };
}
