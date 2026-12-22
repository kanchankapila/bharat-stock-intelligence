# AF-20261222-10: accuracy before and after renamed companies are counted once

**Status 2026-12-22: not yet run on production data.** The script was tested on a made-up database only; none of those numbers mean anything about the market.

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
