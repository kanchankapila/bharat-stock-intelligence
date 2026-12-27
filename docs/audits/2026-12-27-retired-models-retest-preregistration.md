# Retired models, retested on corrected data: pre-registration (AF-20261227-23)

Written before any result. A changed definition is a new version, not this one. Owner request, 2026-12-27: check that
nothing was retired only because it was tested on wrong data.

## Why these

| Retired | Reason given | What was wrong with it |
|---|---|---|
| `cs_ranker`, 2026-08-31 | "live CV AUC 0.176, worse than random" | The model is a regressor. 0.176 is its held-out rank correlation (0 is chance), so the reason is false. The holdout was thin, its rows came from before the 2026-09-10 `feature_store` boundary, and its query leaked later sector earnings, so 0.176 is not evidence of an edge either |
| BiLSTM (`dl_engine`), 2026-11-11 | rank IC near 0, purged AUC 0.51 to 0.53, 13.8 GB | `sma200` and `ret_12m_ex1m` were blank for much of the history until 2026-12-27; served scores before 2026-09-13 came from unscaled inputs |
| live-screener ML, 2026-12-20 | live AUC 0.5115 on 19.7 million rows | screener capture missed about half of all memberships before 2026-11-23 |

`online_sgd` (AUC 0.5017) really is a classifier. It is listed for completeness and is not retested first.

## Test 1: `cs_ranker` (primary)

Its own rows, label, features, weights and parameters (`load_cs_training_data`, `build_features`, LGBM settings copied
from `train_cs_ranker`), unchanged. Walk-forward: test sessions from 2026-08-03 in consecutive blocks of 12; training rows
end 21 calendar days before each block. The first blocks train on few rows (July is the first full month). Per test date: Spearman rank correlation (IC)
between the prediction and the return from the next open to the close five sessions later, stocks trading Rs 5 crore or
more a day, no suspect bars, at least 100 stocks.

- **Pass:** mean IC of 0.03 or more, Newey-West t (5 lags) of 2 or more, both halves positive, and 20 or more
  independent 5-session periods. Under 20 the result is LOW-DATA, whichever way it points.
- **When:** about 94 test sessions exist on 2026-12-27, so a run now is an interim reading that decides nothing. The
  verdict is the first run with 100 graded sessions (early January 2027), same script, nothing changed in between.
- **Control:** the same model trained on labels shuffled within each date must read below 0.03.
- **Reported, not deciding:** top-decile return minus the universe, net of 0.50%.

## Test 2: BiLSTM

One purged, date-grouped walk-forward on the corrected `feature_store`, same grading and the same pass rule. It needs
the machine to itself, so it runs on a weekend (first slot 2027-01-02).

## Test 3: live-screener ML

Only sessions from 2026-11-23 on have full membership. Too few today: recheck when 20 independent sessions exist after
a training window that also starts there.

## Decision

A pass puts nothing live. It earns a forward shadow run, graded beside the current ranking. Three models are tested, so
one pass at t 2 is weak evidence on its own. A fail on corrected data closes the model for good, with the right reason.

# Addendum, 2026-12-27 evening: rejected ideas whose inputs were corrected later

Written before any of these results. Ideas checked against every input fix since 2026-12-12; the two below used data that
was later found wrong.

## Test 4: MoneyControl broker Buy calls

The 2026-10-26 reading (20 sessions, excess -1.22%, t -2.6) counted 1,790 rows. Until 2026-12-26 one call was stored
under every broker that had covered the stock (AF-20261226-01). Retest: one row per call (`scid`, `target`,
`entry_date`), flag BUY, stock matched by the stored MoneyControl code, entry at the first open after the posting
date, exit at the close 20 sessions later, 20-day traded value of Rs 5 crore or more on the day before entry, no suspect
bars. Excess is against the equal-weight return of all stocks passing the same filters over the same window.
Calls are averaged per entry week; t is Newey-West with 4 lags over weeks.

- **Pass:** mean weekly excess net of 0.50% above 0, t of 2 or more, both halves positive, 20 or more independent
  20-session periods. Under 20 periods it is LOW-DATA, whichever way it points.
- The per-broker table is dropped: the true broker of the older rows is not stored.

## Test 5: intraday open signals (H1 to H6 of 2026-11-26)

The 15-minute bars behind it were repaired on 2026-12-21 and 2026-12-24 (AF-20261221-05, AF-20261224-91). Rerun of
the original `study.py`, unchanged, over the original dates, so only the data differs. It keeps its own rules.

## Results

**Test 4, 2026-12-27: LOW-DATA (7.8 independent periods), no sign of an edge.** 1,347 calls, 1,179 graded over 33 entry
weeks (2026-04-13 to 2026-11-27): weekly excess -0.07% before costs (t -0.10; halves +0.02 and -0.15), -0.57% after
costs (t -0.85); median call -0.78%. The verdict "no edge" stays; "-1.22%, t -2.6" does not and is withdrawn. The
period also differs from October's, so how much of the change the duplicates explain was not separated.

**Test 1, interim, 2026-12-27: LOW-DATA (94 sessions, 18.8 independent), no sign of an edge.** Rank IC +0.0104 (t 0.54; halves
+0.007 and +0.014); the same model trained on shuffled labels reads +0.0129 (t 1.16). Top tenth after costs -0.04% per 5
sessions (t -0.10). The verdict waits for 100 graded sessions, early January.

**Test 5, 2026-12-27: all six still fail.** Same script, sessions cut at 2026-11-26 (`intraday_rerun.py`, `.txt`), 103 sessions,
239,689 symbol-days (219,941 then). No signal clears costs in either group, as before. H3 (both groups) and H4 (wide group) keep
an order without a profit. H5, distance from VWAP at 10:15, loses the order it showed: IC -0.083 (t -4.0) becomes +0.020
(t 1.9) in F&O names and -0.075 (t -7.6) becomes -0.015 (t -2.6) in the wide group, so most of it was bad bars. H6 grades 19 and
33 days instead of 34 and 59; why was not examined.
