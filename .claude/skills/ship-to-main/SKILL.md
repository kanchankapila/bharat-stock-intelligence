---
name: ship-to-main
description: Commit, push, watch CI and merge this repo's finished work, safely alongside other sessions. Use when asked to commit, push, open or merge a PR, "merge if CI is green", "fix CI and merge", or to check recently pushed branches and merge what is needed.
---

# Ship to main

When a session's work is finished, commit, push and open the pull request without being asked (owner, 2026-12-28).
Merging, and anything that restarts a service, still needs a request. If the owner asked for less ("just commit", "do not push"), do that.

In a cloud thread `gh pr` and `gh run` are refused. Use `gh api` instead: `repos/{owner}/{repo}/pulls` to open,
`.../commits/{sha}/check-runs` for CI, `-X PUT .../pulls/{n}/merge` to merge. The repository's `deny` and `ask` rules
do not apply there either, so keep to the limits below yourself.

## 1. Commit only your own work

- `git status`. List the files this session changed; every other change belongs to someone else.
- Shared files (`docs/audit-findings.md`, `docs/session-log.md`): check hunks, not just paths, as in
  "If you commit, check hunks" in `.claude/skills/session-close/SKILL.md`.
- `git add <path> ...`, or `git add -p <path>` for a shared file. Never `git add -A`.
- `git diff --cached --name-only` must list only your files. If anything else is staged, stop and tell
  the user.
- Then a plain `git commit -m "..."`. Never `git commit -- <path>`: it commits the whole file,
  including hunks you did not stage.
- Run the gates for what changed (CLAUDE.md "Definition of done") before committing: for `.py`, the test files that
  use the changed module, since CI runs the full suite on the pull request. Full DB-backed
  suites do not run 09:00-16:00 IST on weekdays or 22:00-00:30 IST (`bugs-testing-env.md`,
  AF-20261026-48): wait for the window, or run targeted tests and say the full run is still owed.

## 2. Push

- Re-check `git status` and `git log @{u}..HEAD --oneline` (a branch with no upstream:
  `origin/main..HEAD`): a push carries every unpushed commit, including other sessions'. Name those to
  the user before pushing.
- On a branch, open a PR with `gh pr create`.
- Do not switch branches in this tree to merge or pull: a switch changes what a restart deploys.

## 3. CI, then merge

- Watch: `gh pr checks <n> --watch`, or for a direct push `gh run list --branch main --limit 3`.
- On a failure read `gh run view <id> --log-failed`. Fix failures your change caused; report the
  others with their output.
- Merge (`gh pr merge <n> --merge`) only when CI is green and the user asked for a merge.
- Delete the merged branch (and its worktree) only when asked or when the user's request covers it.

## "Merge what's needed"

`git fetch --prune`, then `git branch -r --no-merged origin/main` and `gh pr list`. Show each with
its age and what it changes before merging any.

## Before reporting

State the commit hash, what was pushed, the CI result read from `gh` (not assumed), what was merged,
and what was left out. Pushed or merged is not deployed: see `/deploy-and-verify`.
