# Do stocks react to the news n8n reads? (2026-12-28)

Protocol: `PREREG.md` (frozen before any return). Output: `output.txt`, `results.json`. After-the-fact checks: `followup.py`, `followup-output.txt`.
Data: 2026-08-12 to 2026-12-24, 91 sessions, stocks trading Rs 5 crore or more a day. Event data stays out of the repository.
Correction: the first run let 49 rumour-verification filings into the headline sample against amendment 8. Re-run without them; no verdict changed.

## Answers

| Question | Reading |
|---|---|
| How many rose? | 6,394 stock-sessions with a major filing: 47% rose, 51% beat the median stock by that session's close. A coin toss |
| How many showed a visible effect? | 13.2%, against 4.2% on matched days without a major filing: about 9 in 100 more. 54% of the visible ones were up |
| How long did it take? | In market hours, 62% of the visible ones showed in the 15-minute bar holding the filing, 77% by the next bar. Overnight filings: 69% in the first 15 minutes of trading. Moves stay larger than normal for about two hours and are near normal by day 2 |
| Which news? | Board outcomes (mostly results) 35% visible, capacity 21%, orders 16% |
| How big are results? | 21% of board outcomes moved the stock 5% or more against the market by the close: 12% fell, 9% rose |

## Best use

1. **Risk and context on stocks already held or picked, not a buy trigger.** No buying rule below made money after costs.
2. **Results dates matter most.** The results-due warning comes before the move; the filing alert comes after most of it.
3. **Do not buy an overnight order win at the open** (after the fact: -0.65% gross that session, t -3.99, 271 events; in-session order wins are flat, +0.04%).
4. **Broker buy-call alerts are information only.**
5. **Newspaper headlines mostly follow the move.** Bars are already 1.65 to 1.83 times normal in the hour before the headline, and shrink after it.

## If n8n were the only news source

It cannot be, as built. "News on current picks" reads this site's own routes, so it goes silent without them. n8n fetches no NSE filings itself and writes nothing to the database.
`unified_ranker.py`, `intraday_ranker.py`, `early_hours_predictor.py`, `movement_predictor.py`, `ml_ensemble.py`, `feature_engineering.py`, `scoring_engine.py`,
`technicalSignalsService.ts`, `planGuard.ts` (bad-news alerts) and the chatbot read the news tables and would get nothing new.

Share of 2,052 large moves (5% or more, and the stock's largest in 20 sessions) with an item tagged to the stock since the previous close:

| Source | Large moves | Other days |
|---|---|---|
| Everything stored (NSE filings, single-stock headlines) | 49% | 35% |
| NSE filings | 40% | 25% |
| Newspapers n8n reads directly | 18% | 5% |

18% probably understates n8n: its Google searches are missing, and two of its papers were stored only from 23-24 December. BSE filings add nothing to the 49%.

## Primary tests, 3 sessions, reader's entry, |t| >= 2.58 (30 windows or fewer)

| Test | Events | Gross | Net | Verdict |
|---|---|---|---|---|
| P1 order wins, buy | 405 | -0.66% (t -2.40) | -0.98% (t -3.58) | failed |
| P2 visibly up, buy | 490 | -0.27% (t -0.85) | -0.60% (t -1.86) | failed |
| P3 visibly down, keeps falling | 429 | -0.71% (t -2.43) | no cost | failed, just under the bar |
| P4 picks with a filing minus picks without (all TOP names, broader than n8n's 60) | 836 | -0.25% (t -1.55) | no cost | failed |
| P5 broker buy-call headlines (proxy: the site's stored copies), buy | 797 | +0.07% (t +0.47) | -0.26% (t -1.75) | failed |

Harness: random stocks, same dates and bars, +0.04% gross (t 0.81), -0.29% net (t -6.10), so a net t is mostly the cost; judge P1 by its gross figure.
P4 at 10 sessions is strongly positive on 8 windows, one of 20 secondary readings: LOW-DATA, not a finding.

## Alert list

**Frozen rule:** 12 kinds fail it, 52% of filings by kind. Strength of evidence differs:

| Evidence | Kinds |
|---|---|
| Interval excludes a 5-point effect | fund raising (+1.6, -0.8 to +4.0), start of production (-7.0, -15.8 to +1.7) |
| Effect not shown, but not ruled out | litigation, credit rating revision, sale or disposal, director resignation, auditor change, scheme of arrangement, record date updates |
| Small effect, under 5 points | board meeting intimation (+3.3), actions taken (+4.99, missed by 0.01) |
| Large effect on 15 dates, interval touches 0 | monthly business updates (+25.6) |

**Judgement after the results, separate from the rule:** keep board meeting intimation (it gives the results date) and monthly business updates. That drops 10 kinds, 37%.
Record date, dividend and acquisition pass mainly because they arrive with a board outcome.

## Limits

One 4.5-month market. A 15-minute bar includes minutes before the filing. Arrival is assumed 20 minutes after publication: the median feed delay was 9.7 minutes in
August and September, plus 7 for n8n's schedule. The true time has not been stored since 2026-09-24 (`fetched_at` is rewritten).
