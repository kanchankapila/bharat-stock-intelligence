import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../data/lazyStockData', () => ({ useNseStocks: () => null }));

import { activePrimary, AllPages, NAV_GROUPS, PRIMARY_NAV } from './AppShell';

const allIds = NAV_GROUPS.flatMap(g => g.items.map(i => i.id));

describe('site menu', () => {
  it('has six everyday pages, all from the full list', () => {
    expect(PRIMARY_NAV.map(p => p.id)).toEqual([
      'dashboard', 'alpha', 'market-command', 'stock-intelligence-hub', 'portfolio-tracker', 'signal-report-card',
    ]);
    expect(PRIMARY_NAV.every(p => allIds.includes(p.id))).toBe(true);
  });

  it('lists every page under All pages', () => {
    const html = renderToStaticMarkup(<AllPages activeTab="alpha" onNavigate={() => {}} onClose={() => {}} />);
    const nav = html.split('<nav')[1].split('</nav>')[0];
    expect(nav.match(/<button/g)).toHaveLength(allIds.length);
  });

  it('highlights the page itself, then the area it belongs to', () => {
    for (const p of PRIMARY_NAV) expect(activePrimary(p.id)).toBe(p.id);
    expect(activePrimary('signal-review')).toBe('signal-report-card');
    expect(activePrimary('sectors')).toBe('market-command');
    expect(activePrimary('jobs-dashboard')).toBeUndefined();
  });
});
