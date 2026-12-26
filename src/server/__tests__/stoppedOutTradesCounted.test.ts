import { describe, expect, it } from 'vitest';
import { dbAll, dbGet, dbRun } from '../dbAsync';
import { MODEL_ROC_DIAGNOSTICS_SQL, runStockBacktest } from '../routers/ml.router';
import { computeSignalTypeStats } from '../technicalSignalsService';

// AF-20261227-11: a stopped-out trade is stored as STOP_LOSS, and these readers listed only WIN/LOSS/NEUTRAL,
// so every loss that hit its stop left the count.
async function outcome(symbol: string, date: string, horizon: number, result: string, ret: number, exit: string, type = 'T11') {
  await dbRun(`INSERT INTO signal_outcomes
    (symbol, signal_date, horizon_days, entry_price, signal_source, outcome, return_pct, check_date, exit_price, label_definition, signals_json)
    VALUES (?, ?, ?, 100, 'technical', ?, ?, ?, 100, 'path_barrier', ?)`,
    [symbol, date, horizon, result, ret, exit, JSON.stringify([{ type }])]);
}

describe('stopped-out trades are losses', () => {
  it('signal type win rates include them', async () => {
    for (let i = 1; i <= 3; i++) await outcome('STAT11', `2026-10-0${i}`, 15, 'WIN', 8, '2026-10-22');
    for (let i = 5; i <= 7; i++) await outcome('STAT11', `2026-10-0${i}`, 15, 'STOP_LOSS', -5, '2026-10-22');
    await computeSignalTypeStats();
    const row = await dbGet<any>(`SELECT total_occurrences n, win_rate w FROM signal_type_stats
      WHERE signal_type = 'T11' AND horizon_days = 15 AND market_regime = 'ALL'`);
    expect([Number(row?.n), Number(row?.w)]).toEqual([6, 0.5]);
  });

  it('a pattern the run no longer covers loses its old win rate', async () => {
    await dbRun(`INSERT INTO signal_type_stats (signal_type, horizon_days, market_regime, total_occurrences, win_count, win_rate, last_computed)
      VALUES ('GONE11', 15, 'BULL', 64, 29, 0.453, '2026-07-18')`);
    await computeSignalTypeStats();
    expect(await dbAll(`SELECT 1 FROM signal_type_stats WHERE signal_type = 'GONE11'`)).toEqual([]);
    expect((await dbAll(`SELECT 1 FROM signal_type_stats WHERE signal_type = 'T11'`)).length).toBeGreaterThan(0);
  });

  it('the model ranking check counts them as losses', async () => {
    await dbRun(`INSERT INTO technical_signals (symbol, date, nifty_regime, win_probability) VALUES ('ROC11', '2026-09-01', 'R11', 0.6)`);
    await outcome('ROC11', '2026-09-01', 5, 'STOP_LOSS', -4, '2026-09-08');
    const rows = await dbAll<any>(MODEL_ROC_DIAGNOSTICS_SQL, ['2026-09-01', '2026-09-01']);
    expect(Number(rows.find(r => r.regime === 'R11')?.losses)).toBe(1);
  });

  it('the stock backtest takes one 15-session trade at a time, with stops, inside the RSI band', async () => {
    const days: [string, number | null][] = [['2026-08-03', 50], ['2026-08-04', 50], ['2026-08-24', 50], ['2026-09-14', 80], ['2026-09-15', null]];
    for (const [d, rsi] of days) await dbRun(`INSERT INTO technical_signals (symbol, date, rsi) VALUES ('BT11', ?, ?)`, [d, rsi]);
    await outcome('BT11', '2026-08-03', 1, 'WIN', 3, '2026-08-04');          // same signal, other horizon
    await outcome('BT11', '2026-08-03', 15, 'WIN', 10, '2026-08-24');
    await outcome('BT11', '2026-08-04', 15, 'WIN', 10, '2026-08-25');        // still holding the first trade
    await outcome('BT11', '2026-08-24', 15, 'STOP_LOSS', -5, '2026-09-01');
    await outcome('BT11', '2026-09-14', 15, 'WIN', 10, '2026-10-05');        // RSI above the band
    await outcome('BT11', '2026-09-15', 15, 'WIN', 10, '2026-10-06');        // RSI unknown
    const r = await runStockBacktest('BT11', 30, 70);
    expect(r).toMatchObject({ totalTrades: 2, winRate: 50, profitFactor: 2, totalReturn: 4.5, maxDrawdown: -5, from: '2026-08-03', to: '2026-09-01' });
  });
});
