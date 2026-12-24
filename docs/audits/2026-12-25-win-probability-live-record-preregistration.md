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

## Results (2026-12-25; 253,502 scored rows, 134 sessions)

The first run was void: `db_compat` rows are keyed by column name, so a renamed column read as empty and every row landed in `unknown`. The
script was fixed and now stops if no write time is read. No rule changed.

| Arm | Sessions | IC, 1 session | IC, 5 sessions (p) | Verdict at 5 |
|---|---|---|---|---|
| stored | 134 | +0.0099 | +0.0457 (0.021) | USABLE |
| no_late | 132 | +0.0099 | +0.0463 (0.017) | USABLE |
| proven | 84 | -0.0006 | +0.0291 (0.053) | LOW-DATA (16.2 effective) |
| unknown | 50 | +0.0268 | +0.0724 (0.118) | LOW-DATA (10.0 effective) |
| current | 8 | +0.0167 | +0.0473 | LOW-DATA (1.2 effective) |

- **Inflated by late writes: no.** Removing them does not lower the reading.
- **Proven clean: no.** The USABLE verdict needs the undated May to August rows, mostly July (IC +0.0971).
- Seen afterwards, not part of the rules: the record covers every model promoted since May, and only 8 sessions belong to model 437. The
  gate's message "rank_ic=0.0475, 132 dates" joins the 21-session IC to the 1-session date count, because `live_edge_verdict` takes the
  maximum of each column separately; the reading that earned USABLE is 0.0450 over 128 dates.
