# Combined reversal + delivery forward shadow arm: pre-registration (AF-20261203-01)

Written 2026-12-03 before any cohort exists. Research only: it changes no score, weight, published call or entry.

## Question
Does the book that R7 (`docs/audits/2026-12-02-retest-preregistration.md`) found net-positive in-sample (+0.15% per
5 sessions, t 1.72, Holm p 0.08, FAIL) earn a positive net excess over the equal-weight liquid universe on data nobody
had seen when the rules were written?

## Honest power statement (read this before the results)
R7's per-cohort standard deviation of net excess is about 1.06%. With a true net excess equal to R7's in-sample +0.15%:
expected t is 1.0 at 52 cohorts and 1.7 at 150, so power at the verdict bar is about 20% at 150 cohorts; 80% power needs
about 390 cohorts (7.5 years). In-sample effects shrink out of sample, so the real power is lower. With a true
+0.30% the power at 150 cohorts is 82%. **So this arm can confirm a large effect or retire a null early; a non-pass means
"not shown", never "no edge".** The owner chose to run it anyway (2026-12-03).

## Frozen rules (the code hashes them into `app_settings['combo_reversal_shadow_protocol']`)
- Start: first session on or after 2026-12-04. Cohorts form at the close of every 5th session from there.
- Universe per session: ADT (20-session median of close x volume, Rs cr) >= 10, close >= 20, `is_suspect` = 0, sessions
  with at least 1,000 priced symbols; sector from `nse_stocks` (a sector needs >= 5 eligible names for rel5).
- Signals at the formation close: `rel5` = 5-session close return minus the median of its sector (lower is better);
  `dtrend` = mean `nse_universe_history.deliv_pct` over 5 sessions minus over 20 (higher is better).
- Score = mean of per-session percentile ranks of (-rel5) and dtrend, both required.
- Entry = next session open; exit = open 5 sessions after entry. Excess = book mean minus the equal-weight mean of
  all eligible names with a return over the same window.
- Arms (long the top decile): **A** rebuilt every cohort; **B** names already held stay while inside the top 30%;
  **C** = A on the score neutralised by sector, log ADT and 20-session volatility.
- Cost: 0.30% round trip charged on the share of the book that changed (the first cohort is a full build).
- A cohort is graded once, when its exit open exists, and stored; later runs never recompute it.
- A formation session on which no eligible name has both signals (for example a day missing from the bhavcopy
  source) is recorded as `no_signal` and excluded from every statistic and from the sample counts; the next cohort's
  turnover is measured against the last graded book.

## Looks and verdict
- **At 52 graded cohorts (about 1 year): futility look only,** on exactly the first 52. An arm whose mean net excess
  over them is <= 0 is RETIRED for good. Nothing else is concluded.
- **At 150 graded cohorts: the one verdict,** on exactly the first 150 (later cohorts are still reported, never used).
  Plain two-sided t (n-1 df) on the disjoint cohorts, Holm at 5% over A, B, C (retired arms stay in the family). An arm
  PASSES only if Holm holds AND its mean net excess > 0 AND it is positive in at least half of the calendar years that
  hold >= 10 cohorts.
- Below 52: reported as LOW-DATA. No look, no tuning, no weight or score change from any reading; a pass would only
  justify a separately pre-registered proposal to the owner.
- The in-sample window (through 2026-12-01, R6/R7) is closed: no variant is tried on it and called evidence.
