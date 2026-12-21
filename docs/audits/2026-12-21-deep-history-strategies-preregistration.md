# Pre-registration: six untested strategies on 15 years of prices (2026-12-21)

Written and committed before any result is computed. Script: `research/out/deep-history-20261221/run.py`. Owner request 2026-12-21:
"based on all data available try strategies which can give edge". Nothing here changes a live ranker, weight or setting.

## What was excluded and why
`.claude/rules/measurement.md` already holds verdicts on: momentum_12_1 and value on 2021-2026 (momentum +0.80%/period, t 1.67, top-50, Rs1cr), momentum
21d/63d, reversal_21d, low/high volatility, low_idio_vol, low_beta, low_max_ret, near_52w_high, delivery, gap up/down, every screener, news, PEAD
(thin), a trend filter on the momentum book, 20d/52w/all-time "made a high" events, sector-neutral value and momentum, smart money, the ranker itself,
intraday, option features and bonus/split announcers. None of those is run again except H1, which uses the earlier decade that was never graded.

## Data
- 2010-10..2020-12: NSE daily bhavcopy archive (`C:/Users/amitk/nse-bhav-archive`), series EQ, includes delisted names.
- 2021-01..last session: `nse_universe_history` (series EQ). Same fields: open, close, prev_close, traded value.
- Returns are chained from NSE's own `prev_close`, so split and bonus days do not create seams (as in AF-20261217-12).
  `AC_t = AC_{t-1} * close_t / prev_close_t`; adjusted open `AO_t = open_t / prev_close_t * AC_{t-1}`. Dividends are not included (price only), as in every
  earlier test. A symbol rename starts a new series; stated as a limitation, not corrected.
- Eligible at a rebalance: 20-session mean traded value >= Rs 5 crore, close >= Rs 15, at least 252 sessions of history. Point in time. A month with
  fewer than 100 eligible names is skipped and counted.

## Common rules
- Rebalance on the last session of each calendar month, signal from that day's close, enter at the next session's open, exit at the next
  rebalance's entry open. First period starts 2011-11 (needs 252 sessions).
- Portfolio: top fifth of the eligible set by the signal, equal weight, long only. Benchmark: equal weight of the whole eligible set for the same period.
- Name returns clipped at the 0.5 and 99.5 percentile of each period. Cost per side on actual turnover (sum of absolute weight changes), 0.25% unless a test says
  otherwise. Descriptive cost stress at 0.15% and 0.50%.
- Primary metric: mean net excess return per month over the benchmark, one-sided t over months, expected positive. Holm correction at 5% across the 6
  primary tests below.
- Development 2011-11..2018-12, confirmation 2019-01..last session. No parameter is tuned: every window below is fixed here. H1 is the exception: its
  primary window is 2011-11..2020-12 (never graded, 2021 onwards was graded in earlier work) and its halves are 2011-11..2015-12 and 2016-01..2020-12.
- **A test passes only if all of:** Holm-significant on its primary window; mean net excess positive in both halves; positive in at least 60% of calendar years;
  random-signal control (a seeded random fifth, same rules) has gross excess inside +-0.15% a month.
- Checks that void a result: more than 0.3% of name-days with a chained one-day move beyond -40% or +40% (seams); fewer than 90% of months with at
  least 100 eligible names; a gap of more than 5 calendar days in the session list other than known holidays.

## Primary tests (6)
- **H1 momentum 12-1, the earlier decade.** Signal: `AC_{D-21} / AC_{D-252} - 1`. Expected sign positive.
- **H2 residual momentum 12-1.** Per name, regress daily returns on the equal-weight eligible-market daily return over the trailing 252 sessions; signal =
  sum of the residuals from D-252 to D-21 divided by their standard deviation. Expected positive. Tests whether removing market exposure gives a
  cleaner trend than H1.
- **H3 overnight return.** Signal: mean of `open_t / prev_close_t - 1` over the trailing 63 sessions. Expected positive (persistence of the overnight leg).
- **H4 illiquidity.** Signal: mean of `|daily return| / traded value` over the trailing 63 sessions, within the eligible set; long the most illiquid fifth.
  Cost 0.50% a side because these names trade wider. Expected positive.
- **H5 turn of the month, index-like.** Hold the equal-weight basket of names eligible the day before, from the close of the second-to-last session of a month through the close of the third
  session of the next month (4 return days: the month's last session and the next month's first three), cash otherwise. Per month: the basket's return over those 4 sessions minus 4 times its mean daily return on the
  month's other sessions, minus a 0.10% a side cost (0.20% round trip). Expected positive. No ranking, so the "top fifth" rule and the random control do
  not apply; its control is the same statistic on 4 randomly chosen sessions a month (seeded), whose mean must be inside +-0.15% before cost.
- **H6 strong sector (owner question 2026-12-21: "stocks have more chances of making a high if their sector is also making highs").** Sector = the current
  `nse_stocks.sector` (14 sectors; a static map, so a stock that changed sector is misfiled; stated limitation). Sector high breadth at D = share of the
  sector's eligible names whose chained close index is within 2% of its trailing 252-session maximum. Each stock takes its sector's value; long the top
  fifth of eligible stocks by it (monthly, equal weight, 0.25% a side). Window 2021-01..last session (the only years with a usable sector map and prices
  in the database); halves 2021-01..2023-12 and 2024-01..last. Expected positive. Control: the same rule with sectors shuffled across stocks (seeded).
  Descriptive, no verdict: probability that a stock makes a new 20-session high in the next 5 sessions by tercile of its sector's breadth, with and without
  its own near-high state held fixed; the same with a weekly rebalance. Earlier results to keep in mind, not repeat: sector-relative 5d return reverses
  (IC -0.03), and "made a high on D" is negative the next day.

## Descriptive only, no verdict
Gross and net by year; turnover; Sharpe and maximum drawdown against the benchmark; the opposite tail of each signal; cost stress; universe size by year;
H1 on 2021-2026 with this pipeline (a sanity check against the earlier reading, expected positive).

## What a pass means
A forward shadow arm and a longer wait, never a ranker weight. A fail is recorded as failed and is not rerun with another construction or window. If two or
more tests pass, the second is re-read for overlap with the first (rank correlation of the two signals) before being counted as separate.

## Amendment 2026-12-21, before any result was computed
H5 window wording corrected to 4 return days (it said buy at the last session's close, which gives only 3); the benchmark-equals-mean void check removed because the benchmark is that mean by definition.
Second amendment 2026-12-21, before any result: H6 added at the owner's request; Holm now over six.
