# AF-20261223-42: what do the models look like without the next session's Trendlyne values?

Written 2026-12-23, before this comparison was run. Read-only. It is a removal of look-ahead, so a fall in measured skill is expected and
is not a reason to keep the values. An earlier replay the same day already showed the leak: IC about 0.10 with these features and
0.004 without the wider vendor group.

Run: `backend-python/venv/Scripts/python.exe scripts/research/trendlyne_lookahead_replay.py <cache-dir>`

## Fixed in advance
- **Arms.** `stored`: as in production. `clean`: the values `scripts/repair/blank_late_captured_trendlyne.py` would blank are blank, using
  that script's own rules.
- **Panel.** Resolved `technical` signals at 1 session since 2026-05-18, features from `full_feature_train_sql` and `build_features`.
- **Test 1, is the leak gone?** Per-date rank IC of `pivot_dist_pct_tl` with the next-open to following-open return, names with Rs 5 cr or
  more traded, on rows where the value is not blank. **Pass:** the 95% Newey-West interval includes 0 in `clean`.
- **Test 2, what is left of the model?** LightGBM with the ensemble's settings, five blocks of 15 sessions walk-forward, two sessions left
  out, three seeds. Reported: IC of each arm and the paired difference. No pass mark.
- **Exit model.** LightGBM stand-in, change in mean absolute error at 1 session. Reported only.
- Any other vendor feature whose IC is above 0.05 against the first session and under a third of that against the second is listed as a suspect.

## Results (2026-12-23; 196,844 rows, 59,088 of them touched by the clean-up)

- **Test 1: FAIL as frozen.** `pivot_dist_pct_tl` IC is +0.1300 (95% +0.1077 to +0.1523) in `stored` and -0.0305 (-0.0496 to -0.0113,
  76 dates) in `clean`. The interval excludes 0.
- **Test 2.** Stand-in model IC +0.0952 (+0.0577 to +0.1326) in `stored`, -0.0052 (-0.0331 to +0.0228) in `clean`; paired difference
  -0.1003 (-0.1291 to -0.0716), 75 dates. The model's apparent skill in this replay came from these values.
- **Exit model.** Error at 1 session: upside 1.987 to 2.009 points (+0.0220, +0.0052 to +0.0388), downside 1.638 to 1.635 (-0.0032,
  -0.0202 to +0.0138).
- **Suspects.** None. The only other feature above 0.05 is `delivery_pct` (0.062, then 0.032), which does not meet the rule.

### Judgement added after the results, not part of the frozen rules

The Test 1 pass mark was wrong: it assumed an honest pivot distance carries no signal. The same measure built from our own `stock_ohlcv`
bars, which cannot carry this leak, gives on the same dates:

| Rows | Vendor value | Own bars, same-day pivot | Own bars, prior-day pivot |
|---|---|---|---|
| Kept (44,022) | -0.0305 | -0.0350 | -0.0415 |
| Blanked (12,406) | +0.6085 | -0.0521 | -0.0590 |

So the small negative reading on kept rows is ordinary next-day reversal, before costs, and not leftover look-ahead. This is one check run
after seeing the failure; it is not evidence of a tradeable effect.
