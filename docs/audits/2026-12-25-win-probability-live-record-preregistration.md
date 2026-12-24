# AF-20261223-42: was the live ensemble's track record inflated by next-session values?

Written 2026-12-25, before any return was read for this comparison. Read-only. Only score write times had been looked at.

The promotion gate keeps model 437 because `factor_edge_history` reads `win_probability` as USABLE (open entry, 5 sessions, rank IC
0.0450, p 0.024, run 2026-12-20). A score can only have seen the next session if its last write came after that session opened.

Run: `backend-python/venv/Scripts/python.exe scripts/research/win_probability_live_record.py`

## Fixed in advance
- **Measure.** `factor_edge.py`'s own functions, unchanged: open entry, horizons 1, 5 and 21, its verdict rule.
- **Panel.** `technical_signals.win_probability`, sessions up to 2026-12-18.
- **Arms.** `stored`: every row. `no_late`: rows known to be written at or after 09:15 IST of the next session removed. `proven`: only rows
  whose `win_probability_scored_at` is before that time. `unknown`: rows with no write time (May to August 2026). `current`: rows scored
  since model 437 was trained (2026-12-08 20:07 UTC).
- **Answer.** Inflated by late writes if `no_late` loses the USABLE verdict at 5 sessions, or its IC falls by 0.01 or more. The record is
  **not proven clean** if `proven` is not USABLE at 5 sessions. `proven` also covers a shorter period than `stored`, so a lower figure there
  shows that the evidence is missing, not that a leak caused it.
- `current` is expected to be far too short for a verdict and is reported only for its size.
