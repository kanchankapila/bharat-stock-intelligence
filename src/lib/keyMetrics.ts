/** "2.71% + 1.89% special": what the company paid in the last 12 months as a share of the price (v_dividend_yield). */
export function dividendText(f: any): string | undefined {
  if (f?.dividend_yield == null) return undefined;
  const p = (v: any) => `${Number(v).toFixed(2)}%`;
  return Number(f.dividend_special) > 0 ? `${p(f.dividend_yield)} + ${p(f.dividend_special)} special` : p(f.dividend_yield);
}

/** Ratios of the vendor page, each filled from stock_fundamentals when the vendor has none (it has answered 403 since at least 2026-12-29). */
export function keyMetrics(tb: any, f: any): Record<string, any> {
  const round = (v: any, k = 1) => (v == null ? undefined : +(Number(v) * k).toFixed(2));
  // Stored units: return on equity is a fraction, debt to equity a percent.
  const own: Record<string, any> = { roe: round(f?.return_on_equity, 100), debt_equity: round(f?.debt_to_equity, 0.01), current_ratio: round(f?.current_ratio),
    pe: round(f?.trailing_pe), pb: round(f?.price_to_book), eps: round(f?.eps_ttm) };
  const vendor = Object.fromEntries(Object.entries(tb?.keyMetrics ?? {}).filter(([, v]) => v != null && v !== ''));
  // Ours first, and it carries its own % sign: vendors leave special dividends out or ignore splits (AF-20261230-41).
  return { ...own, ...vendor, divyield: dividendText(f) ?? (vendor.divyield != null ? `${vendor.divyield}%` : undefined) };
}
