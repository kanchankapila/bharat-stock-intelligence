/**
 * Round-trip cost used wherever a page sets a gross move against costs: 25 bps a side, the figure the
 * forward test grades with (scoring-authority.md, learning loop step 1). It is deliberately above the
 * itemised model in indian_market_costs.py, which gave 0.32-0.34% for a delivery round trip of Rs 1-10 lakh
 * with its default slippage (0.22-0.24% before slippage) on 2026-12-22.
 */
export const ROUND_TRIP_COST_PCT = 0.5;
