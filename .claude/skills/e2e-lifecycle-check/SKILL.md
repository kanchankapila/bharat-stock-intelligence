---
name: e2e-lifecycle-check
description: Run one end-to-end lifecycle check over 10 real stocks (default, the day's top movers inside the tradeable universe) — every scoring engine, the ML ensemble, the track-record advisory, the reward engine, outcome resolution and the canonical ranker — and report per-stage PASS/FAIL plus the final Buy/Sell/Hold for each name. Use when asked to "run an end-to-end test", "check the whole pipeline works", "smoke-test the scoring/ML stack", "does the system still produce recommendations", or after a deploy/restart/migration that touched the scoring or ML path.
---

# End-to-end lifecycle check

Keep execution within the current request: verification is read-only by default. A FAIL
does not authorize remediation, production writes, migrations, restarts or deployment.
The fix-and-rerun handoff below applies only when implementation is authorized; otherwise
report the first traced cause and the required next action without claiming it is repaired.

One command, from the repo root, ~2–4 minutes:

```powershell
backend-python/venv/Scripts/python.exe src/server/e2e_lifecycle_check.py --n 10
```
(macOS/Linux: `backend-python/venv/bin/python`.)

Exit 0 = PASS, exit 1 = FAIL. `--json out.json` writes the full report. Use the venv, not bare
`python` — that is a different install with a different sklearn.

## What the pass condition actually is — read this before quoting a green run

**"It printed Buy/Sell/Hold" is NOT the pass condition, deliberately.** On 2026-08-17 one
missing advisory table made `unified_ranker.run()` classify the **entire universe as Hold and
exit 0** (`bugs-data-layer.md`, the `except Exception: pass` / aborted-transaction entry). Hold
is a valid label, so any check that stops at "we got a label" reports green on exactly that
failure.

The verdict is **per stage, on three axes**, because each catches a failure the others read as
healthy:

| Axis | Reading | Verdict |
|---|---|---|
| **alive** | map empty universe-wide, or collapsed below 100 symbols | **FAIL** |
| **alive** | `_degraded_count` rose — a getter swallowed an exception and still returned data | **FAIL** |
| **fresh** | newest row older than the stage's tolerance (daily tables 5d, reward weights 10d) | **FAIL** |
| **coverage** | symbol absent from a live, fresh stage | reported, **not fatal** |

Freshness is not decoration: `COUNT(*) > 0` only asks "did this table ever have a row", so a
pipeline dead for a month passes it and still prints Buy/Sell/Hold for all 10 names — the "a
fresh table is not a delivered feature" class, inverted. Coverage is separated from aliveness
because a live stage legitimately has no row for every name; collapsing the two makes the check
useless in both directions.

**This is a plumbing check, not an edge check.** A green run says every stage produced current
values. It says nothing about whether they predict anything: no output here has a proven edge after
costs (`.claude/rules/measurement.md`, "Current state of the edge"). Never cite a PASS here as evidence of accuracy.

**When a stage reports an outcome or accuracy number, read the instrument before the number.**
- The outcome/grading stages are graders. Confirm every label tier maps to a direction (both
  `strong` tiers, not one) and that their buckets sum to the population.
- Read an excess return only after the same benchmark gives about zero for the neutral bucket. A
  mean-vs-median or all-universe benchmark manufactures "edge" for every bucket.
- A null reading over a short panel is LOW-DATA (independent windows ≈ dates ÷ horizon), not "no
  edge". Say which, and name a deeper table for the same measurement if one exists.

## What it covers (27 stages)

Calls `unified_ranker.py`'s **own** getters rather than reimplementing their SQL (a test that
reimplements the logic under test passes against the unfixed source):

- **8 blended engines** — ml, cs, confluence, technical, dl, breakout, smart_money, screener
  (`cs` and `dl` report as disabled SKIP stages; DL inference was retired 2026-11-11, AF-20261111-01)
- **ML** — `win_probability` (ml_ensemble), `feature_store`, `engine_composite_scores`
- **Track-record advisory** — `_get_rl_gate_map` / `_passes_rl_gate` per symbol over
  `recommendation_log`; advisory since 2026-10-05, it flags but excludes no one. The `rl_q_table` /
  `rl_episodes` stages went with `rl_agent.py` (removed 2026-08-31, tables dropped)
- **Reward engine** — `signal_type_weights`, `signal_source_weights`
- **Outcome resolution** — `signal_outcomes`, `signal_excursions.tb_label`
- **Other scoring authorities** — `stock_scores` (scoring_engine), `quant_scores`, multi-factor,
  `unified_signals`, event triggers
- **Canonical output** — `unified_recommendations` classification / conviction / score

Symbol selection is the day's biggest movers **inside `_restrict_to_tradeable_universe`**, with
`is_suspect` excluded and a turnover floor. Raw top movers are illiquid microcaps the ranker
correctly refuses to rank, so selecting that way self-selects names that "fail" for reasons that
are the pipeline working as designed. `--symbols RELIANCE,INFY` overrides.

## Not covered — say so rather than implying otherwise

- **No training paths.** `dl_engine` is retired (AF-20261111-01) and its training took ~10h; `ml_ensemble --train --tune`
  is hours. This checks that trained models are *producing*, not that they retrain.
- **`quant_scores` is written by `quantScoringService.ts`.** A Python trace verifies the row,
  it can never produce it.
- **No engine takes `--symbols`**, so "run the lifecycle for 10 stocks" is universe-wide or
  nothing. Default is a read-only trace of what the scheduled pipeline already produced.
  `--run-ranker` re-runs `unified_ranker.py` first — a **production write** (it appends a
  snapshot to `unified_recommendations_history`), which is why it is opt-in; a non-zero exit
  from it is itself a FAIL.

## Supplementary producer-to-reader contracts

When enum/API filters or aliases cross a producer-reader boundary, or a populated stage
serves an unexpectedly empty result, load the sibling `../audit-loop/SKILL.md`, section
`## Contract checks — producer to public reader`. Follow its private-schema, producer-shaped
fixtures and boundary controls through the actual public readers, plus the read-only live
cross-check; do not duplicate that checklist or reimplement the readers' SQL.
Resolve the sibling relative to this skill directory in the same installation/staging set;
do not silently combine staged guidance with an older live shared checklist.

`e2e_lifecycle_check.py` does **not** currently automate these supplementary probes. Report
their evidence or omissions beside the stage verdicts; a lifecycle PASS alone does not certify
reader mappings. This remains a read-only **plumbing** check, never a model-edge gate. Do not
use `--run-ranker` merely to test an enum; production writes require separate authorization.

## Reading a FAIL

- **Many stages failing together is usually ONE cause** — an aborted transaction poisons every
  later query on the connection, or one upstream table is missing. Fix the first failure listed
  and re-run; the script says this too.
- `DEGRADED` prints the getter's own swallowed error next to the stage. That message is the
  diagnosis; start there, not with the stage name.
- A single stage failing right after a slow run is worth one re-run before investigating —
  `_get_confluence_scores` alone takes ~15s over `confluence_signals`' 4.5M rows, and heavy DB
  contention has made it degrade once. The script's `statement_timeout` is 180s for that reason.
- `input:event_triggers` reporting `date=<older> (NOT <session>)` is normal, not a failure:
  `event_triggers.py` runs inside ml-daily-ops (6:50 PM IST), so a check run before that reads the
  previous session's triggers. It only fails if the table has nothing within 5 days at any date.
- Coverage gaps concentrate on names with no `technical_signals` row (the daily grid did not
  reach them). That is a data-coverage question for `backfill_technical_features.py`, not a
  broken stage.

## After a FAIL

Do not stop at reporting it — the `audit-loop` skill applies. Trace the first failing stage
against live data (`measurement.md`'s reverse-engineering rule), fix it, re-run this check, and
only then call it closed.

## Maintaining this

The verdict logic lives in one pure function, `stage_verdict()`, pinned by
`src/server/tests/test_e2e_lifecycle_check.py` (no DB, negative-controlled: deleting the degraded
and stale branches fails tests there). Change the tolerances there, not inline.
