/** Ratios of the vendor page, each filled from stock_fundamentals when the vendor has none (it has answered 403 since at least 2026-12-29). */
export function keyMetrics(tb: any, f: any): Record<string, any> {
  const round = (v: any, k = 1) => (v == null ? undefined : +(Number(v) * k).toFixed(2));
  // Stored units: return on equity is a fraction, debt to equity a percent, dividend yield already a percent.
  const own: Record<string, any> = { roe: round(f?.return_on_equity, 100), debt_equity: round(f?.debt_to_equity, 0.01), current_ratio: round(f?.current_ratio),
    divyield: round(f?.dividend_yield), pe: round(f?.trailing_pe), pb: round(f?.price_to_book), eps: round(f?.eps_ttm) };
  return { ...own, ...Object.fromEntries(Object.entries(tb?.keyMetrics ?? {}).filter(([, v]) => v != null && v !== '')) };
}
