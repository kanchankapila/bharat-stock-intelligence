---
name: repo-doctor
description: ONE consolidated health check across codebase, database, frontend and logs — run this instead of ad-hoc sweeps whenever the user asks to "make sure no errors are coming anywhere", before commits/deploys, after incidents, or as a session start/end gate. Encodes every recurring bug class the repo has seen as an executable check; FAIL = regression-guard breach that must be fixed before commit, WARN = documented-benign or trend-watch.
---

# Repo doctor

Single entry point for "is anything wrong anywhere". Replaces the per-lane ad-hoc sweeps that
used to be re-invented every session (and that each missed what the last one had learned).
The remediation/registry steps apply only when implementation is authorized. A review or
diagnostic request does not authorize fixes, production writes, restarts or deployment;
report the finding and handoff instead of treating a failed check as new permission.

## Run it

```bash
node .claude/skills/repo-doctor/doctor.mjs          # quick: static checks + DB + logs (~seconds)
node .claude/skills/repo-doctor/doctor.mjs --full   # also tsc --noEmit + vite build
node .claude/skills/repo-doctor/doctor.mjs --report <session-output.json>
```

Exit code 0 = clear (WARNs allowed), 1 = at least one FAIL.
`--report` explicitly writes full redacted check/log evidence to the supplied path; its parent
directory must exist. Without it, the command remains diagnostic and writes no report or ledger.

## How to read the output

- **FAIL** — a known bug class has RECURRED or its immunization was removed. Fix before
  committing anything. Examples: the dead `winProbability` digest gate resurrected; a test file
  driving `registerJob` without mocking telegramService; the Telegram 429 retry removed;
  `fake-queue` rows in production state.
- **WARN** — one of three kinds, each says which in its detail text:
  1. *documented-benign* (vendor blocks: Trendlyne WAF captcha, NiftyTrader
     budget/unauthorized, MarketsMojo crawls — these self-clear; see `data-sources.md`),
  2. *trend-watch* (`ur-engine-dispersion-collapse`: per `measurement.md` the ml-engine
     collapse is isotonic calibration working as intended — do NOT "fix" it; watch the rate
     and the retrain freshness instead),
  3. *genuinely new* — root-cause it now (see `.claude/commands/production-debug.md`). If a vendor endpoint is failing, follow `data-sources.md` to search existing data, code and registries and verify alternates before concluding data is unobtainable.
- **SKIP** — `--full`-only checks not run; run `--full` before any commit that touches
  `src/server` or frontend code.

**Two readings mean the instrument, not the system.** (1) A PASS from a check that grades
something (an accuracy digest, a scorecard, a per-stage verdict) is only as good as the grader.
Before relying on one, confirm every label value reaches a branch (an asymmetric
`{"buy", "strong buy"}` vs `"sell"` map hid 31.6% of calls with every check green) and that its
buckets sum to the population. (2) When a count comes out identical across many unrelated items,
suspect a duplicated tree (stale `.claude/worktrees/`, a scanned virtualenv) before believing the
pattern. Compare the files scanned against `git ls-files`.

## What it covers (four lanes)

1. **Code** — regression guards for every AF fix that has a static signature (429 retry,
   VITEST send-guard, per-test telegram mocks, scan-digest gate, benign-stderr classifier,
   vite watch-ignored), plus heuristics for the three named recurring classes: "notification
   gate reads a field its pipeline never populates", "SQLite-only SQL in server TS", and
   "a job name logged 'failed' from more than one literal call site" (double-counts every
   real failure — see `recurring-bugs.md`, AF-20260910-01).
2. **Frontend** — shell presence; `--full` runs `tsc --noEmit` + `vite build`.
3. **Database** — heartbeat freshness for the key jobs (epoch math — job_heartbeat stores
   naive-UTC; never `AT TIME ZONE` it), 7d fail-rates, 48h unexplained failures vs the
   known-benign vendor classes, DQ latest-per-check, dispersion trend, producer freshness
   (engine_composite_scores / recommendations / research reports), test-fixture
   contamination, Telegram settings, GEMINI key.
4. **Logs** — today+yesterday application warning/error lines (plain or gzip), grouped by
   severity and full normalized message. The console is a preview; `--report` retains every
   signature, message, structured context (including full stderr), frequency, first/last
   timestamp and source filename, including known
   signatures. A known signature is not proof of recovery.

## Capture warnings/errors into the shared audit loop

When investigating logs, use `--report` with a session-local output path, not only console
output. Never commit raw logs or credentials. The report redacts common secret forms, but review
it before sharing: automatic redaction is not a guarantee that arbitrary diagnostic text is safe.

1. State the actual scope: application files for today/yesterday, plus the service/job logs
   relevant to the request. Inventory registered processes and their log paths without dumping
   process environments. Missing services or absent log files are coverage gaps, not a clean run.
2. Read the **complete** report, including WARN checks and known-signature log groups. Cluster
   signatures by traced root cause, not a shared provider name or truncated wrapper. Account for
   every group: unresolved defect, verified recovery, intentional optional configuration, or
   demonstrated test/restart noise. Keep the signature-to-root evidence with the session report.
3. Reconcile each actionable root with `docs/audit-findings.md` and its archive before adding a
   stable ID. Update the existing row or open one with owner, next action, real blocker and
   recheck date. Optional configuration requiring a decision and unverified recovery remain
   explicit; do not silently discard them. A session JSON is evidence, **not another backlog**.
4. Follow `../audit-loop/SKILL.md` for authorized remediation, negative controls and live
   query-back. Do not clear warnings by lowering levels, suppressing generic fetch errors,
   disabling providers/TLS, inventing credentials, or treating exit 0 as successful capture.
5. Rerun the affected paths and capture a fresh report. Close a ledger row only with the
   required verification; retain old evidence as history rather than deleting logs to get green.
   Run `npm run findings:check` and `npm run backlog:check` before handing off.

## Supplementary producer-to-reader contracts

When enum/API filters or aliases cross a producer-reader boundary, or a populated stage
serves an unexpectedly empty result, load the sibling `../audit-loop/SKILL.md`, section
`## Contract checks — producer to public reader`. Follow its private-schema, producer-shaped
fixtures and boundary controls through the actual public readers, plus the read-only live
cross-check; do not duplicate that checklist or reimplement the readers' SQL.
Resolve the sibling relative to this skill directory in the same installation/staging set;
do not silently combine staged guidance with an older live shared checklist.

`doctor.mjs` does **not** currently automate these supplementary probes. Report their evidence
or omissions separately: an exit-0 doctor run does not certify these contracts. This guidance
does not authorize production fixture writes or rescoring.

## Extending the registry (mandatory)

When any check FAILs and you root-cause a NEW bug class:
1. Fix the instance.
2. Add a named check to `doctor.mjs` that would have caught it — with a negative control
   (healthy code must not trip it; see how `scan-digest-gate` greps for the exact dead-gate
   string rather than any `winProbability` mention).
3. Add the class, with its tell and fix, as one line to the matching `.claude/rules/bugs-*.md` area file
   (`recurring-bugs.md` is the index), and the incident to the same file name in `docs/rules-history/`.
4. File the instance in `docs/audit-findings.md` with an `AF-YYYYMMDD-nn` ID.

A class that lives only in someone's memory WILL recur — the repo has already proven this
six times (skip-as-success, 429-as-final, dead gates, timeout-by-guess, exact-case filters,
unmocked network side effects in tests).
