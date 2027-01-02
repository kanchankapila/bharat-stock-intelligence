import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { TlSectorMapTab } from './TlSectorMapTab';
import { buildTlSectorMap, toTlRow } from '../../server/tlSectorInsights';

const base = { companies_count: 20, adv_1d: 7, dec_1d: 13, adv_1w: 4, dec_1w: 16, adv_1m: 8, dec_1m: 12, adv_3m: 9, dec_3m: 11, adv_1y: 10, dec_1y: 10 };
const rows = [
  { ...base, level: 'sector', tl_id: 22, name: 'Telecommunications Equipment', chg_1d: -2.39, chg_1w: 3.4, chg_1m: 6, chg_3m: 12, chg_6m: 3, chg_1y: 40, chg_3y: 138, score: 49.2, pe: 50.7, peg: 0.61, profit_yoy: -5 },
  { ...base, level: 'sector', tl_id: 5, name: 'FMCG', chg_1d: 0.4, chg_1w: -1.2, chg_1m: -3, chg_3m: -4, chg_6m: -2, chg_1y: -8, chg_3y: 20, score: 61, pe: 38, peg: 2.1, profit_yoy: 9 },
  { ...base, level: 'industry', tl_id: 37, name: 'Edible Oils', parent_sector: 'FMCG', chg_1d: -8.1, chg_1w: -8.9, chg_1m: -13.7, chg_3m: -5.4, chg_6m: -12.5, chg_1y: -23.5, score: 51, pe: 19 },
  { level: 'index', tl_id: 1887, name: 'Nifty 50', nse_code: 'NIFTY', chg_1d: 0.79, chg_1w: 1, chg_1m: 2, chg_3m: 5, chg_6m: 9, chg_1y: 4, pe: 22, pb: 3.4, price: 25921.8, high_52w: 26500, low_52w: 21000, companies_count: 50, adv_1d: 30, dec_1d: 20 },
].map(toTlRow);

const state: { data?: unknown; isLoading?: boolean; isError?: boolean } = {};
vi.mock('../../lib/trpc', () => ({
  trpc: {
    getTlSectorMap: { useQuery: () => ({ data: state.data, isLoading: !!state.isLoading, isError: !!state.isError, refetch: vi.fn() }) },
    getTlSectorMembers: { useQuery: () => ({ data: undefined, isLoading: false, isError: false, refetch: vi.fn() }) },
  },
}));

const payload = () => ({
  empty: false, snapshotDate: '2026-12-11', previousSnapshotDate: null, dataAsOf: '2026-12-11 10:01:00+00',
  capturedAt: '2026-12-11 12:15:00+00', snapshots: 1, firstSnapshotDate: '2026-12-11', ...buildTlSectorMap(rows, null),
});

describe('TlSectorMapTab', () => {
  it('renders ranked sectors with the as-of line, source and honest history note', () => {
    state.data = payload();
    const html = renderToStaticMarkup(<TlSectorMapTab />);
    expect(html).toContain('Telecommunications Equipment');
    expect(html).toContain('+3.40%');
    expect(html.indexOf('Telecommunications Equipment')).toBeLessThan(html.indexOf('FMCG'));
    expect(html).toContain('Source: Trendlyne sector-industry-analysis');
    expect(html).toContain('data 2026-12-11');
    expect(html).toContain('1 stored snapshot since 2026-12-11');
    expect(html).toContain('nothing here is back-filled');
    expect(html).toContain('Sectors (2)');
    expect(html).toContain('Nifty 50');
    expect(html).toContain('Narrow');
  });
  it('names the stocks behind the day move, an unpriced heavyweight, and a total that does not add up', () => {
    const top = [{ label: 'RELIANCE', name: 'Reliance Industries Ltd.', weightPct: 62, chg: -0.6, points: -0.35 }];
    const show = (movers: unknown) => {
      const p = payload();
      state.data = { ...p, sectors: p.sectors.map((s) => (s.tlId === 5 ? { ...s, movers } : s)) };
      return renderToStaticMarkup(<TlSectorMapTab />);
    };
    const ok = show({ top, unpriced: [], reconciles: true });
    expect(ok).toContain('On the day +0.40%');
    expect(ok).toContain('RELIANCE');
    expect(ok).toContain('-0.35');
    const gap = show({ top, unpriced: [{ name: 'Jio Platforms Ltd.', weightPct: 44.6 }], reconciles: false });
    expect(gap).toContain('RELIANCE');
    expect(gap).toContain('Jio Platforms Ltd. (45% of the sector) has no usable price here');
    const off = show({ top, unpriced: [], reconciles: false });
    expect(off).not.toContain('RELIANCE');
    expect(off).toContain('do not add up to this move');
    expect(show(null)).not.toContain('On the day +0.40%');
  });
  it('keeps loading, failed and empty states distinct', () => {
    state.data = undefined; state.isLoading = true;
    expect(renderToStaticMarkup(<TlSectorMapTab />)).toContain('Loading the Trendlyne sector map');
    state.isLoading = false; state.isError = true;
    expect(renderToStaticMarkup(<TlSectorMapTab />)).not.toContain('Loading the Trendlyne');
    state.isError = false; state.data = { empty: true };
    const html = renderToStaticMarkup(<TlSectorMapTab />);
    expect(html).toContain('No Trendlyne sector snapshot is stored yet');
    expect(html).not.toContain('Sectors (');
  });
});
