# Closed-at-the-high follow-through forward arm: pre-registration (AF-20261217-12)

Written 2026-12-17, before any forward session exists (the latest bhavcopy row in the database when the rules were
written was 2026-12-16). Research only: it changes no score, weight, published call or entry.

Amendment, 2026-12-17 about 21:00 IST, before the first `--persist` and before any D+1 outcome existed (the
2026-12-17 bhavcopy was loaded): the grading wait and the union session calendar below were added so a bhavcopy
day not yet loaded cannot be graded as a two-night hold. It changes when a session is graded, not how. The
snapshot is also rebuilt at 07:50 IST by the pre-open job, because NSE usually publishes after the evening run.

## Question
Owner question (2026-12-17): from which stocks made a high on which day, is there a pattern that predicts the next
day's move? A next-day event study over every EQ stock, 2021-01-01..2026-12-16 (research/out/af-20261217-12/), answered
it mostly in the negative and left one exploratory lead. This arm asks whether that lead holds on data nobody had
seen when the rule was written.

## What the study found (in-sample; read before the forward numbers)
Pre-registered grid, entry at the D+1 open, excess over the same-day equal-weight universe (ADT >= Rs 5 cr), t over
dates, Bonferroni over 10 cells: every "made a high" event (new 20-day, 52-week and all-time high, split by a close in
the top 10% of the range; 52-week high with a volume surge or rising delivery; top-20 gainer of the day) was slightly
NEGATIVE the next day, -0.1% to -0.2% open to close. Five cells passed the Bonferroni bar on the negative side, none at
ADT >= Rs 25 cr, and none is tradeable after costs. The share of stocks at 52-week highs did not predict the next day
(Spearman -0.04, t -1.38, 1,225 dates). This repeats the record's 1-day mean-reversion finding.

The lead, found AFTER looking (about 16 cuts were examined, so a Bonferroni-style bar is |t| about 3.2): a stock that
closes at its high on a gain of at least 4.95%, bought at the next open when that open is less than 4.9% up, sold at
the open after.

| ADT | events | event-days | gross excess vs universe | net of 0.30% minus NIFTY 50 | hit rate after cost |
|---|---|---|---|---|---|
| Rs 25 cr+ | 1,206 | 586 | +0.679% (t 3.86) | +0.394% (t 2.14) | 52.9% |
| Rs 5 cr+ | 2,780 | 904 | +0.494% (t 3.03) | +0.229% (t 1.37) | 52.7% |

Rs 25 cr+, by year (gross vs universe): 2022 +1.02, 2023 +0.53, 2024 +0.83, 2025 +0.46, 2026 +0.57. Winsorised at
1/99%: +0.661% (t 3.85). Without the 10 symbols contributing most: +0.485% (t 2.70). The gain sits in the D+1 close ->
D+2 open overnight, not in the D+1 session (open to close +0.07%). An earlier figure of +0.92% was discarded: it
filtered on D+1's own high and low, which are not known at the open.

## Honest power statement
At Rs 25 cr+ the in-sample net excess (after 0.30%, vs the universe) is about +0.38% per event-day with a standard
deviation of about 4.3%. Expected t is 0.38 / 4.3 x sqrt(n): t 1.96 needs about 485 event-days, 80% power needs about
990. Events fell on 586 of 1,225 sessions, about 118 event-days a year, so **a verdict needs about four years even if
the in-sample effect holds in full**, and in-sample effects usually shrink. Sixty trading days give about 29
event-days and an expected t of about 0.5: they decide nothing. (An earlier message to the owner said "judge after
about 60 trading days"; that was wrong and is withdrawn here.) This arm can retire a null in about a year; it cannot
confirm an edge quickly.

## Frozen rules (the code hashes them into `app_settings['closed_at_high_shadow_protocol']`)
- Source: `nse_universe_history`, series EQ. The session calendar is every date with at least 1,000 EQ rows in the
  bhavcopy or at least 1,000 clean bars in `stock_ohlcv`, so a bhavcopy day not yet loaded is a hole, not a skipped
  session.
- Start: signal sessions on or after 2026-12-17.
- Event on day D: at least 250 prior EQ rows for the symbol; |close/prev_close - 1| <= 35%; close >= high; and
  close/prev_close - 1 >= 4.95%. ADT = mean `turnover_lacs` over the 20 prior rows (minimum 15), excluding D;
  events need ADT >= Rs 5 cr; the primary tier is ADT >= Rs 25 cr.
- D+1 and D+2 must be the symbol's next two sessions; the D+1 return and D+1 open-to-close must be within 35%.
- Entry: the D+1 open, only when D+1 open / D+1 prev_close - 1 < 4.9%. A larger gap is "skipped", a missing or
  invalid D+1 bar is "unpriced", a missing D+2 bar is "unpriced_exit". None of them is recorded as zero.
- Trade return: (D+1 close / D+1 open) x (D+2 open / D+2 prev_close) - 1. Using NSE's own prev_close keeps a split
  or bonus on D+2 from faking a return.
- Benchmark: the same-session equal-weight mean of that return over every row with 250+ prior rows, a valid D, ADT
  >= Rs 5 cr and a valid D+1 bar (exactly the study's universe).
- Daily figure per tier: mean(trade return - 0.30%) over entered trades minus the benchmark. Event-days are the unit.
- A session is graded once, when the bhavcopy holds D, D+1 and D+2, and stored; later runs never recompute it. If a
  bhavcopy day is still missing 12 sessions later (the fetcher refills within 14 days), the session is graded with
  the missing bar counted as unpriced, never as a longer hold.

## Verdict
- **Primary:** Rs 25 cr+ tier, two-sided t over event-days (n - 1 df), alpha 0.05.
- **Retire** at 120 event-days if the mean is not above zero.
- **Verdict** on the first 500 event-days: PASS only if p < 0.05 AND the mean is above zero AND the mean net-minus-
  NIFTY 50 (same D+1 -> D+2 open window) is above zero AND at least half of the calendar years holding 30+
  event-days are positive. Otherwise NOT SHOWN, which means "not shown", never "no edge".
- Descriptive only, never part of the verdict: the Rs 5 cr+ tier, gross excess, net minus NIFTY 50 before the verdict.

## What a later reader must not do
Do not change a threshold, the cost, the benchmark or the tiers after forward sessions exist: a changed rule is a new
arm (`ProtocolDrift`, exit 2). Do not quote the in-sample table as an edge; it is the hypothesis. Do not size real
money on this list before a PASS.

## Amendment, 2026-12-28: splits on the exit day
NSE's file keeps the raw previous close on a split or bonus day, so `D+2 open / D+2 prev_close` read a 1:1 bonus as -50% (AF-20261228-12).
- The previous close is now multiplied by the factor recorded in `ohlcv_adjustment_factors` when that lands nearer the open. An exit-day opening jump beyond 35% with no recorded factor is unpriced.
- This is a data correction made while the test is running, a judgement. The rule, costs and pass bar are unchanged, and so is the protocol hash.
- Sessions already graded (2026-12-17, 18, 21, 22) stay as stored, as the frozen rule says. Two of them compare with an average that is about 0.1 point too low because of BOSCHLTD and SBCL; no entered trade was affected.
