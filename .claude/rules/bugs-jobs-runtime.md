---
paths:
  - "src/server/queues.ts"
  - "src/server/jobs/**"
  - "src/server/jobRegistry.ts"
  - "src/server/pythonRunner.ts"
  - "src/server/pgClient.ts"
  - "src/server/db_compat.py"
  - "src/server/monitorScripts.ts"
  - "src/server/**/*{Job,job}*"
  - "src/server/**/*fetcher*"
  - "src/server/**/*{backfill,sync,optimizer,trainer}*"
  - "ecosystem.config.cjs"
  - "scripts/*.ps1"
---
# Job & runtime bug classes: schedules, budgets, retries, repairs, connections

This is the checklist: one line per bug class, each of which has recurred here. The incident behind a line (evidence, exact fix, traps)
is in `docs/rules-history/bugs-jobs-runtime.md`: grep that file for the first words of the line, or its section heading; never load it whole. **🤖** = enforced by `scripts/check_recurring_bugs.py`.

Entries that name `dl-retrain-weekly`, `dl_trainer` or `dl_engine` are history (that engine was retired 2026-11-11); their lessons still apply.

## Signals, writes & job runtime

ML and measurement-harness classes are in `ml-model-bugs.md`.

- **Signal-lifecycle classes (2026-10-08, AF-20261008-01..10).** (1) A guard added to one of N fallback tiers (`unified_ranker._get_entry_targets`) while the others stay unguarded: grep every tier, and test each.
- **Omitting `runPython`'s third argument silently gives the step a 5-minute budget, and the step stays green until data growth puts it past exactly 300s — then the whole parent job DEGRADES on a number nobody ever chose.** Fix shape: every `runPython` call whose script reads a growing table gets an EXPLICIT budget, sized off a measured standalone run (the exit-policy-train comment protocol in queues.ts: re-time standalone, …
- **The same per-item computation implemented twice — a single-item path and a batched/parallel path — drifts the moment a feature or fix lands on only one of them, and the scheduled job almost always runs the batched one.** When you add a step to one path, the parity test fails until it lands in the other.
- **A processor's own `catch`/`.catch()` block that logs `'failed'` to `job_heartbeat`/`recordHeartbeat`/`updateMonitorState` and then rethrows will ALWAYS be followed by the worker's `.on('failed', ...)` handler logging the SAME failure again, if that handler also calls the same logger.** Tell: a job name appearing in more than one call site logging `'failed'` with a literal string in the same file/module — `check_recurring_bugs.py`-adjacent, immunized by repo-doctor's `dual-failure-log` …
- **A UNION half that supplies NULL for the column the consumer keys on is inert, and its row count hides that**
- **An enum-ish column with two spellings differing only by case silently defeats an `IN`/`NOT IN` list**
- **An upsert keyed on a value DERIVED from a name (a slug), not the provider's own numeric id, silently discards the provider's id whenever the provider reassigns it**
- 🤖 **A ternary branching on `== 'bullish'` (or similar) silently treats every OTHER value — including a legitimate third state like `'neutral'` — as the opposite pole.** Tell: a single expression that names BOTH poles of a classification where exactly one pole carries its `strong`/`very`/`high` tier.
- **A "generated at" column listed in `ON CONFLICT DO UPDATE SET` stops being a generation time and becomes a last-seen time**
- **A frontend null-check layered on a column that already defaults to a wrong non-null value (e.g. `0.0` instead of `NULL`) is dead code**
- **A value formatted for ONE display consumer (currency-prefixed, unit-suffixed) can silently become the stored value every OTHER consumer reads as a number.** Check every reader of a column for a numeric cast before assuming a formatting change is presentation-only.
- **A step that only runs at the END of a script that routinely gets killed by its timeout never runs at all**
- **A per-call API with no since-parameter turns an upsert into quadratic write amplification** Read `MAX(date)` per key once and skip what you already hold — the fix is on the write side, not the fetch side.
- **A `dict.get(key) == value` skip-check on a write-amplification guard can't distinguish "never written" from "already stored as NULL"**
- **A THROTTLED vendor response and a genuinely-empty one must not collapse to the same value — otherwise "we got rate-limited on every symbol" is indistinguishable from "this universe has no data", and the run reports a clean success over nothing.** Tell: a fetcher whose "no coverage" count is a large round fraction of its universe, or a vendor-coverage claim in a docstring that nobody re-derived after the fetcher started running at scale.
- **A full-universe fetcher with no resumability turns "retried on catch-up" into "always starts from zero"**
- **Schedule recovery history on a shared queue must be filtered by the scheduled job name.**
- **`keep_alive: 0` on a repeated local-LLM/embedding call forces a full reload between EVERY call in the same run**
- **A provider-issued id column that silently holds the wrong shape (e.g. a symbol instead of the provider's numeric id) is a permanent, self-concealing 404**
- **A timestamp used as a uniqueness key is only as fine-grained as the SYSTEM CLOCK TICK, not as precise as its ISO output implies**
- **A test dismissed as an "order-dependent flake" can be a real defect whose trigger is timing**
- **A value written as a SENTINEL (e.g. `0.0`) instead of NULL for "missing" is invisible to every freshness/coverage check and silently poisons any measurement built on that column** Record the fix date as a population boundary and source measurements from raw tables for anything before it.
- **A BullMQ job left in `active` state by a killed worker is a ZOMBIE that looks exactly like a healthy long-running job, and for a weekly queue it silently eats the entire week's slot.** Tell: cross-check any long- `active` job against the OS process table before believing it is running — an `active` BullMQ job with no matching child process is a zombie, and the older it is the more …
- **A timeout budget is calibrated against the query the step ran WHEN THE BUDGET WAS SET, and widening a SHARED query helper silently invalidates every caller's budget at once.**
- **A backlog-draining job that resolves ONE capped page per run, with inflow above (cap x runs per day), reports success forever while the backlog grows.** Tell: a log line that says `Resolved N` with the SAME N (the cap) on every run, and `MAX(<outcome date>)` far behind `MAX(<input date>)`.
- **Loading millions of per-event rows into pandas to `groupby` them is a database job.**

## Limits in the wrong unit, and orderings that are only a comment (2026-09-12)

- **A COUNT limit does not bound MEMORY, and a PER-PROCESS ceiling does not bound the HOST — two jobs can each be legal and jointly kill the box.** Tell: any limit whose unit differs from the resource you are worried about.
- **A comment asserting a safety property is not the property, and a WRONG one actively prevents the fix — because the next reader stops looking.** Tell: two files describing the same guard in incompatible terms — grep the guard's own definition before trusting either, and when you find the wrong one, FIX THE COMMENT in the same pass, or the next …
- **A cron offset is not a dependency. `B` scheduled 60 minutes after `A` does not run "after A" unless A is guaranteed to finish in under 60 minutes — and a job chain's own step budgets tell you immediately whether that is possible.** Tell: any "after X" / "once X has finished" comment on a `repeat: { pattern: ...
- **A train job that fetches cannot be scheduled around its own resource profile.** Split fetch from train: the train half reads the DB only.
- **Market data cannot change while the market is closed — a weekend re-fetch is re-reading Friday.** Tell: compare `count(DISTINCT <period column>)` against `count(DISTINCT fetched_at::date)`.

## Repairs, fallbacks and skip-lists that don't do what they say

- **A freshness skip on a table several vendors write, without a source filter (2026-12-08, AF-20261208-02).**
- **A "checked recently, so skip" window longer than the data's publication rhythm hides a whole publication season (2026-12-03, AF-20261203-05).** Tell: a skip keyed only on check age, beside data that arrives in seasons.
- **A repair path can share the exact failure mode it repairs — and then the repair IS the crash site.**
- **A stalest-first queue puts the never-writable first, for ever (2026-11-28, AF-20261128-05).** Tell: successes per bounded run falling while the slice size is constant.
- **A skip-list built from rows successfully WRITTEN can never contain the things that never write — so those are re-fetched on every run, forever.** Tell: a fetcher whose runtime grows monotonically while its output row count does not, or whose "no data" count is a large stable fraction of its universe.
- **A `try/catch` placed around the statement that CANNOT fail, while the privileged statement sits outside it, is a fallback that never fires — and its docstring will confidently promise the degradation it never performs.** Tell: read which statement the guard actually encloses, then ask which statement exercises the privilege/IO/network.
- **A dotted-string monkeypatch target silently stops intercepting when the package is importable under two module identities — and the test then performs the real side effect against production while still looking like an ordinary assertion failure.** Tell: the failure repr names a REAL object where a sentinel was expected — `assert <db_compat.ConnWrapper object at 0x...> is <object object at 0x...>`; the module prefix in that repr tells you which …
- **"We could not measure this" is usually "we did not look in the right stream."**
- **A deadline that keeps running while the consumer of a generator works bounds the consumer, not the loader, and the shortfall reads as a slow source.** Tell: the same count across runs of different sizes is a step function, so subtract the totals before dividing by time; a rate derived from one is not a measurement: And **ask what the broken bound was enforcing before removing it**: this one was the only thing keeping a ~18h job at ~3h.
- **A generator fed by an executor that has EVERY task submitted is not bounded by how slowly its consumer reads — the pool keeps working while the generator is suspended, and every finished result sits in memory unread.** Tell: `submit` in a comprehension or loop over the full input, feeding a consumer that does slow work per item.
- **An automatic retry with no limit on the retry-of-a-retry turns a job that crashes the host into a crash loop.**
- **A verification that reads a file's HEADER cannot detect a missing TAIL.** Verify by reading the whole artifact (`pg_restore -f /dev/null`), and prove the check on a real truncated file, not a fresh one.

## Connection budgets

- **A connection-pool `max` sized for the production server is wrong inside a test process, and the symptom is a TEST TIMEOUT with zero assertion failures -- which reads as flakiness, not exhaustion.** Fix at the pool, not the worker count: capping `--maxWorkers` does nothing when the config already uses `singleFork`.

## Everyday memory contention (2026-09-30)

- **`tensor.pin_memory()` on a WHOLE dataset leaks page-locked host memory for the life of the process.** Tell: a CUDA OOM on a tiny allocation while `nvidia-smi` shows the card mostly free, on a WDDM host near its commit limit.
- **An admission gate keyed on a hand-maintained weight table goes stale within weeks.**
- **"Latest row per symbol" with no time bound over a compressed hypertable decompresses the whole history on every call.** Tell: a job whose runtime rises steadily with no code change -- profile each loader before raising its budget.
- **A crawl that aborts on a vendor allowance and restarts in FIXED list order refreshes the same head of the list forever.** Order such crawls stalest-first by the table's own `last_updated`, so a bounded daily slice converges.
- **A per-15-min model process on CUDA contends with the trainer for the same WDDM card.**
- **`pm2 reload`/`restart` of a venv Python service on Windows can orphan the real interpreter, and losing the PM2 daemon can orphan all four at once.** Tell: a port still answers while PM2 has no matching app, or wrappers recur at five-minute intervals even though `max_restarts` is set.

## Provider retry budgets must fit the owning job

- **PM2 `kill_timeout` is not a runtime limit.** It is the grace period after PM2 sends SIGINT before it escalates to SIGKILL. Keep one-shot cron shutdown grace bounded (1-15 minutes here), put core work before optional vendor tails, and use ledgered stages or an application-level deadline if a real runtime cap is needed.
- **A provider's RetryInfo is not automatically a safe sleep duration.** Never sleep blindly: pace request starts, cap retry waits below the caller's timeout, and open a process-wide circuit for long quota resets or repeatedly exhausted 429/503 retries.
- **Provider failure is not a conservative factual classification.** Do not persist fallback zeros/false flags or advance freshness after an AI/API error.
- **A nightly step that processes only the newest session never repairs the session it missed (2026-12-21, AF-20261221-21).** Tell: compare the output table's dates with the exchange sessions; `MAX(date)` cannot show it.
- **A guard that skips an "off-schedule" launch also discards the only catch-up chance after a host outage (2026-10-15).** Rule: a schedule-window guard must pair with an overdue-catch-up path that keys on the last *verified* artifact's age and still refuses market hours.
- **A one-shot PM2 backup can begin just before its own `cron_restart` and race a second launch (three observed nights, 2026-10-10/11/15).** Verify the next actual scheduled slot has one start, one verified dump and one success heartbeat before closing the incident.
- **A timeout bump is not a fix for a job whose cost has a per-iteration plan problem.**
- **A budget guard tuned to a typical run fires on a healthy one the day the run grows, and what it fails can still finish (2026-11-12, AF-20261112-10).** Tell: a `failed` row with the guard's message followed minutes later by a `success` row for the same job.
- **"Is the market open" is the wrong test for deferring a long job: its START is what must be outside the session, and a 4-hour run started before the open still runs into it (2026-12-17, AF-20261217-13).** Fix shape: the no-start window opens (longest measured run) before the open, `HEAVY_RUN_MAX_MIN` = 270 min, and both paths read one set.

## A refusal handled in one fetcher and not its siblings; a rotation slot that is not the cron's (2026-11-17, AF-20261113-26)

- **During a vendor block the request count is decided by the fetchers that did NOT get the fix.** Tell: count refused lines per route for one blocked day; a route with hundreds beside a sibling with dozens is missing the stop.
- **A stateless clock rotation must use the cron's own interval.**
- **`if not r.ok: return None` reads a refusal as "no data" and the script exits 0.**
- **A login judged by "redirect + a session cookie" accepts a deactivated account (2026-11-18, AF-20261118-09).** Tell: login-success log lines about as many as fetch lines.
- **A second app stack on the same Redis takes production's jobs and reports them done (AF-20261220-02).** Tell: a gap in `job_run_history` while the queue shows completions; `docker ps` lists `*_docker` app containers; `localhost:3000` and `127.0.0.1:3000` answer differently.
