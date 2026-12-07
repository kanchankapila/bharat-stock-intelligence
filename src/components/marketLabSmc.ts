export interface SmcOhlcBar {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface SmcAnnotation {
  kind: 'BOS' | 'CHoCH' | 'FVG' | 'OB';
  direction: 'bullish' | 'bearish';
  time: number;
  price: number;
  zone?: { low: number; high: number };
}

function validBar(bar: SmcOhlcBar): boolean {
  return Number.isFinite(bar.time)
    && Number.isFinite(bar.open)
    && Number.isFinite(bar.high)
    && Number.isFinite(bar.low)
    && Number.isFinite(bar.close)
    && bar.time > 0
    && bar.low > 0
    && bar.high >= bar.low
    && bar.high >= Math.max(bar.open, bar.close)
    && bar.low <= Math.min(bar.open, bar.close);
}

export function normalizeSmcOhlcBars(
  bars: readonly SmcOhlcBar[],
  fromTime = 0,
): SmcOhlcBar[] {
  return Array.from(
    new Map(bars.filter(bar => validBar(bar) && bar.time >= fromTime).map(bar => [bar.time, bar])).values(),
  ).sort((a, b) => a.time - b.time);
}

function lastOppositeCandle(
  bars: readonly SmcOhlcBar[],
  index: number,
  direction: SmcAnnotation['direction'],
): SmcOhlcBar | null {
  const bullishBreak = direction === 'bullish';
  for (let cursor = index - 1; cursor >= Math.max(0, index - 20); cursor -= 1) {
    const bar = bars[cursor];
    if (bullishBreak ? bar.close < bar.open : bar.close > bar.open) return bar;
  }
  return null;
}

export function deriveSmcAnnotations(bars: readonly SmcOhlcBar[]): SmcAnnotation[] {
  const ordered = normalizeSmcOhlcBars(bars);
  const annotations: SmcAnnotation[] = [];
  const swingHighs = new Map<number, { price: number; broken: boolean }>();
  const swingLows = new Map<number, { price: number; broken: boolean }>();

  for (let index = 2; index < ordered.length - 2; index += 1) {
    const pivot = ordered[index];
    const surrounding = [ordered[index - 2], ordered[index - 1], ordered[index + 1], ordered[index + 2]];
    if (surrounding.every(bar => pivot.high > bar.high)) {
      swingHighs.set(index + 2, { price: pivot.high, broken: false });
    }
    if (surrounding.every(bar => pivot.low < bar.low)) {
      swingLows.set(index + 2, { price: pivot.low, broken: false });
    }
  }

  let latestHigh: { price: number; broken: boolean } | null = null;
  let latestLow: { price: number; broken: boolean } | null = null;
  let trend: SmcAnnotation['direction'] | null = null;

  for (let index = 0; index < ordered.length; index += 1) {
    const bar = ordered[index];
    latestHigh = swingHighs.get(index) ?? latestHigh;
    latestLow = swingLows.get(index) ?? latestLow;

    if (index >= 2) {
      const twoBack = ordered[index - 2];
      if (bar.low > twoBack.high) {
        annotations.push({
          kind: 'FVG',
          direction: 'bullish',
          time: bar.time,
          price: bar.low,
          zone: { low: twoBack.high, high: bar.low },
        });
      } else if (bar.high < twoBack.low) {
        annotations.push({
          kind: 'FVG',
          direction: 'bearish',
          time: bar.time,
          price: bar.high,
          zone: { low: bar.high, high: twoBack.low },
        });
      }
    }

    const breaksHigh = latestHigh != null && !latestHigh.broken && bar.close > latestHigh.price;
    const breaksLow = latestLow != null && !latestLow.broken && bar.close < latestLow.price;
    if (breaksHigh && latestHigh) {
      const direction = 'bullish';
      annotations.push({
        kind: trend === 'bearish' ? 'CHoCH' : 'BOS',
        direction,
        time: bar.time,
        price: bar.close,
      });
      const block = lastOppositeCandle(ordered, index, direction);
      if (block) {
        annotations.push({
          kind: 'OB',
          direction,
          time: block.time,
          price: (block.high + block.low) / 2,
          zone: { low: block.low, high: block.high },
        });
      }
      latestHigh.broken = true;
      trend = direction;
    } else if (breaksLow && latestLow) {
      const direction = 'bearish';
      annotations.push({
        kind: trend === 'bullish' ? 'CHoCH' : 'BOS',
        direction,
        time: bar.time,
        price: bar.close,
      });
      const block = lastOppositeCandle(ordered, index, direction);
      if (block) {
        annotations.push({
          kind: 'OB',
          direction,
          time: block.time,
          price: (block.high + block.low) / 2,
          zone: { low: block.low, high: block.high },
        });
      }
      latestLow.broken = true;
      trend = direction;
    }
  }

  return annotations.slice(-80);
}
