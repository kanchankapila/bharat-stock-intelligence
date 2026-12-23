import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

// Made-up companies, investor and numbers in the field shape getSuperstarPortfolio returns:
// an NSE symbol, a BSE scrip code sent as a number, and a holding under 1% of the portfolio.
const holdings = [
  { company: 1, comp_name: 'Example Retail Ltd', total_quantity: 1000000, holding_percentage: 81.25, year_to_date_return: -12.345678, company_per_stake: 20.5, cmp: 500.5, current_value: 1300.1249, m_cap: 6500.5, symbol: 'EXRETAIL' },
  { company: 2, comp_name: 'Sample Exchange Ltd', total_quantity: 200000, holding_percentage: 18.0, year_to_date_return: 10.5, company_per_stake: 1.25, cmp: 1440.25, current_value: 288.05, m_cap: 23000.5, symbol: 999999 },
  { company: 3, comp_name: 'Placeholder Foods Ltd', total_quantity: 50000, holding_percentage: 0.75, year_to_date_return: -3.5, company_per_stake: 2.1, cmp: 240.1, current_value: 12.005, m_cap: 570.25, symbol: 'PLACEFOOD' },
];

vi.mock('../lib/trpc', () => ({
  trpc: { getSuperstarPortfolio: { useQuery: () => ({ data: holdings, isLoading: false, error: null }) } },
}));

import { PortfolioDetail, SuperstarCard } from './SuperstarPortfolio';

const star = { investor_code: 1, investor_name: 'Example Investor', net_worth: 1234.56, stocks: 9, slug: 'example-investor' };

describe('Superstar page reads the TradeBrains payload it actually receives', () => {
  it('detail view shows company, value in crore, weight and YTD return, and no invented NEW badge', () => {
    const html = renderToStaticMarkup(<PortfolioDetail star={star} quarter="202609" onBack={() => {}} />);
    expect(html).toContain('Example Retail Ltd');
    expect(html).toContain('₹1300.12 Cr');
    expect(html).toContain('81.3%');
    // The vendor year_to_date_return matches no return we can compute, so it is not shown.
    expect(html).not.toContain('-12.35%');
    expect(html).toContain('₹1600.18 Cr');
    expect(html).toContain('BSE 999999');
    expect(html).not.toMatch(/>NEW</);
  });

  it('card shows the stock count and the crore-denominated portfolio value', () => {
    const html = renderToStaticMarkup(<SuperstarCard star={star} selected={false} onClick={() => {}} />);
    expect(html).toMatch(/>9</);
    expect(html).toContain('₹1234.56 Cr');
    expect(html).not.toContain('₹1,234.56');
  });
});
