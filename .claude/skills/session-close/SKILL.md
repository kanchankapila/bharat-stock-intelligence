---
name: session-close
description: Run this repo's "Closing a session" checklist from CLAUDE.md — append docs/session-log.md and .agents/memory/session_journal.md, update the memory index, and check whether a bug class belongs in the .claude/rules bug files — against what this session actually changed, not from memory of the checklist. Use at the end of a substantive session, or when asked to close out / wrap up / log this session.
---

# Session Close

CLAUDE.md's "Closing a session" section exists because a skipped step means a future session
rediscovers the same thing from scratch. Nothing enforces it automatically; it only happens if
it's actually run. Do every step below against the real diff, not a summary of the diff.

## 0. Establish what actually happened this session

```bash
git status
git diff --stat HEAD
git log --oneline @{upstream}..HEAD 2>/dev/null || git log --oneline -10
```

Don't rely on your own running memory of the conversation for this — re-derive it from the diff
and commits, the same "reverse-engineer against what actually happened" discipline
`measurement.md` applies to signal claims. A session that felt like "just a small fix" can still
span several files; check before deciding this skill isn't worth running.

**If you commit, check hunks, not just paths.** Right before `git add` of a file other sessions also
edit (`docs/audit-findings.md`, `docs/session-log.md`), read `git diff -- <file>` and confirm every
hunk is yours; commit-by-path still takes their hunks inside it. Chain the edit and the commit with
`&&` or `set -e`, so a failed edit cannot fall through to `git commit`.

## 1. `docs/session-log.md`

Append (don't rewrite) an entry for what changed and, more importantly, *what was learned* —
a bug found, a hypothesis rejected, a measurement taken. Match the existing file's per-entry
style (date header, prose, code/table references with `file:line`). Skip this step only if the
session was pure exploration/review with zero durable finding — say so explicitly rather than
silently skipping.

## 2. Repository session journal

Append a dated section to `.agents/memory/session_journal.md` for this session, following its
existing format. Record durable discoveries and link the relevant findings-ledger IDs; do not
create a second pending-work list.

## 3. Memory

Read `.agents/memory/MEMORY.md` and
`C:\Users\amitk\.claude\projects\d--Github-bharat-stock-intelligence\memory\MEMORY.md` first
when available — check whether this session's finding extends an existing memory file (most sessions do; this
repo's own memory index was consolidated once specifically because near-duplicate dated files
had piled up) before creating a new one. Follow the memory-type rules from CLAUDE.md's
system context (user/feedback/project/reference) — only save what's durable and non-obvious;
code patterns, file paths, and anything re-derivable from the repo don't belong here. If nothing
this session rises to that bar, say so rather than manufacturing a memory to fill the step.

## 4. `.claude/rules/`

Ask: did this session hit a bug whose *shape* (not just its specific instance) would bite a
future session again? If yes and it's a genuinely new class, add it to the matching area file
(`bugs-data-layer.md`, `bugs-jobs-runtime.md`, `bugs-monitoring.md`, `bugs-testing-env.md` or
`ml-model-bugs.md`; `recurring-bugs.md` is the index, so add a row there only for a new section)
as ONE line (rule plus fix or tell), the incident under the same heading in `docs/rules-history/<same file>`,
with a signature grep-able enough that the next person (or
`scripts/check_recurring_bugs.py`) can catch it before it recurs a second time — match the
existing lines' format; evidence and recurrence count go in the history file. If it's a second or third
occurrence of an *existing* entry, extend that entry in place rather than duplicating it — the
existing entries show that pattern (e.g. the skip-path-stamped-as-success class was found 5
times and lives as one entry, not five). If nothing new surfaced, say so — most sessions won't
add a rule, and that's fine.

## 4b. Findings ledger — validate, don't just append

If this session added or closed any `docs/audit-findings.md` row, run `npm run findings:check`
and make it exit 0 for your rows. It fails when a closed FIX row names no regression test/check
that exists, when an open row states none of the allowed reasons (listed in `findings-ledger.md`), and when a table no
longer parses. Per CLAUDE.md, a finding is reported AND fixed AND tested in the same session; a
row that only reports is unfinished work, and this is the step that notices.

## 5. Report

State plainly which steps were done, which were explicitly skipped and why, and whether
`graphify update .` is warranted (significant file/structure changes, not a one-line fix).
