import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../data/lazyStockData', () => ({ useNseStocks: () => null }));

import { NAV_GROUPS, SHORT_NAV_GROUPS, SidebarInner } from './AppShell';

const ids = (groups: typeof NAV_GROUPS) => groups.flatMap(g => g.items.map(i => i.id));

function render(menuMode: 'short' | 'full') {
  const noop = () => {};
  return renderToStaticMarkup(
    <SidebarInner
      collapsed={false} setCollapsed={noop} menuMode={menuMode} setMenuMode={noop} activeTab="alpha" setActiveTab={noop}
      user={null} onLogin={noop} displayIndices={[]} stocks={[]} onSelectStock={noop}
    />,
  );
}
const entries = (html: string) => (html.split('<nav')[1].split('</nav>')[0].match(/<button/g) ?? []).length;

describe('short menu', () => {
  it('holds the six everyday pages, all from the full menu', () => {
    expect(ids(SHORT_NAV_GROUPS)).toEqual([
      'alpha', 'stock-intelligence-hub', 'market-command', 'portfolio-tracker', 'signal-report-card', 'watchlist',
    ]);
  });

  it('shows only those pages when chosen, and every page in the full menu', () => {
    expect(entries(render('short'))).toBe(6);
    expect(entries(render('full'))).toBe(ids(NAV_GROUPS).length);
  });

  it('offers the way back from either menu', () => {
    for (const mode of ['short', 'full'] as const) {
      expect(render(mode)).toContain('Short menu');
      expect(render(mode)).toContain('Full menu');
    }
  });
});
