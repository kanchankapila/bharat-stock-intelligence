import { beforeEach, expect, it } from 'vitest';

const { dbExec, dbRun } = await import('../dbAsync');
const { loadFundamentals } = await import('../quantScoringService');

// AF-20261220-11: Yahoo's trailing PE was 1.3x-3.5x off for 21 of 951 served stocks (VBL 150 against 42
// and 48). Trendlyne replaces it only when MoneyControl confirms Trendlyne.
beforeEach(async () => {
  for (const t of ['stock_fundamentals', 'tl_sector_members', 'mc_pricefeed_daily', 'nse_stocks']) await dbExec(`DELETE FROM ${t}`);
  const add = async (s: string, yahoo: number | null, tl: number | null, mc: number | null, age = 3) => {
    await dbRun(`INSERT INTO nse_stocks (symbol, name, isin) VALUES (?, ?, ?)`, [s, s, `IN-${s}`]);
    await dbRun(`INSERT INTO stock_fundamentals (symbol, trailing_pe) VALUES (?, ?)`, [s, yahoo]);
    if (tl !== null) await dbRun(`INSERT INTO tl_sector_members (snapshot_date, level, tl_id, isin, symbol, pe_ttm)
      VALUES (CURRENT_DATE - ${age}, 'sector', 1, ?, ?, ?)`, [`IN-${s}`, s, tl]);
    if (mc !== null) await dbRun(`INSERT INTO mc_pricefeed_daily (symbol, date, pe) VALUES (?, CURRENT_DATE - ${age}, ?)`, [s, mc]);
  };
  await add('WRONG', 150, 42, 48);        // two sources agree, Yahoo is the outlier
  await add('CLOSE', 45, 42, 43);         // within tolerance: keep Yahoo
  await add('SPLITVOTE', 150, 42, 90);    // the other two disagree: no evidence, keep Yahoo
  await add('LOSS', null, 42, 43);        // Yahoo has no PE: not filled
  await add('OLD', 150, 42, 43, 60);      // stale snapshots prove nothing
  await add('ALONE', 150, null, null);
});

it('uses the Trendlyne PE only when MoneyControl confirms it and Yahoo is the outlier', async () => {
  const m = await loadFundamentals();
  const pe = Object.fromEntries([...m].map(([s, r]) => [s, r.trailing_pe]));
  expect(pe).toEqual({ WRONG: 42, CLOSE: 45, SPLITVOTE: 150, LOSS: null, OLD: 150, ALONE: 150 });
});
