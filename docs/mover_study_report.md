# Mover Reverse-Engineering Study

Run: `2026-12-13T14:00:53`  |  events analyzed: **7,740** across 12 classes

## Event counts by class

| source                 |   events |
|:-----------------------|---------:|
| calc_gap_down          |      129 |
| calc_gap_up            |      388 |
| calc_intraday_breakout |      625 |
| calc_open_eq_high      |     2103 |
| calc_open_eq_low       |     1809 |
| calc_volume_shocker    |      879 |
| mojo_gainers           |      741 |
| mojo_losers            |      717 |
| nt_top_gainers         |      230 |
| nteod_gain5            |       80 |
| nteod_high_delivery    |       23 |
| nteod_loss5            |       16 |

## Factor rank-IC vs realized event-day returns (per-date, by population)

| outcome              | scope             | factor              |   mean_ic |   median_ic |   positive_dates |   dates |   t_stat |   total_n |   mean_ic_o2c |   median_ic_o2c |   positive_dates_o2c |   t_stat_o2c |   dates_o2c |   total_n_o2c |
|:---------------------|:------------------|:--------------------|----------:|------------:|-----------------:|--------:|---------:|----------:|--------------:|----------------:|---------------------:|-------------:|------------:|--------------:|
| prior_close_to_close | mover_cohort      | f_cost_of_carry     |    0.2503 |      0.1979 |                6 |       7 |     3.23 |       849 |        0.1944 |          0.1485 |                    6 |         2.25 |           7 |           849 |
| prior_close_to_close | eligible_universe | f_cost_of_carry     |    0.2087 |      0.1926 |                7 |       7 |     9.93 |      1505 |        0.1249 |          0.111  |                    7 |         7.48 |           7 |          1505 |
| prior_close_to_close | mover_cohort      | f_news_count        |    0.0929 |      0.0648 |                6 |       6 |     2.56 |      1515 |        0.0828 |          0.0352 |                    6 |         2.42 |           6 |          1515 |
| open_to_close        | mover_cohort      | f_preopen_imbalance |    0.0766 |      0.092  |                3 |       3 |     2.71 |      1816 |      nan      |        nan      |                  nan |       nan    |         nan |           nan |
| prior_close_to_close | mover_cohort      | f_delivery_pct      |    0.0588 |      0.0515 |                4 |       4 |     2.7  |      2676 |        0.0279 |          0.0255 |                    4 |         3.55 |           4 |          2676 |
| prior_close_to_close | eligible_universe | f_delivery_pct      |    0.0411 |      0.0464 |                4 |       4 |     2.49 |      5923 |        0.0236 |          0.0201 |                    4 |         2.55 |           4 |          5923 |
| prior_close_to_close | eligible_universe | f_news_count        |    0.0391 |      0.0357 |                6 |       9 |     1.33 |      3196 |        0.0534 |          0.0667 |                    7 |         1.99 |           9 |          3196 |
| open_to_close        | eligible_universe | f_preopen_imbalance |    0.0384 |      0.0517 |                3 |       3 |     2.56 |      4287 |      nan      |        nan      |                  nan |       nan    |         nan |           nan |
| prior_close_to_close | mover_cohort      | f_rollover_pct      |    0.0277 |      0.0222 |                5 |       7 |     0.75 |       849 |        0.0176 |          0.0073 |                    4 |         0.45 |           7 |           849 |
| prior_close_to_close | mover_cohort      | f_adx               |    0.0223 |      0.0204 |                4 |       4 |     3.09 |      2655 |        0.0141 |          0.0183 |                    3 |         1.4  |           4 |          2655 |
| prior_close_to_close | mover_cohort      | f_news_sent         |    0.0209 |     -0.0295 |                2 |       6 |     0.37 |      1515 |        0.0434 |          0.0068 |                    3 |         0.89 |           6 |          1515 |
| prior_close_to_close | eligible_universe | f_so_pcr            |    0.0204 |      0.012  |                3 |       4 |     0.7  |       864 |        0.0095 |         -0.0125 |                    1 |         0.3  |           4 |           864 |
| prior_close_to_close | mover_cohort      | f_rs_vs_nifty       |    0.009  |      0.0365 |                8 |      13 |     0.33 |      6411 |        0.0209 |          0.0392 |                    8 |         0.77 |          13 |          6411 |
| prior_close_to_close | mover_cohort      | f_mom_21d           |    0.009  |      0.0365 |                8 |      13 |     0.33 |      6411 |        0.0209 |          0.0392 |                    8 |         0.77 |          13 |          6411 |
| prior_close_to_close | eligible_universe | f_news_sent         |    0.0087 |      0.0296 |                6 |       9 |     0.53 |      3196 |        0.0032 |          0.0269 |                    6 |         0.16 |           9 |          3196 |
| prior_close_to_close | mover_cohort      | f_so_pcr            |    0.0043 |     -0.0132 |                2 |       4 |     0.13 |       686 |        0.0123 |         -0.0085 |                    2 |         0.41 |           4 |           686 |
| prior_close_to_close | eligible_universe | f_rollover_pct      |   -0.001  |      0.0071 |                4 |       7 |    -0.07 |      1505 |       -0.0017 |          0.0142 |                    4 |        -0.08 |           7 |          1505 |
| prior_close_to_close | mover_cohort      | f_rsi               |   -0.0022 |      0.006  |                3 |       4 |    -0.04 |      2655 |        0.0128 |          0.0185 |                    3 |         0.22 |           4 |          2655 |
| prior_close_to_close | eligible_universe | f_adx               |   -0.0023 |     -0.007  |                1 |       4 |    -0.43 |      5826 |       -0.0048 |         -0.0041 |                    0 |        -2.62 |           4 |          5826 |
| prior_close_to_close | mover_cohort      | f_mom_5d            |   -0.0155 |     -0.0047 |                6 |      13 |    -0.55 |      6411 |       -0.0127 |         -0.012  |                    6 |        -0.45 |          13 |          6411 |
| prior_close_to_close | eligible_universe | f_mom_21d           |   -0.0174 |     -0.0165 |                6 |      13 |    -0.73 |     19395 |       -0.0114 |          0.0141 |                    7 |        -0.53 |          13 |         19395 |
| prior_close_to_close | eligible_universe | f_rs_vs_nifty       |   -0.0174 |     -0.0165 |                6 |      13 |    -0.73 |     19395 |       -0.0114 |          0.0141 |                    7 |        -0.53 |          13 |         19395 |
| prior_close_to_close | eligible_universe | f_rsi               |   -0.0177 |     -0.0101 |                2 |       4 |    -0.67 |      5826 |       -0.0042 |         -0.0054 |                    2 |        -0.14 |           4 |          5826 |
| prior_close_to_close | eligible_universe | f_vol_ratio         |   -0.0207 |     -0.0188 |                0 |       4 |    -3.67 |      5826 |       -0.0136 |         -0.0103 |                    1 |        -1.49 |           4 |          5826 |
| prior_close_to_close | eligible_universe | f_earnings_yield    |   -0.0295 |     -0.0223 |                0 |       4 |    -2.05 |      5491 |       -0.0346 |         -0.0382 |                    1 |        -2.29 |           4 |          5491 |
| prior_close_to_close | mover_cohort      | f_vol_ratio         |   -0.0318 |     -0.0336 |                1 |       4 |    -1.72 |      2655 |       -0.0211 |         -0.0123 |                    1 |        -1.08 |           4 |          2655 |
| prior_close_to_close | mover_cohort      | f_earnings_yield    |   -0.0434 |     -0.0521 |                1 |       4 |    -1.46 |      2491 |       -0.0473 |         -0.0434 |                    0 |        -2.61 |           4 |          2491 |
| prior_close_to_close | eligible_universe | f_mom_5d            |   -0.0548 |     -0.0462 |                3 |      13 |    -2.44 |     19395 |       -0.0386 |         -0.0456 |                    4 |        -1.8  |          13 |         19395 |
| open_to_close        | eligible_universe | f_preopen_gap_pct   |   -0.1543 |     -0.1508 |                0 |       3 |    -9.24 |      4295 |      nan      |        nan      |                  nan |       nan    |         nan |           nan |
| open_to_close        | mover_cohort      | f_preopen_gap_pct   |   -0.229  |     -0.2083 |                0 |       3 |    -6.81 |      1824 |      nan      |        nan      |                  nan |       nan    |         nan |           nan |

## Cohort lift consistency across dates

| class                  | factor              |   median_lift |   mean_lift |   lift_gt_1_dates |   dates |   avg_members |
|:-----------------------|:--------------------|--------------:|------------:|------------------:|--------:|--------------:|
| calc_intraday_breakout | f_mom_21d           |        24     |      25.65  |                10 |      10 |          51.1 |
| calc_intraday_breakout | f_rs_vs_nifty       |        24     |      25.65  |                10 |      10 |          51.1 |
| calc_intraday_breakout | f_mom_5d            |        19.75  |      18.308 |                10 |      10 |          48.1 |
| calc_intraday_breakout | f_vol_ratio         |         7.621 |       7.364 |                 4 |       4 |          38.5 |
| calc_volume_shocker    | f_vol_ratio         |         3.732 |       4.178 |                 4 |       4 |          67   |
| calc_intraday_breakout | f_adx               |         1.806 |       2.736 |                 4 |       4 |          38.5 |
| calc_volume_shocker    | f_adx               |         1.634 |       1.622 |                 4 |       4 |          67   |
| calc_open_eq_low       | f_delivery_pct      |         1.611 |       1.637 |                 4 |       4 |         128.5 |
| calc_volume_shocker    | f_rsi               |         1.578 |       1.515 |                 4 |       4 |          67   |
| calc_gap_up            | f_vol_ratio         |         1.457 |       3.729 |                 4 |       4 |          20.2 |
| calc_open_eq_high      | f_earnings_yield    |         1.271 |       1.32  |                 4 |       4 |         148.5 |
| nteod_gain5            | f_mom_21d           |         5     |      10.333 |                 3 |       3 |          26.7 |
| nteod_gain5            | f_rs_vs_nifty       |         5     |      10.333 |                 3 |       3 |          26.7 |
| calc_open_eq_high      | f_preopen_gap_pct   |         3.636 |       3.896 |                 3 |       3 |         163.3 |
| nteod_gain5            | f_news_sent         |         2.684 |       2.742 |                 3 |       3 |          26.7 |
| calc_volume_shocker    | f_preopen_imbalance |         2.333 |       2.123 |                 3 |       3 |          66.7 |
| mojo_gainers           | f_news_count        |         2.143 |       2.269 |                 3 |       3 |         247   |
| nt_top_gainers         | f_news_sent         |         2.107 |       1.837 |                 3 |       3 |          76.7 |
| calc_intraday_breakout | f_so_pcr            |         2     |       2.424 |                 3 |       3 |          43   |
| mojo_losers            | f_vol_ratio         |         1.789 |       1.661 |                 3 |       3 |         239   |
| mojo_gainers           | f_mom_21d           |         1.711 |       1.74  |                 3 |       3 |         247   |
| mojo_gainers           | f_rs_vs_nifty       |         1.711 |       1.74  |                 3 |       3 |         247   |
| mojo_gainers           | f_rsi               |         1.699 |       1.669 |                 3 |       3 |         247   |
| nteod_gain5            | f_adx               |         1.667 |       1.667 |                 3 |       3 |          26.7 |
| nt_top_gainers         | f_vol_ratio         |         1.629 |       1.572 |                 3 |       3 |          76.7 |
| mojo_losers            | f_news_sent         |         1.593 |       1.583 |                 3 |       3 |         239   |
| mojo_losers            | f_mom_21d           |         1.565 |       1.573 |                 3 |       3 |         239   |
| mojo_losers            | f_rs_vs_nifty       |         1.565 |       1.573 |                 3 |       3 |         239   |
| mojo_gainers           | f_news_sent         |         1.528 |       1.497 |                 3 |       3 |         247   |
| mojo_losers            | f_news_count        |         1.468 |       1.49  |                 3 |       3 |         239   |

## Engine top-N hit-rate summary

| engine          |   dates |   top_n |   hits_found |   movers |   mean_hit_rate_pct |   max_hit_rate_pct |
|:----------------|--------:|--------:|-------------:|---------:|--------------------:|-------------------:|
| confluence_rank |       4 |      20 |           51 |     2676 |                1.73 |               2.3  |
| intraday_rank   |       3 |      20 |           22 |     1862 |                1.17 |               1.49 |
| technical_rank  |       4 |      20 |           24 |     2676 |                1    |               1.65 |

## Canonical pre-open call accuracy — aggregate

|   dates |   movers |   matched |   opposite |   not_flagged |   matched_all_pct |   opposite_all_pct |   not_flagged_pct |   directional_precision_pct |
|--------:|---------:|----------:|-----------:|--------------:|------------------:|-------------------:|------------------:|----------------------------:|
|       4 |     2676 |       689 |        554 |          1433 |             25.75 |               20.7 |             53.55 |                       55.43 |

Historical recommendation snapshots were unavailable for **9** of 13 event dates; those dates are excluded from accuracy rather than being misreported as all Hold/not-flagged.

## Canonical pre-open call accuracy — by date

| event_date   |   matched |   opposite |   not_flagged |   n_movers |   rated_hold |   no_coverage |   flat_outcome |   snapshot_symbols | snapshot_asof                    |   matched_pct |   opposite_pct |   not_flagged_pct |
|:-------------|----------:|-----------:|--------------:|-----------:|-------------:|--------------:|---------------:|-------------------:|:---------------------------------|--------------:|---------------:|------------------:|
| 2026-12-08   |       128 |        146 |           540 |        814 |          532 |             0 |              8 |               2507 | 2026-12-07T17:00:11.234462+00:00 |         15.72 |          17.94 |             66.34 |
| 2026-12-09   |       181 |        180 |           377 |        738 |          373 |             0 |              4 |               2516 | 2026-12-08T17:00:07.848714+00:00 |         24.53 |          24.39 |             51.08 |
| 2026-12-10   |       109 |         89 |           166 |        364 |          164 |             0 |              2 |               2518 | 2026-12-09T17:00:08.390189+00:00 |         29.95 |          24.45 |             45.6  |
| 2026-12-11   |       271 |        139 |           350 |        760 |          346 |             0 |              4 |               2519 | 2026-12-10T17:40:20.941431+00:00 |         35.66 |          18.29 |             46.05 |

Percentages are reported per date and include all three buckets: matched, opposite, and not flagged. Hold/missing calls are not flagged; only an actionable call in the wrong realized direction is opposite. Directional precision excludes Hold/missing but is shown beside total coverage so it cannot be presented as whole-universe accuracy.

## Pre-open call confusion — every call vs the whole universe, by date

Long precision beat its null (`universe_up_rate`) on **3** of 4 dates with a long call; short precision beat `universe_down_rate` on **3** of 4 dates with a short call. Open-to-close (the leg a pre-open call can trade; the `*_o2c` columns sit beside each close-to-close figure): long beat `universe_up_rate_o2c` on **3**, short beat `universe_down_rate_o2c` on **1**. Snapshots were unavailable for 9 of 13 event dates (excluded).

| event_date   |   long_calls |   long_hits |   long_hits_o2c |   long_precision |   long_precision_o2c |   universe_up_rate |   universe_up_rate_o2c |   short_calls |   short_hits |   short_hits_o2c |   short_precision |   short_precision_o2c |   universe_down_rate |   universe_down_rate_o2c |   movers |   movers_called_right |   movers_called_wrong |   movers_rated_hold |   movers_no_row |   movers_flat |   snapshot_symbols |   graded_symbols |   graded_symbols_o2c |   universe_symbols |   universe_symbols_o2c | snapshot_asof                    |
|:-------------|-------------:|------------:|----------------:|-----------------:|---------------------:|-------------------:|-----------------------:|--------------:|-------------:|-----------------:|------------------:|----------------------:|---------------------:|-------------------------:|---------:|----------------------:|----------------------:|--------------------:|----------------:|--------------:|-------------------:|-----------------:|---------------------:|-------------------:|-----------------------:|:---------------------------------|
| 2026-12-08   |          234 |         124 |             116 |           0.5299 |               0.4957 |             0.5115 |                 0.4689 |           237 |          100 |              116 |            0.4219 |                0.4895 |               0.4811 |                   0.5264 |      814 |                   128 |                   146 |                 532 |               0 |             8 |               2507 |             1478 |                 1478 |               1480 |                   1480 | 2026-12-07T17:00:11.234462+00:00 |
| 2026-12-09   |          149 |          66 |              62 |           0.443  |               0.4161 |             0.4389 |                 0.4126 |           602 |          344 |              348 |            0.5714 |                0.5781 |               0.5557 |                   0.5807 |      738 |                   181 |                   180 |                 373 |               0 |             4 |               2516 |             1481 |                 1481 |               1481 |                   1481 | 2026-12-08T17:00:07.848714+00:00 |
| 2026-12-10   |          147 |          43 |              43 |           0.2925 |               0.2925 |             0.3109 |                 0.3116 |           617 |          424 |              420 |            0.6872 |                0.6807 |               0.6857 |                   0.6824 |      364 |                   109 |                    89 |                 164 |               0 |             2 |               2518 |             1486 |                 1486 |               1486 |                   1486 | 2026-12-09T17:00:08.390189+00:00 |
| 2026-12-11   |          105 |          53 |              61 |           0.5048 |               0.581  |             0.416  |                 0.523  |           733 |          459 |              383 |            0.6262 |                0.5225 |               0.5786 |                   0.4702 |      760 |                   271 |                   139 |                 346 |               0 |             4 |               2519 |             1476 |                 1476 |               1476 |                   1476 | 2026-12-10T17:40:20.941431+00:00 |

Type I (a call that did not move its way) and Type II (a mover we missed) from the same snapshot. Each precision sits beside the share of the graded universe that moved that way on that date; a precision at or below its null is no evidence of skill. Flat returns stay in both denominators. `graded_symbols` = snapshot names with a realised return in the eligible universe.

### How to read this
- `mover_cohort` IC describes direction within already-selected movers; `eligible_universe` IC tests the complete point-in-time liquid equity comparison set.
- Event-session pre-open factors are measured against open-to-close returns; their auction gap is already known at 09:10 and cannot be credited as a forecast of the gap. All other factors use prior-close-to-close returns (`mean_ic`) and are also graded against open-to-close (`mean_ic_o2c`): the gap between the two is the overnight gap, which is not harvestable here. A factor whose `mean_ic` survives only in the close-to-close column is a gap predictor, not a tradeable signal.
- Cohort lift uses that same eligible universe: NSE EQ membership on the event date, known ETFs excluded, a clean current/prior bar, and exactly 20 clean pre-event sessions with ADT of at least Rs 1 crore.
- Event-preopen lift for an open-defined class (for example, gap-up) is descriptive of an already-observed auction state, not evidence that the pre-open factor predicted the gap before it occurred.
- IC or lift is exploratory until it repeats across enough independent dates; never change a live weight from one date or a pooled row count.
- `t_stat` is the naive per-date mean/standard-error ratio; it is descriptive only, not Newey-West or multiple-testing adjusted, and is not inferential evidence.
- Hit-rate near 0% = the engine never saw the mover coming; that gap, not the math, is the first thing to fix.