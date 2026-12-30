---
paths:
  - "src/server/dataQualityChecks.ts"
  - "src/server/**/*{Heartbeat,heartbeat,Digest,digest,telegram,Telegram,monitor,Monitor,alert,Alert,drift,Drift}*"
  - "src/server/performance_tracker.py"
  - "src/server/jobs/digests.jobs.ts"
  - "scripts/*{watch,triage,report,sweep,Report,Watch,drift}*"
  - ".claude/skills/repo-doctor/**"
  - "grafana/**"
---
# Monitoring bug classes: blind spots, noise floors, alerts that never deliver

This is the checklist: one line per bug class, each of which has recurred here. The incident behind a line (evidence, exact fix, traps)
is in `docs/rules-history/bugs-monitoring.md`: grep that file for the first words of the line, or its section heading; never load it whole. **🤖** = enforced by `scripts/check_recurring_bugs.py`.

## Monitoring blind spots

- **A monitor can be false-red and false-green at the same time when it replaces the production schedule with a raw age and replaces failure classification with broad words.**
- **One operations page can have multiple registries and multiple sources of run evidence.**
- **A fan-out parent finishing means only that children were enqueued, and a shared heartbeat written by every child makes the last arbitrary child overwrite the batch truth.** Give every fan-out a batch id, initialise its total before enqueueing, atomically count final child outcomes, and permit exactly one finaliser to write the aggregate heartbeat only after `completed + failed >= total`.
- **An inline wrapper that declares fewer parameters than its caller passes silently drops the extras.** Tell: `SELECT job_name FROM job_run_history GROUP BY 1 HAVING count(duration_ms)=0`.
- **A vendor time series' newest point is the in-progress one, and storing it under the run's calendar date writes rounded values on non-trading days.**
- **A comment saying a step "moved to" another job is a CLAIM, not a schedule — and when the move never lands, the step runs nowhere and leaves no heartbeat to notice.** Prefer substring matching, and always include a non-vacuity assertion that the scan found something.
- **Removing a monitor does not remove its last verdict — a snapshot table keyed on the monitor's own id keeps that verdict readable forever, and every consumer reads it as current.** Whenever a "latest status per X" table disagrees on COUNT with the registry that defines X, the difference is dead rows being reported as live.
- **A vendor can stop returning ONE FIELD while still answering normally, and every freshness check stays green for as long as it takes someone to look.**
- **A table-freshness check cannot see whether the FEATURE that table exists to produce ever landed.**
- **A data-quality check's own assumption goes stale, silently, when the source logic it guards grows a new legitimate case.** When editing any date/provenance-rollforward function, grep every data-quality check reading the column it stamps — a check's SQL doesn't know when its premise changed underneath it.
- 🤖 **A degraded-read message printed to stdout (not stderr) defeats the one hook that would surface it**
- 🤖-adjacent **`const reason = stderr || stdout` discards the real failure reason for every script that emits a harmless warning.** Keep both streams in the failure message.
- **A process the OS killed writes NOTHING to either stream, so a runner that builds its failure message from stdout/stderr falls through to a bare magic number that reads exactly like a script crash.** Tell: a failure whose captured stderr *is* the "Command failed with exit code N" sentence — that means both streams were empty, which a failing Python script essentially never produces (it leaves a …
- **The whole platform silently stops when the host sleeps or reboots, and every heartbeat check still reads "healthy" — because a job that never ran writes no failure row.** Tell: query the gap, not the failures — `lag(ran_at) OVER (ORDER BY ran_at)` across ALL of `job_run_history`; any window with zero runs of any kind is downtime, not idleness.
- **A Telegram send that treats a 429 as final silently drops the report it was sending.** Tell: a daily report that "randomly" fails on a schedule with no code change, and `[TelegramService] Failed to dispatch` bodies containing `error_code: 429` in the app log.
- **A notification gate that reads a field its pipeline never populates is not a strict gate — it is an always-false dead report.** Tell: a report channel with zero sends since a known scale/route change; grep for the WRITER of the gated field, not just the reader, before touching the threshold.
- **The same class, at its most destructive: a test that issues `DROP TABLE` on an unqualified name will, on some run, really delete the production table — and the symptom surfaces weeks later as "this whole subsystem is dead", never as a red test.** Tell: grep test files for env vars naming a backend this repo no longer has.
- **A test that can reach a network side effect without a mock WILL, on some full-suite run, perform it against production.** Tell: Telegram messages whose job/queue names match test fixtures (no production queue is named `fake-queue`); a chat that receives N identical alerts after a `vitest run`.
- **A digest/lateness flag is a snapshot — cross-check the LIVE state before chasing it.**
- **"All critical jobs succeeded today" cannot be read off `job_heartbeat` — four instruments lie in four different ways (2026-10-02, AF-20261002-01/-03).** Tell: an exact tie between "green dashboard" and "I was told something failed" — query the run history for the day before reading any heartbeat.
- **A buy/sell inversion can exist at the DISPLAY layer while the data is correct — check the mapping when a report "looks backwards".** Tell: two panes in the same dashboard that colour the same classification differently; a "correct call" rendered green in one view and red in another.
- **A one-sided accuracy report hides the system's real hit rate — report BOTH halves of a directional confusion.** Tell: an accuracy report whose only named examples are failures cannot separate a directional bug from a low-but-real hit rate.

## A reported number with no null beside it (2026-10-07)

A metric printed without the thing it must be compared against reads as information either way: print the null beside it.

- **A union metric is pinned by its widest member.** `Flagged in advance: 100%` was `recall.any` over four prediction sources; one of them (`signals` = DISTINCT symbols in `unified_signals` over a trailing 5 sessions) held **2,101 of 2,424** ranked names at precision 0.075. Tell: a rate at exactly its maximum on every row of a trend.
- **A count of failures with no chance expectation is a daily false alarm.** Any count a report presents as a failure carries its null (rated-bucket size x the population base rate) on the same line, and only an excess gets the alarm marker.
- **A bucket labelled "no opinion" that is mostly an opinion sends you to the wrong fix.**
- **A best-effort second leg that swallows every exception has no freshness signal of its own, so an inferred input can fail for months (2026-12-03, AF-20261203-04).** Rules: take a calendar-derived input from the authority that lists it (`nt_fno_expiry`), not from a rule that reproduces it; give every best-effort leg a coverage number and a stderr line when it misses …

## Noise floors, and metrics that overflow into a plausible wrong number

- **A primary-source exception is not the terminal verdict when a fallback is still pending.** Never solve this with a broad benign classifier; that would also hide the all-sources-failed case.
- **A log-level classifier that recognises exactly ONE logging format reports ordinary progress output as a crash, and a loud noise floor is what trains everyone to skip the warnings that matter.** Tell: grep a classifier's own output for scripts whose ENTIRE stderr is progress lines.
- **A warning that names no subject is unactionable, and "returns empty on a degraded read" makes it invisible.**
- **A fan-out child failure is retry telemetry; the aggregate terminal verdict is the job outcome.** Verify recovery by durable rows for the named symbols, not merely by a later green heartbeat.
- **A `cumprod` over a long panel overflows to `inf`, and `Series.min()`/`.max()` SKIP NaN — so the metric returns a plausible, finite, correctly-signed number computed from only the rows before the overflow.** Tell: a metric that is suspiciously round or identical across many groups (`-100.0` for all of them).
- **A throwaway test schema leaks into production whenever the runner is killed before its own teardown, and an unqualified `information_schema` read then sees it as a second copy of every real table.**

## Placeholder credential in an executable alert path = registered-but-never-delivered monitoring (2026-09-14)

- **A placeholder chat id or token in a script that registers alerts succeeds and delivers nothing.** Read real credentials from `.env` and fail loudly at registration (`: "${VAR:?...}"`); templates stay empty, never fake.

## "Not measured" reported as "measured and found nothing" (2026-09-29, two sites in one session)

- **A verdict must separate "measured, did not help" from "could not be measured".** Tell: an exact `0.0` with a NaN or null test statistic. Count how many evaluation dates the source covers before trusting a verdict, and print "not evaluable".

## A job duration summed from its tracked steps is not its runtime (2026-11-12)

- **A chained job's duration summed from its tracked steps is far below its wall time.** Check one step's own timestamp before deriving a start time. Write aware UTC into `timestamptz`: a naive `now()` lands 5.5 h late.

## Recovery telemetry is not current failure state (2026-10-15)

- **A rolling failure ratio must also report the latest verdict:** "recovered, 2 earlier failures", not "failing 40%".
- **Several catch-up enqueues are not duplicates unless they cluster inside one restart window.**
- **A deliberately gated model output and a dead raw model are different populations:** monitor both, and never lower the floor to make a check green.
- **A check keyed on "the latest session" fires in the gap between the data landing and the job meant to act on it (2026-10-15).** Query `data_quality_history` for the minute-of- day of every fail before calling a recurring red a real outage.
- **Two exclusions that each defer to the other leave a job monitored by nothing, and the comments on both read as correct (2026-10-25, AF-20261025-07).** Tell, and it is a one-liner worth running after any change to either function: derive the set of registry entries that satisfy NEITHER evaluator's precondition (`JOB_REGISTRY.filter(j => !j.cronPattern && !j.everyMs)`) and check that something reports them.
- **A registry whose rows can only say "working" is a list, not a health record.** Report `validated_at` age next to any status read from it, and re-probe a sample on a schedule so a negative result can exist (`market-endpoint-validation-age`).
- **Retiring a check leaves its last heartbeat behind, and `getStaleJobs()` re-announces it hourly (2026-11-12, AF-20261112-11).** Tell: a `[HEARTBEAT] STALE` line for a job whose producer no longer exists; whenever you remove a producer, grep its heartbeat name in `jobHeartbeat.ts` and tombstone it in the same commit.
- **A probe that errors must not become a verdict that pages (2026-11-13, AF-20261113-22).** Tell: a stale or failed alert whose `Last run` is months old for a table you can see is fresh; a probe's null and its "no evidence" must be different values.
- **A runtime-health rule with a run-count floor hides the jobs that run least often (2026-11-13, AF-20261113-21).**
