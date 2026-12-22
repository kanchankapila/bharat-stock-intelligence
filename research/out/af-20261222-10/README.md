# AF-20261222-10: accuracy before and after renamed companies are counted once

**Result (production data to 2026-12-21, run 2026-12-23 04:03 to 04:50 IST): nothing moved by the bar fixed beforehand.** `stock_ohlcv`
totals were identical before and after the runs (2,885,256 rows). They were taken before the 1,611 official-price replacements that followed.
23,251 of 2,869,884 bars removed: 19,354 under 21 old tickers, the rest under retired spellings.

| Breakout classifier AUC | Rows | Out of fold | Held out | Held out, per date | Lift |
|---|---|---|---|---|---|
| before | 926,747 | 0.6026 | 0.6520 | 0.6207 | 1.51x |
| after | 922,412 | 0.6026 | 0.6522 | 0.6207 | 1.50x |
| control 1 | 920,969 | 0.6026 | 0.6521 | 0.6201 | 1.51x |
| control 2 | 919,929 | 0.6029 | 0.6516 | 0.6194 | 1.51x |
| control 3 | 920,800 | 0.6027 | 0.6526 | 0.6201 | 1.51x |

Per-date figures are on the rows common to all arms.

| Net excess, % per 21 sessions | Before (t) | After (t) | Change (t) |
|---|---|---|---|
| momentum 12-1, Rs 5 cr, 0.30% cost | +0.961 (1.87) | +0.944 (1.84) | -0.017 (-0.87) |
| momentum 12-1, Rs 5 cr, 0.50% | +0.887 (1.73) | +0.869 (1.69) | -0.017 (-0.86) |
| momentum 12-1, Rs 1 cr, 0.30% | +1.338 (2.65) | +1.380 (2.77) | +0.042 (0.87) |
| momentum 12-1, Rs 1 cr, 0.50% | +1.268 (2.51) | +1.310 (2.63) | +0.042 (0.87) |
| book to price, Rs 5 cr, 0.30% | +0.559 (1.38) | +0.531 (1.31) | -0.028 (-1.39) |
| book to price, Rs 5 cr, 0.50% | +0.507 (1.25) | +0.479 (1.18) | -0.028 (-1.38) |
| book to price, Rs 1 cr, 0.30% | +0.729 (1.81) | +0.662 (1.68) | -0.066 (-2.40) |
| book to price, Rs 1 cr, 0.50% | +0.674 (1.67) | +0.608 (1.54) | -0.066 (-2.39) |
| random control, Rs 5 cr, 0.50% | -0.445 (-2.08) | -0.500 (-2.34) | -0.055 (-1.71) |
| random control, Rs 1 cr, 0.50% | -0.679 (-3.19) | -0.664 (-3.10) | +0.015 (0.41) |

An arm took about a minute and peaked at 1.7 to 2.8 GB. The first version of the script needed 8.5 GB; this one reads in pieces and gave
the same results, value for value, on made-up data.

Run it on the machine that holds the production database, outside market hours and the evening chain, from a separate checkout so that
nothing scheduled picks up the change (scripts that jobs spawn are read fresh from the main checkout):

```powershell
cd D:\Github\bharat-stock-intelligence
git fetch origin claude/project-thread-1nnoda
git worktree add --detach ..\bsi-af-20261222-10 origin/claude/project-thread-1nnoda
backend-python\venv\Scripts\python.exe ..\bsi-af-20261222-10\research\out\af-20261222-10\compare_dedup.py run --repo ..\bsi-af-20261222-10 --env .env --out ..\bsi-af-20261222-10\research\out\af-20261222-10\run
```

It reads only: each session is opened with `default_transaction_read_only=on` and the script stops if that is not in force. It never writes a
model file. Arms run one at a time, and a rerun continues after the last finished arm. The tables are in `run/report.md`.

The protocol (factors, floors, costs, placebo arms, and what counts as "moved") is in the script's docstring and was fixed before any production
result was seen. Limits: the harness floor is the 20-day mean traded value, not the trailing median of the panel spec, and it applies no price
floor, so compare the arms with each other and not with other studies.
