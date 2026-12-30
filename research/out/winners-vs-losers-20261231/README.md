# Buys that reached their target against the rest (31 December 2026)

Owner page: `docs/audits/2026-12-31-winners-vs-losers.md`. Rules: `docs/audits/2026-12-31-winners-vs-losers-preregistration.md`.

- `study.py`: positions from `plan_ledger`, 63 facts on our Buys (one, the engine count, never varied); the 53 of them that exist for every stock also on stocks not picked the same days and on all liquid stocks from 2022. `placebo.txt` (shuffled) and `output.txt` (real, run once).
- `describe.py`, `output-describe.txt`: plain figures for the page, written after the result.

Not in the repository: the price cache (`research/out/news-combinations-20261228/panel.py` rebuilds it) and the positions file (`study.py --pull`).
"All liquid" in `output.txt` counts each day once, so its target rate for our Buys (12.5%) differs from the plain share (10.4%).
