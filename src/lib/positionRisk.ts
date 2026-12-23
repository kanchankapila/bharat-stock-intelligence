export interface PositionRiskInput {
  portfolio: number; riskPct: number; entry: number; stop: number; target: number;
}

export interface PositionRisk {
  shares: number; cost: number; riskAmount: number; profitAtTarget: number; cappedByCash: boolean;
}

/** Long-only cash sizing. Null when the plan is not a valid buy (stop must sit below the entry). */
export function positionRisk({ portfolio, riskPct, entry, stop, target }: PositionRiskInput): PositionRisk | null {
  if (![portfolio, riskPct, entry, stop, target].every(Number.isFinite)) return null;
  if (portfolio <= 0 || riskPct <= 0 || stop <= 0 || stop >= entry) return null;
  // The epsilon keeps 1000 / 0.05-style quotients from flooring one share short.
  const byRisk = Math.floor((portfolio * riskPct) / 100 / (entry - stop) + 1e-9);
  const byCash = Math.floor(portfolio / entry + 1e-9);
  const shares = Math.min(byRisk, byCash);
  return {
    shares,
    cost: shares * entry,
    riskAmount: shares * (entry - stop),
    profitAtTarget: shares * Math.max(0, target - entry),
    cappedByCash: byCash < byRisk,
  };
}
