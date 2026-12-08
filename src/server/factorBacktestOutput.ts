import { z } from 'zod';

export const FACTOR_BACKTEST_FACTORS = [
  'momentum_12_1',
  'mean_reversion_14',
  'reversal_x_delivery',
  'momentum_ex_lottery',
  'low_vol',
  'value_book_to_price',
] as const;
export type FactorBacktestFactor = typeof FACTOR_BACKTEST_FACTORS[number];

const nullableMetric = z.number().finite().nullable();

const factorBacktestResultSchema = z.object({
  factor: z.string().min(1),
  periods: z.number().int().nonnegative(),
  years: nullableMetric,
  benchmark_sane: z.boolean(),
  index_name: z.string().optional(),
  gross_per_period_pct: nullableMetric,
  cost_per_period_pct: nullableMetric,
  net_per_period_pct: nullableMetric,
  universe_annualised_pct: nullableMetric,
  net_excess_vs_universe_pct: nullableMetric,
  excess_t_stat: nullableMetric,
  net_excess_vs_index_pct: nullableMetric.optional(),
  excess_vs_index_t_stat: nullableMetric.optional(),
  avg_oneway_turnover: nullableMetric,
  annual_cost_drag_pct: nullableMetric,
  cagr_net_pct: nullableMetric,
  max_drawdown_pct: nullableMetric,
  excess_by_year_pct: z.record(z.string(), nullableMetric),
});

export type FactorBacktestResult = z.infer<typeof factorBacktestResultSchema>;

export interface FactorBacktestOutput {
  results: FactorBacktestResult[];
  failures: string[];
}

export function parseFactorBacktestOutput(stdout: string, stderr = ''): FactorBacktestOutput {
  const lines = stdout.split(/\r?\n/);
  // factor_backtest.py prints per-factor FAILED lines to stderr.
  const failures = [...lines, ...stderr.split(/\r?\n/)].filter(line => line.includes('FAILED --'));
  // json.dumps(indent=2) opens with a bare "[" line, or prints "[]" when every factor failed.
  const jsonStart = lines.findIndex(line => /^\[(\s*\])?$/.test(line.trim()));
  if (jsonStart === -1) {
    throw new Error(`factor_backtest.py produced no JSON payload:\n${stdout.slice(-4_000)}`);
  }

  const payload = lines.slice(jsonStart).join('\n')
    .replace(/(:\s*)(-?Infinity|NaN)(?=\s*[,}\]])/g, '$1null');
  const results = z.array(factorBacktestResultSchema).parse(JSON.parse(payload));
  return { results, failures };
}
