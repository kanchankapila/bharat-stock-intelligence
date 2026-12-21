---
name: bharat-backtest-runner
description: "Test a factor or signal with this repo's own harnesses and measurement rules."
version: 2.0.0
author: Bharat Stock Intelligence
license: MIT
metadata:
  hermes:
    tags: [bharat, backtest, measurement, validation, factor]
    created_by: "agent"
---

# Bharat backtest runner

Read `.claude/rules/measurement.md` first. It holds the panel spec, the evidence a claim needs, and the ideas already tested. This file only maps a question to
a command. If the two disagree, `measurement.md` is right.

No factor, model or ranking here currently has a proven edge after costs. Expect a new idea to fail, and report that plainly.

## Commands (run in `src/server` with `backend-python/venv`)

| Question | Command |
|---|---|
| Does a stored score order future returns? | `python factor_edge.py --table unified_recommendations_history --scores unified_score --date-col generated_at --entry open` |
| Would a long-only book on a factor pay? | `python factor_backtest.py --factor momentum_12_1 --min-adt 50000000 --cost-bps 25` |
| Does it hold in each regime? | add `--by-regime` |
| Do published calls make money? | `python forward_test_report.py` |
| Does a new blend beat the published one? | `python ranker_challenger_gate.py` |
| Is it significant after the number of things tried? | `signal_eval.py` (`holm`, `benjamini_hochberg`, `deflated_sharpe`) |

`--cost-bps` is per side. `--min-adt` is in rupees. Run any script with `--help` before relying on a flag.

## Order of work

1. Check "Already tested" and "Not testable" in `measurement.md`.
2. Write the hypothesis, universe, entry, cost, horizon and number of tests in `docs/audits/`, before looking at a result.
3. Run it, with a random control through the same code.
4. Record the verdict, including a failure: one line in `measurement.md`, the narrative in `docs/measurement-history.md`.
5. Never change `REGIME_WEIGHTS`. Promotion is an owner decision (`.claude/rules/scoring-authority.md`).

## Point-in-time cautions

`technical_signals` and `unified_signals` are outputs, so do not use them as features for something derived from them. `quant_scores` has no history; use
`quant_scores_history`. Outcome tables are labels.
