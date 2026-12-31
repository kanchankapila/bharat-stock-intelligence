import { describe, expect, it } from 'vitest';
import { buyRecordTile, type PlanLedger } from './callState';

const ledger = (all: Record<string, unknown> | undefined) => ({
  since: '2026-10-06', prices_through: '2026-12-24', summary: all ? { ALL: all } : {},
}) as unknown as PlanLedger;
const ALL = { trades: 3476, win_rate: 0.378, base_win_rate: 0.341, avg_net_pct: -0.699, base_avg_net_pct: -0.71, low_data: true };

describe('dashboard average-Buy tile', () => {
  it('shows published Buys beside random stocks, the average trade and the thin-data label', () => {
    expect(buyRecordTile(ledger(ALL))).toEqual({
      label: 'Average Buy since 6 Oct',
      value: '-0.70%',
      lines: ['after costs; random stocks -0.71%', 'Made money 37.8% of the time, random 34.1%', '3,476 closed Buys, prices to 24 Dec', 'Too little data to judge'],
    });
  });
  it('drops the thin-data label once there is enough independent data', () => {
    expect(buyRecordTile(ledger({ ...ALL, low_data: false })).lines).not.toContain('Too little data to judge');
  });
  it('never invents a rate when nothing has been graded', () => {
    for (const led of [null, undefined, ledger(undefined), ledger({ ...ALL, trades: 0, avg_net_pct: null })])
      expect(buyRecordTile(led)).toEqual({ label: 'Average Buy', value: '—', lines: ['No closed Buys to grade yet'] });
  });
});
