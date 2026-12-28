# Pre-registration: two leads from the news study, tested forward (2026-12-28, AF-20261228-10)

Owner approved 2026-12-28. Written before any forward window exists. It records and grades; no score, call, alert or page reads it.

## Why
Both patterns were seen only after the fact in `research/out/news-combinations-20261228/`, so that study cannot confirm them.

| Lead | In the study |
|---|---|
| A stock that falls 3% or more against the market on its results keeps lagging | -1.45% in 10 sessions (t -4.07, 164 weeks), 63% lagged, negative each year 2021-26 |
| Domestic institutions raising their long share of index futures precedes a better NIFTY week | rank correlation 0.153 (t 3.96), 56% up days against 47%, 4 of 5 years |

About 40 other readings were looked at beside these two, so chance is a real explanation for either.

## Rules (fixed, hashed into `app_settings['news_leads_shadow_protocol']`)
Code: `src/server/news_leads_shadow.py`, `PROTOCOL`. First session: 2026-12-29.

**A. Falls on results (avoid rule, never a short).** Event: the first NSE results filing of a symbol and period, period end at most 100 days
earlier; a broadcast from 15:30 IST on, or on a closed day, belongs to the next session. The stock's median 20-session traded value is Rs 5 cr or
more and its close-to-close move minus the mean of all such stocks is -3% or lower. Measure: next open to the close 10 sessions after the event,
minus the same mean over all such stocks. Stocks locked at the entry open are left out and counted. No cost: nothing is traded.
- One value per ISO week of entry. Early stop at 30 weeks if the mean is zero or above. Verdict at 80 weeks: pass if below zero with a one-sided
  calibrated Newey-West p under 0.05. Expected about 2029-08, at roughly 30 weeks with an event a year.

**B. Index futures held by domestic institutions (mostly mutual funds).** Signal: change over 5 files in long / (long + short) index futures, client type
DII, from the newest file dated before the entry session. "Rising" is a change above +0.0014994, the median of the 1,225 changes up to
2026-12-24. Measure: NIFTY 50 open to the close 4 sessions later, one window every 5 sessions, so windows do not overlap.
- Early stop at 100 windows if rising is not better than the rest. Verdict at 250 windows: pass if the difference is above zero with a one-sided
  Welch p under 0.05, with 20 windows or more on each side. Expected about 2032-01.

Both sample sizes assume an effect about as large as the study showed. A smaller true effect would probably end as "not shown".

## Check on the code
Replayed read-only from 2025-01-01: falls on results -1.35% (2025, 790 events) and -1.33% (2026, 1,109 events) against the study's -1.3% and
-1.3%; futures +0.57 points a week over 98 windows. That period suggested the rules, so it is a check on the code, not evidence.

## If one passes
A: consider a "do not buy for 10 sessions" caution. B: a separate decision on whether an index trade survives costs. Neither enters the ranker
without its own test. A window is graded once and not recomputed. A changed rule is a new test under a new key.
