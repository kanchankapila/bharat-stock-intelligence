---
name: bharat-model-promotion
description: "Check a model or ranker change against this repo's real promotion gates."
version: 2.0.0
author: Bharat Stock Intelligence
license: MIT
metadata:
  hermes:
    tags: [bharat, ml, promotion, gate, model, validation]
    created_by: "agent"
---

# Bharat model promotion

The gates live in code. This file says where, and what must not be done by hand. Rules: `.claude/rules/ml-model-bugs.md` and
`.claude/rules/measurement.md`.

| What changes | Gate | Who decides |
|---|---|---|
| ML ensemble and other trained models | `src/server/model_promotion.py`, run by the retrain job | the gate, then the owner for an override |
| Ranker weights or blend | `src/server/ranker_challenger_gate.py` (frozen protocol) | the owner, recorded in `docs/audit-findings.md` |
| A factor or setup | the four steps in `measurement.md`, "What counts as an edge" | the owner |

## Rules

- **A cross-validated AUC is not evidence of an edge.** The active ensemble's is about 0.54, and its score is too flat to reach the published ranking.
- Do not write to `model_registry` by hand, and do not switch the active model with SQL. This database is production.
- Do not reschedule retired models without a new measurement: the BiLSTM (`dl_engine.py`), `online_learner.py`, `cs_ranker.py`, `pead_model.py`. The Q-learning agent was
  deleted on 2026-08-31.
- A higher held-out score with a worse live result means the validation is wrong. Look for overlapping labels, folds split by row instead of by date, and features stamped after the event.

## Reading the current state (read-only)

```sql
SELECT id, model_name, model_version, trained_at, cv_roc_auc, test_roc_auc, horizon_days, notes
FROM model_registry WHERE is_active = 1 ORDER BY trained_at DESC;
```

Quote what this returns, with the date. Do not copy model metrics into a document; the previous version of this file listed figures that production did not support.
