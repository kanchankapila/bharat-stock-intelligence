import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { ClosedAtHighForwardTest } from './ClosedAtHighForwardTest';

const { useQuery } = vi.hoisted(() => ({ useQuery: vi.fn() }));
vi.mock('../lib/trpc', () => ({ trpc: { getClosedAtHighShadow: { useQuery } } }));

const render = (calendarLatest: string) => {
  useQuery.mockReturnValue({
    isLoading: false, isError: false,
    data: { report: {
      protocol: {}, summary: { primary: { status: 'LOW-DATA', n: 0 }, tier5: {} }, sessions: [],
      live: {
        latest_session: '2026-12-16', calendar_latest: calendarLatest, in_trade_formed: '2026-12-15',
        candidates: [],
        in_trade: [{ symbol: 'QUICKHEAL', gap1_pct: 1.2, status: 'entered', entry_open: 300, last_close: 305, open_to_close_pct: 1.6 }],
      },
    } },
  });
  return renderToStaticMarkup(<ClosedAtHighForwardTest onSelectStock={() => {}} />);
};

// AF-20261217-12: in the evening NSE's file for day D is not loaded yet, so the "in trade" rows were entered at the
// D-1 open and already sold at the D open. The panel must not show them as open without saying so.
describe('ClosedAtHighForwardTest in-trade panel when NSE file lags', () => {
  it('says the trades already exited at the open of the session whose file is missing', () => {
    expect(render('2026-12-17')).toContain('already sold at the 2026-12-17 open');
  });
  it('says nothing when the file is current', () => {
    expect(render('2026-12-16')).not.toContain('already sold');
  });
});

// From 09:15 the open after latest_session has happened, so no heading may call it "next" or the trades "now".
describe('ClosedAtHighForwardTest headings stay true at any hour', () => {
  it('names the session instead of saying next or now', () => {
    const html = render('2026-12-16');
    expect(html).toContain('Eligible for the open after 2026-12-16');
    expect(html).toContain('Latest trades');
    expect(html).toContain('exits at the open after it');
    // The section title "next open to the following open" describes the rule, so it stays.
    expect(html).not.toMatch(/for the next open|at the next open|if the next open|In the trade now/);
  });
});
