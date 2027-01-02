/** "2.71% + 1.89% special": what the company paid in the last 12 months as a share of the price (v_dividend_yield). */
export function dividendText(f: any): string | undefined {
  if (f?.dividend_yield == null) return undefined;
  const p = (v: any) => `${Number(v).toFixed(2)}%`;
  return Number(f.dividend_special) > 0 ? `${p(f.dividend_yield)} + ${p(f.dividend_special)} special` : p(f.dividend_yield);
}

/** Ratios of the stock page, from our stored stock_fundamentals row. */
export function keyMetrics(f: any): Record<string, any> {
  const round = (v: any, k = 1) => (v == null ? undefined : +(Number(v) * k).toFixed(2));
  // Stored units: return on equity is a fraction, debt to equity a percent.
  return { roe: round(f?.return_on_equity, 100), debt_equity: round(f?.debt_to_equity, 0.01), current_ratio: round(f?.current_ratio),
    pe: round(f?.trailing_pe), pb: round(f?.price_to_book), eps: round(f?.eps_ttm), divyield: dividendText(f) };
}

/** Year-on-year growth in percent; stored as fractions. */
export function growthFigures(f: any): Array<{ label: string; value: number }> {
  return ([['Revenue Growth', f?.revenue_growth], ['Earnings Growth', f?.earnings_growth]] as const)
    .filter(([, v]) => v != null)
    .map(([label, v]) => ({ label, value: +(Number(v) * 100).toFixed(2) }));
}
