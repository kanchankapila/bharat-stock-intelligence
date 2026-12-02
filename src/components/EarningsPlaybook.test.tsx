import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { EarningsPlaybook } from './EarningsPlaybook';

const { useQuery } = vi.hoisted(() => ({ useQuery: vi.fn() }));
vi.mock('../lib/trpc', () => ({ trpc: { getEarnings: { useQuery } } }));

const render = (idFields: Record<string, unknown>) => {
  useQuery.mockReturnValue({
    isLoading: false,
    data: {
      calendar: { data: { resultCalendar: [{ ...idFields, companyName: 'BLS E-Services', date: '30 Nov' }] } },
      actualEstimate: { data: { list: [{ ...idFields, metric: 'EPS', actual: '7.77', estimate: '6.66', actualVal: 7.77, estimateVal: 6.66 }] } },
    },
  });
  return renderToStaticMarkup(<EarningsPlaybook />);
};

// AF-20261130-04: Vite serves the page from the working tree while the server still runs the old
// payload, so both shapes have to render.
describe('EarningsPlaybook joins calendar and estimates on the MoneyControl code', () => {
  it.each([
    ['new payload, unmapped stock', { symbol: null, scId: 'BEL' }],
    ['old payload, code in symbol', { symbol: 'BEL' }],
  ])('%s', (_name, idFields) => {
    const html = render(idFields);
    expect(html).toContain('BLS E-Services');
    expect(html).toContain('7.77');
  });
});
