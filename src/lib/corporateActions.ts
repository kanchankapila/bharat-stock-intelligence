/** What a dividend, split or bonus in `corporate_actions` gives. `nse_ratio` and `ratio` are shares held after per share before. */
export function actionTerms(a: { amount?: number | null; ratio?: number | null; nse_ratio?: number | null }): string {
  if (a.amount != null) return `₹${Number(a.amount).toFixed(2)}`;
  const r = Number(a.nse_ratio ?? a.ratio);
  if (!(r > 0)) return '—';
  return r < 1 ? `${+(1 / r).toFixed(2)} shares become 1` : `1 share becomes ${+r.toFixed(2)}`;
}
