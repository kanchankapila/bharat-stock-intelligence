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
