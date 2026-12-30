# Agent Guide — Bharat Stock Intelligence

For any coding agent (Claude Code, Codex, Cursor, …). Read in this order:

1. `CLAUDE.md` — the operating manual: rules, Definition of done, services, conventions.
2. `CONTEXT.md` — what the product is for and which contracts a change must preserve.
3. The rule file for the area you touch (table below).

This file is only the **inventory of agent tooling**. It holds no rules of its own, so it cannot
drift from `CLAUDE.md`. Every name below is a real file — `claude-config.test.mjs` fails if a
skill, command or subagent exists but is not listed here, or if a cited path does not exist.

**Shared work tracker for every agent/model:** `docs/audit-findings.md`.
Read the "Shared backlog — every agent and model" policy in `.claude/rules/findings-ledger.md` before work; plans,
memory and model-specific instruction files point there rather than owning independent queues.

## Rules (auto-scoped by `paths:` frontmatter — loaded when you touch a matching file)
| File | Covers |
|---|---|
| `.claude/rules/recurring-bugs.md` | index of every bug class that has recurred — skim before any Python/SQL/TS |
| `.claude/rules/bugs-data-layer.md`, `bugs-jobs-runtime.md`, `bugs-monitoring.md`, `bugs-testing-env.md` | the classes themselves, one line each, split by area (the index names which file holds which); the incidents are in `docs/rules-history/` |
| `.claude/rules/data-sources.md` | fetchers, provider ids, endpoint registry, "vendor is dead" protocol |
| `.claude/rules/scoring-authority.md` | the canonical ranking, the four signal tables |
| `.claude/rules/measurement.md` | how to measure edge, and every current verdict |
| `.claude/rules/ml-model-bugs.md` | models, promotion gates, measurement harnesses |
| `.claude/rules/findings-ledger.md` | opening, updating or closing a `docs/audit-findings.md` row; the shared-backlog contract |

Rules apply even when you only *quote* a number without touching a file — read `measurement.md` then.

## Skills (`.claude/skills/<name>/SKILL.md`, model-invocable unless marked)
| Skill | Use when |
|---|---|
| `verify-gate-runner` | running the Definition-of-done checks |
| `deploy-and-verify` | taking a change from committed to live and queried back |
| `repo-doctor` | one consolidated health check (code, DB, frontend, logs) |
| `audit-loop` | turning audit findings into fixed, verified, immunized, closed rows |
| `weekend-audit` | weekly whole-system sweep |
| `session-close` | end-of-session log / memory / rules / findings update |
| `ship-to-main` | commit, push, watch CI and merge |
| `onboard-data-source` | adding a URL/API as a fetcher |
| `e2e-lifecycle-check` | tracing 10 real stocks through every pipeline stage |
| `run-bharat-stock-intelligence` | starting and driving the web app / screenshots |
| `frontend-feature` | changing mounted v1 UI features with real producer contracts and route verification |
| `trade-desk`, `screener-combo-predictor` | daily trading loop and intraday pick lists |
| `diagnosing-bugs` | a hard bug or slowdown that can be reproduced in code; a live failure starts with the production-debug command below |
| `tdd` | deciding what a new test should check, one failing test and one fix at a time |
| `grill-with-docs` | user types it: an interview that settles a plan before any code is written |
| `improve-codebase-architecture` | user types it: a visual report of code worth simplifying; changes no code |

The last four are adapted from an outside project. Source, licence and local changes: `.claude/skills/UPSTREAM.md`.

## Review commands (`.claude/commands/*.md`)
Invoked by the user as `/<name>`. All but `production-debug` carry `disable-model-invocation`, so
they stay out of the model's skill list; to run one yourself, Read the file and follow it.
`production-debug` (live failure end-to-end) · `fetcher-accuracy-review` · `data-coverage-audit` ·
`measurement-integrity-review` · `ml-promotion-gate-review` · `migration-safety-review` ·
`trpc-surface-review` · `canonical-read-audit` · `cross-writer-collision-audit` ·
`data-honesty-review` · `deploy-reliability-review` · `job-runtime-audit` · `performance-audit` ·
`security-audit` · `signal-accuracy-review` · `temporal-correctness-audit` ·
`test-integrity-audit` · `threshold-calibration-audit`

## Subagents (`.claude/agents/`)
- `graphify-explorer` — codebase questions answered from the knowledge graph (`graphify-out/`).
- `fetcher-live-verifier` — fast gate: does a fetcher have its live test + freshness check?

Broad searches go to `Explore` or `graphify-explorer` (`CLAUDE.md`, "Keep sessions small"). Tell it to use `graphify query` when the
question is how one part reaches another, and Grep to find a name.

## Hooks (`.claude/settings.json`, all `node .claude/hooks/*.mjs`, all unit-tested)
They run in sessions on Amit's computer. Cloud threads of a claude.ai project run none of them (`CLAUDE.md`, Definition of done).

| Event | Hook | Does |
|---|---|---|
| SessionStart | `run-session-start.mjs` → `session-start.sh` | venv / POSTGRES_URL / Postgres socket / memory / graph-freshness check |
| PreToolUse Edit\|Write | `rules-pointer.mjs`, `env-guard.mjs` | names the rule file, and the review command if one fits, for the path, and what the data dictionary says about each table in the new text (once per table per session); guards `.env` |
| Stop | `verify-gate.mjs` | blocks "done" if this session changed `.ts`/`.py`, committed or not, without a passing check after the last edit (reads real Bash output): for `.py`, every test file that uses the changed module; for `.ts`, one full vitest run. Also asks once per write for the session's own files to be pushed and in a pull request |

Changing a hook: run `npx vitest run .claude/hooks` — `settings-hooks.replay.test.mjs` replays
every declared command. A hook that cannot run exits 0 silently and looks like a pass.

## Not for Claude Code
`bharat-*-skill.md` at the repo root and `HERMES_MIGRATION_GUIDE.md` belong to the Hermes agent
integration (with the `*hermes*` scripts and `hermes-*.yaml`); Claude Code does not load them.
