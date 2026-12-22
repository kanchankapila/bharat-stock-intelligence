# BullMQ 5.76.7 to 6.9.0: rehearsal, 2026-12-22 (AF-20261222-08)

BullMQ 6 removed repeatable jobs (`repeat` on `add`, `getRepeatableJobs`, `removeRepeatable*`). Every schedule is now a Job
Scheduler with a stable id: the `jobId`, else the job name. All of them go through `addJobWithCatchup` in `registerJob.ts`.

Method: `dump_schedules.mjs` read the 77 production schedules (read-only; the JSON is local, git-ignored). They were created with
5.76.7 on a throwaway Redis 7 container (port 6390), then converted by the real helper.

| Check | Result |
|---|---|
| 62 cron schedules: next run, pattern and pending run after conversion | identical |
| 15 interval schedules | same clock-aligned slots; the 2 with an `offset` keep their phase and take the nearer slot |
| Second boot | nothing added or moved |
| 6.9.0 reads schedules written by 5.81.6 | 77 of 77 |
| 6.9.0 converts 5.76.7 entries directly | same result as through 5.81.6, so one restart is enough |
| 6.9.0 workers, every 2 s and cron every 2 s | keep repeating on phase, no errors |
| Job left active by a killed 5.76.7 worker | reclaimed and requeued on 6.9.0 |
| Roll back to 5.76.7 and the old API | one schedule and one pending run for each of 77 |

Found by the rehearsal, not by the mocked tests: a scheduler with a bare `every` runs at once and keeps that phase, so each restart
would have fired all interval jobs together. The helper now passes the next aligned slot as `startDate`.

Not covered: a v5 and a v6 process sharing the same queues. Run one version at a time.

Before a BullMQ 7: read its breaking changes and repeat this table.
