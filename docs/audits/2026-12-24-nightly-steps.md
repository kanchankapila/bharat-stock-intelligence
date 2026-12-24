# Nightly steps: cost, readers and the core / extras split (2026-12-24)

Stage 2 of the simplification plan, changes 1 and 2 (approved by the owner 2026-12-24; changes 4 to 8 are not).
Ledger row: AF-20261224-40.

## How it was measured

`node scripts/nightlyStepReport.mjs` reads the time, peak memory and result of every Python step from
`logs/app-*.log`, which `pythonRunner.ts` already writes. Run read-only on production on 2026-12-24: 17 runs of
`ml-daily-ops` between 1 and 23 December, 118 Python steps. The logs have no run for 18 December. Two runs (4 December and the
first of 14 December) lost most of their steps, cause not looked into; they inflate the maxima and failure counts.

- Whole run: 106 to 270 min. The last evenings: 209 (16 December, 91 of 118 steps), 189 (17), 164 (21), 136 (22), 106 (23).
- Longest steps by median: `mf_sector_allocation` 19 min, `investsights_fundamentals` 18, `marketsmojo_technical` 16,
  `live_screener_resolver` 15, `performance_tracker` 14 for its two horizons, `extra_endpoints` 13, `mc_price_features_ohlcv` 10,
  `moneycontrol` 9, `investsights_pe_band` 6, `nifty_pe` 5.
- Highest peak memory: `breakout_classifier --train` 4.6 GB, `extra_features_parser` 4.0, `avwap_features` 4.0,
  `densify_feature_matrix` 3.8, `finbert_scorer` 3.7. All five are core steps, so the split does not lower the peak.

## What moved to `ml-nightly-extras`

A step moved only if nothing on the way to the ranking reads what it writes. Medians in minutes.

| Steps | Min | Who reads the output |
|---|---|---|
| forward test, gap-up delay, Market Lab agreement, combined reversal, scorecard, call attribution, challenger gate, paper book, sizing arm, earnings preview, earnings revision | 6.3 | Reports, Edge pages, the Friday learning review |
| `performance_tracker` (horizons 5 and 15) | 13.7 | Dashboard, ML pages, chat |
| `live_screener_resolver` | 14.5 | Live screener page and its weekly optimiser, which writes no weight |
| `nse_fo_activity`, `nse_corporate_announcements`, `nse_ipo_calendar` | 0.3 | Freshness checks; announcements also the fundamentals page |
| `marketsmojo_technical` | 15.9 | Freshness check only |
| `marketsmojo_index` | 1.0 | Sectors page |
| `investsights_pe_band` | 5.6 | Freshness check and a manual backfill |
| `investsights_announcement_intel` | 0.7 | Freshness check only |
| `investsights_investor_activity` | 0.8 | Ownership and flow pages |

Total: about 59 min of steps that run one after another. This is a sum of medians, not a measured saving.

## What looked optional and stayed in the core

- `mf_sector_allocation` (19 min): writes `technical_signals.mf_sector_flow_pct` through a helper module, and the ML score reads it.
- `nifty_pe`: feeds `feature_store`. `nse_holiday`: the ranker reads `market_holidays`. `reward_engine`: `scoring_engine.py` reads its weights.
- `nse_symbol_isin`, `high_flyer_retrospective`: read later in the same run (classifier training, accuracy digest).
- `closed_at_high_shadow`: must follow the bhavcopy step, and takes seconds.
- Steps in the parallel block (options, futures and InvestSights lists): they add no time there.

`nightlyCoreExtrasSplit.test.ts` pins the list and fails if a core step or a scoring script reads a table the extras write.

## What was not done

The plan asked for a replay giving the same ranking. It has not been run. What stands in for it: the 96 core steps keep their order and arguments, and no
moved step writes a table the ranking path reads. That check reads SQL in the source, so a table name built at run time would escape it.

## Pass criteria

- Change 1: five trading nights recorded. Met.
- Change 2: the core run completes on five trading nights in a row, and the extras complete too.
- Undo: revert the commit and restart `bharat-server`. No data changes.

## Change 3: the ranking cannot simply start when the core run ends

The plan assumed the core run is the last input. It is not. The ranker also reads the output of `nse-bulk-block` (20:10 IST),
`stock-scoring` (20:30), `quant-scoring` (20:50), the results filings job (21:35) and `quant-eod-sync` (22:00, about 30 min; it stamps
columns on `technical_signals`). `quant-eod-sync` ended between 22:29 and 22:33 IST on every scheduled evening since 10 December, so a ranking
started at the end of the core run would miss five inputs.
