import { describe, expect, it } from 'vitest';
import { parseFactorBacktestOutput } from '../factorBacktestOutput';

describe('parseFactorBacktestOutput', () => {
  it('extracts results after loader output and preserves failed-factor diagnostics', () => {
    const parsed = parseFactorBacktestOutput([
      '[FactorBacktest] price panel loaded',
      '[FactorBacktest] low_vol: FAILED -- no completed rebalance periods',
      '[',
      '  {',
      '    "factor": "momentum_12_1",',
      '    "periods": 60,',
      '    "years": 5,',
      '    "benchmark_sane": true,',
      '    "gross_per_period_pct": 1.2,',
      '    "cost_per_period_pct": 0.3,',
      '    "net_per_period_pct": 0.9,',
      '    "universe_annualised_pct": 10,',
      '    "net_excess_vs_universe_pct": 0.2,',
      '    "excess_t_stat": NaN,',
      '    "avg_oneway_turnover": 0.4,',
      '    "annual_cost_drag_pct": 3.6,',
      '    "cagr_net_pct": 12,',
      '    "max_drawdown_pct": -18,',
      '    "excess_by_year_pct": { "2021": 0.1 }',
      '  }',
      ']',
    ].join('\n'));

    expect(parsed.results).toHaveLength(1);
    expect(parsed.results[0].factor).toBe('momentum_12_1');
    expect(parsed.results[0].excess_t_stat).toBeNull();
    expect(parsed.failures).toEqual([
      '[FactorBacktest] low_vol: FAILED -- no completed rebalance periods',
    ]);
  });

  it('rejects output without a JSON payload', () => {
    expect(() => parseFactorBacktestOutput('[FactorBacktest] failed before output'))
      .toThrow('no JSON payload');
  });
});
