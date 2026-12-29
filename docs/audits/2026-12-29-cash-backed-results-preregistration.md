# Does cash behind the profit matter in the days after results? (2026-12-29, AF-20261229-10)

Written before any return was computed. Script: `research/out/cash-backed-results-20261229/run.py`, no arguments. Run once.

## Why
The owner asked for owner profit and cash flow, dated by the moment of filing, to extend the post-results test. A close relative was
tested on 2026-12-25 (T5: same ratio, held from 1 July, t 1.74, faded in the later half). What is new is the timing: the days after
the filing itself. The honest expectation is a fail.

## Data
- **Cash gap** = (operating cash flow - net profit) / revenue, over the same months.
- March years 2021 to 2025: cash flow from `et_cashflow_history` (Rs crore); profit and revenue as the sum of four quarters on one
  statement basis from `dalalos_financial_trends_history` (rupees), consolidated if all four exist. These may be restated.
- Half year to September 2025, year to March 2026, half year to September 2026: `nse_filing_financials`, year-to-date fields of the first
  original filing, consolidated if filed. As first published.
- **When it was known:** the first broadcast of that period's results in `nse_results_filings`; after 15:30 IST it belongs to the next session.
- Left out: financial companies, missing or non-positive revenue, a filing more than 75 days after the period end.

## Rules
- Weekly cohorts by the session the filing belongs to. Eligible: median daily traded value of at least Rs 5 crore over the 20 sessions
  before, close at least Rs 15. A week with fewer than 25 eligible names is dropped.
- Buy at the open of the session after, sell at the open five sessions later. Prices from `stock_ohlcv`, clean bars. A name whose
  close moves more than 35% in one day inside the window is dropped (split or bonus).
- **H1 (buy):** top fifth by cash gap minus the average eligible name of the cohort. Expected positive.
- **H2 (avoid):** bottom fifth minus the same average. Expected negative.
- One value per cohort week. Five-session holds of weekly cohorts can overlap by at most one session at the edges; the t uses
  Newey-West with one lag.

## Bar
Holm over two one-sided tests at 5%: t of at least 1.96 in the expected direction for the stronger, 1.65 for the other. Also: the same
sign in the 2021-2023 and 2024-2026 halves, at least 20 cohort weeks, and for H1 a mean above 0.30% (its cost). Under 20 weeks: LOW-DATA.

## Descriptive only
The 21-session hold, cost at 0.50%, each season, the as-first-published seasons alone, Rs 50 crore names.

## Owner profit
The owners' share of profit needs a year-earlier filing, so today only the September 2026 quarter has one. The frozen post-results arm
(AF-20261008-42, verdict 2027-06-30) is grading that quarter on total profit. So nothing is run now. **Registered:** on 2027-06-30, on the same
cohorts, prices and rules as that arm, growth of `pat_owners` (of `pat` where it is null) replaces growth of `pat`; the question is
whether top-fifth excess is higher, paired by cohort week, one-sided t of at least 1.65, 15 weeks or more. No look before that date.

## What a result means
A pass earns a forward check, never a ranker weight. A fail is recorded and not rerun with another threshold, window or season.

## Result (run once, 2026-12-29; `research/out/cash-backed-results-20261229/output.txt`)

51 cohort weeks, 4,590 filings. Excess over the average eligible name, next open to the open five sessions later, before costs:

| | All | 2021-2023 | 2024-2026 | As first published only (19 weeks) | Frozen outcome |
|---|---|---|---|---|---|
| H1, buy the top fifth | +0.12% (t 0.68) | +0.14% (t 0.46) | +0.12% (t 0.49) | +0.05% (t 0.15) | **FAIL**; -0.18% after 0.30% cost |
| H2, avoid the bottom fifth | -0.43% (t -1.99, bar 1.96) | -0.81% (t -2.36) | -0.20% (t -0.77) | -0.20% (t -0.56) | **PASS**, by 0.03 of a t |

**Judgement, separate from the frozen outcome:** H2 is weak. It clears the bar by a hair, most of it comes from 2021 to 2023, and on figures
as they were first published, the only ones a trader had, it is not different from zero. It changes no score, label or entry rule. Under the
rule above it earns a forward check: the same H2 on the March 2027, September 2027 and March 2028
seasons (about 20 cohort weeks; fewer is LOW-DATA), `nse_filing_financials` figures only, one verdict on 2028-06-30 at t 1.65.

One crash (a decimal and float type error) came before any return was computed; the fix changed no rule.
