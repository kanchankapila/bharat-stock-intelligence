# AF-20261222-10: accuracy before and after renamed companies are counted once

**Status 2026-12-22:** the factor arms ran once on production data at 13:20 to 13:33 IST (summary in the ledger row). All arms run again after that day's price
correction, because the fix gained the retired-spelling rule; the breakout arms have not run yet. That first run took 6 to 7 minutes and up to 8.5 GB an arm.
The script now reads in pieces and skips columns its factors do not use: about 3.4 GB an arm on a made-up database of 3.46 million bars, with
the same results, value for value, as the first version. Start an arm with 5 GB free.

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
