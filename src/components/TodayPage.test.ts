import { describe, expect, it } from 'vitest';
import { squarify } from './charts/market';
import { marketLine, parseVolume, withLatestClose } from './TodayPage';

describe('parseVolume', () => {
  it.each([['33.4M', 33.4e6], ['7,46,623', 746623], ['2.5 Cr', 2.5e7], ['12L', 12e5], [1200, 1200]])('%s', (raw, n) => expect(parseVolume(raw)).toBeCloseTo(n, 3));
  it('gives null for a missing or unreadable volume, never zero', () => {
    for (const v of [null, undefined, '', '-', 'n/a', NaN]) expect(parseVolume(v)).toBeNull();
  });
});

describe('withLatestClose', () => {
  const at = (day: string) => Date.parse(`${day}T04:00:00Z`) / 1000;
  const rows = [{ time: at('2026-12-22'), close: 25600 }, { time: at('2026-12-23'), close: 25526 }];
  it('adds the stored close when the history ends a session early', () => {
    const out = withLatestClose(rows, '2026-12-24', 25280.4);
    expect(out).toHaveLength(3);
    expect(out[2]).toEqual({ time: at('2026-12-24'), close: 25280.4 });
  });
  it('changes nothing when the history already has that session, or there is no close to add', () => {
    expect(withLatestClose(rows, '2026-12-23', 1)).toBe(rows);
    expect(withLatestClose(rows, '2026-12-24', null)).toBe(rows);
    expect(withLatestClose([], '2026-12-24', 1)).toEqual([]);
  });
});

describe('squarify', () => {
  const items = [500, 300, 120, 60, 20].map(value => ({ value }));
  const tiles = squarify(items, { x: 0, y: 0, w: 800, h: 300 });
  it('gives every tile its share of the area', () => {
    expect(tiles).toHaveLength(items.length);
    for (const t of tiles) expect(t.w * t.h).toBeCloseTo((t.value / 1000) * 800 * 300, 3);
  });
  it('keeps every tile inside the box', () => {
    for (const t of tiles) {
      expect(t.x + t.w).toBeLessThanOrEqual(800.001);
      expect(t.y + t.h).toBeLessThanOrEqual(300.001);
    }
  });
});

// 2026-12-25 was an NSE holiday, and the page said "The market is open" from 09:15 because it only knew weekdays.
describe('marketLine', () => {
  const xmasNoon = new Date('2026-12-25T07:00:00Z');
  it('believes the exchange over the weekday clock', () => {
    expect(marketLine(false, '2026-12-24', xmasNoon)).toBe('Close of Thursday, 24 December.');
    expect(marketLine(false, null, xmasNoon)).toBe('The market is closed.');
    expect(marketLine(true, '2026-12-24', new Date('2026-12-26T07:00:00Z'))).toMatch(/^The market is open/);
  });
  it('uses the clock until the exchange status arrives', () => {
    expect(marketLine(undefined, '2026-12-23', new Date('2026-12-24T07:00:00Z'))).toMatch(/^The market is open/);
    expect(marketLine(undefined, '2026-12-24', new Date('2026-12-26T07:00:00Z'))).toMatch(/^Close of/);
  });
});
