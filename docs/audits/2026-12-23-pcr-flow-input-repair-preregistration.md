# AF-20261208-13 and AF-20261206-01: does correcting two inputs harm the models that read them?

Written 2026-12-23, before any result was seen. Every step only reads the database. This is a data correction, so the
question is "no material harm", not "better". Nothing here is evidence of an edge.

Run from the repo root: `backend-python/venv/Scripts/python.exe scripts/research/pcr_flow_input_replay.py <cache-dir>`

## Fixed in advance
- **Arms.** `base`: stored inputs. `pcr`: the row's own same-day `stock_options_oi.pcr` (nearest expiry) where one exists, and a blank
  where `pcr_oi` and `pcr_vol` are both exactly 1.0 without one. `flow`: `fii_10d_net` and `dii_3d_net` rebuilt from the 10 and 3
  sessions strictly before the row's date, wherever a value is stored. `both`: the two together.
- **Panel.** Resolved `technical` signals at the 1-session horizon since 2026-05-18, features from `full_feature_train_sql` and
  `build_features`. All arms come from one load. The run is invalid if any feature outside the PCR and flow families differs.
- **Ensemble stand-in.** LightGBM alone, with the ensemble's own settings (300 trees, depth 4, rate 0.04, 0.8 bagging, balanced
  classes) and label `tb_label`; not the full six-model stack. Expanding walk-forward: five blocks of 15 sessions, two sessions left out
  before each. Three seeds an arm, scores averaged.
- **Primary.** Rank IC per date between the score and the next-open to following-open return, names with Rs 5 cr or more traded that
  day, `both` minus `base`, paired by date. **Pass:** the lower 95% Newey-West bound is above -0.010. **Harm:** the upper bound is
  below 0. Otherwise: not settled. Under 20 test dates: LOW-DATA.
- **Exit-policy stand-in.** LightGBM regression with that model's size (300 trees, depth 3, rate 0.03, 0.8 bagging) in place of
  sklearn's gradient boosting, on best and worst excursion at 1 and 5 sessions. **Pass:** the upper 95% bound of the change in mean
  absolute error is below +0.1 points, that model's own promotion margin. At 5 sessions there are about 15 independent windows: LOW-DATA.
- **Controls.** A random score must have an IC whose 95% interval includes 0. The spread between seeds of `base` is the noise band.
- **Descriptive only.** The `pcr` and `flow` arms, the top-decile return, the score gap between GRID and scan rows, score spread and
  distinct values per date, rank correlation between arms, and the share of model gain on the changed features.

## Limits
- The three retrained arms say how a model trained on corrected history behaves. They do not test an existing model fed corrected inputs.
- One seven-month market period. The sample crosses the 2026-10-06 and 2026-11-06 population changes on both sides of every pair.

## Clarified before any result was seen
- The isolation check first stopped the run on `bull_trifecta`. It is a product that includes `fii_buying_flow`, so it belongs to the flow
  family and was added to the check's list. No other feature differed.
- Grading: `scripts/research/pcr_flow_input_grade.py <cache-dir>`, run after the loader above.

## Result, run 2026-12-23 (196,844 rows, 134 sessions; 75 test sessions, 58,383 liquid rows)
| Test | Change, `both` minus `base` | 95% interval | Frozen verdict |
|---|---|---|---|
| Ensemble stand-in, rank IC (primary) | +0.0138 | +0.0050 to +0.0227 | PASS, no material harm |
| Exit stand-in, 1-session best excursion error | +0.044 points | +0.006 to +0.081 | PASS (margin +0.1), slightly worse |
| Exit stand-in, 1-session worst excursion error | -0.019 points | -0.048 to +0.009 | PASS |
| Exit stand-in, 5-session best / worst excursion error | -0.006 / -0.005 points | -0.025 to +0.012 / -0.022 to +0.013 | PASS on the margin, LOW-DATA |

The random control passed (-0.004 to +0.011). Seed noise was +0.003 to +0.005. Almost all of the IC change came from the flow
correction (+0.0137); the PCR correction alone was +0.0018 (-0.0011 to +0.0047), which is nothing.

**The IC levels in this run are not real.** `base` read +0.100, far above anything this repo has verified. Cause: 37,010 of 149,334
`trendlyne_adv_tech_daily` rows since 2026-09-01 (25%) were captured during or after the next session but dated the session before, and
their pivot distance correlates 0.49 (during) and 0.74 (after) with the return being predicted, against -0.002 for rows captured
before the next open.

**Check added after seeing that result (not pre-registered).** Same run without the Trendlyne and MoneyControl feature group (54
features): `base` IC +0.0043 (p 0.77), `both` +0.0176 (p 0.25), change +0.0132 (+0.0041 to +0.0224). Exit changes: upper bounds at or
below +0.066 points. The verdict is the same. Neither arm has an edge: top-decile excess is about 0 before costs. The MoneyControl
price feed itself was captured before the next open on every row, so the group removed is wider than the leak.

**Descriptive, listed in the frozen rules.** The score-rank gap between GRID and scan rows did not shrink: -0.037 `base`, -0.047 `both`
(-0.047 and -0.061 without the feature group). The corrections are not shown to remove that effect. `fii_3d_net` still mixes the two
windows and was not part of this test. `cs_ranker` and the DL engine also read these inputs and were not measured.
