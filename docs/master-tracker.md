# Master tracker — audit, research and observation items

> **Generated — do not edit.** Rebuild with `node scripts/buildMasterTracker.mjs`; `--check` fails if stale.
> A read-only view of [audit-findings.md](./audit-findings.md), the only backlog. Close items there
> (date + evidence, see `.claude/rules/findings-ledger.md`), then rebuild. Nothing here owns state.

Ledger: 505 rows, **196 open**, 309 closed. Source: `docs/audit-findings.md`.

| Bucket | Open |
|---|---|
| Needs a user decision | 43 |
| Deploy-pending (restart / migration needed) | 39 |
| Calendar-blocked (waiting on elapsed time) | 53 |
| Depends on another row | 7 |
| Evidence / measurement required | 40 |
| Fix lane (actionable now) | 1 |
| Investigate / monitor / accept | 13 |

## Next rechecks

| Recheck | ID | Lane | Item |
|---|---|---|---|
| 2026-12-10 | AF-20261209-12 | EVIDENCE | temporal / live-screener-run-not-synchronous |
| 2026-12-10 | AF-20261209-23 | EVIDENCE | classification / screener-cci-overbought-bias-conflict |
| 2026-12-10 | AF-20261120-06 | FIX | keys / screener-appearances-pk-without-source |
| 2026-12-10 | AF-20261119-23 | EVIDENCE | data-timing / annual-only-earnings-surprise |
| 2026-12-10 | AF-20261119-12 | EVIDENCE | product / portfolio-risk-view |
| 2026-12-10 | AF-20261119-08 | EVIDENCE | learning-loop / follow-up-arms |
| 2026-12-10 | AF-20261113-29 | EVIDENCE | sources / trendlyne-replacement-plan |
| 2026-12-10 | AF-20261113-28 | FIX | data-integrity / nse-mcp-corporate-action-authority |
| 2026-12-10 | AF-20261108-02 | EVIDENCE | strategy-research / multi-horizon |
| 2026-12-10 | AF-20261104-01 | EVIDENCE | measurement / post-run-input-archive |
| 2026-12-10 | AF-20261103-11 | EVIDENCE | scoring-input / regime-read-before-final |
| 2026-12-10 | AF-20261103-15 | INVESTIGATE | deploy-integrity / shared-live-tree |
| 2026-12-10 | AF-20261103-17 | EVIDENCE | scoring-input / cross-date-regime-pick |
| 2026-12-10 | AF-20261103-05 | FIX | security / network-exposure |
| 2026-12-10 | AF-20261103-08 | EVIDENCE | measurement / flat-grading-cost |

## Open items by what blocks them

### Needs a user decision (43)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260829-12 | 2026-08-29 | EVIDENCE | scoring-authority | 2026-12-17 (Claude, read-only head/status): unchanged: the 2026-11-28 run found no 1d edge and 5d/10d LOW-DATA, and cannot separate the 08-29 relabel; the decision in this row is still the owner's. About 11 more dates h… | 2026-12-24 |
| AF-20260910-05 | 2026-09-10 | FIX | deploy-reliability | Re-checked 2026-11-27: a Startup-folder `pm2 resurrect` exists; after the 11-23 07:11 boot the pm2 daemon started 08:10, so recovery appears to wait for a login. The admin-installed task is still absent: needs a user de… | 2026-12-10 |
| AF-20260911-04 | 2026-09-11 | INVESTIGATE | infrastructure | open — needs a user decision (admin). Candidate: a Defender exclusion for `D:\DockerData` (a common cause of multi-second fsync on Docker Desktop vhdx); it trades scanning coverage for I/O, so it is the owner's call. Re… | 2026-12-10 |
| AF-20260917-14 | 2026-09-17 | MONITOR | platform-availability | Update 2026-12-21 - still needs a user decision. Every pm2 app received an explicit `Stopping app` at 12:01:37 IST on 12-18 and no daemon ran until 12-20 13:02; who or what stopped it is not established. The host then s… | 2027-01-05 |
| AF-20260930-26 | 2026-09-30 | INVESTIGATE | host-memory | Open - needs a user decision (reopened 2026-11-12 on review). Host commit is now 47.3 of 60.9 GB (78%, was 91%) and DL is retired, but free RAM is 1.8 of 23 GB and the two largest reducible items are the owner's own idl… | 2026-12-10 |
| AF-20261008-30 | 2026-10-09 | DEPENDS | accuracy-honesty-program | 2026-12-17 (Claude, read-only head/status): unchanged; the remaining F simplification steps are approved one by one by the owner, and the declined backfills stay declined. Open - needs a user decision for the remainder… | 2026-12-24 |
| AF-20261017-11 | 2026-10-17 | INVESTIGATE | disaster-recovery / correlated-storage-risk | Owner decided 2026-12-23: keep the second copy on the laptop's other drive (D:), after being told C: and D: are one physical disk. First scheduled copy verified 2026-12-23 23:27 IST (6,297,282,685 bytes on both drives,… | 2027-01-15 |
| AF-20261019-02 | 2026-10-19 | INVESTIGATE | data-coverage / unconsumed-data | 2026-12-17 (Claude, read-only head/status): unchanged: the financial-trend forward test is calendar-blocked to about 2027-04; the open decision is to retire the two fetchers or wire a reader first. Update 2026-11-18 07:… | 2026-12-24 |
| AF-20261021-07 | 2026-10-21 | ACCEPT | repo-hygiene / stale-worktrees | 2026-12-21: four extra worktrees are left (`.claude/worktrees/hermes-config-yaml-error-b4bb87`, `postmerge-schema-20261029`, `bsi-incoming-build-20261215`, `bsi-screener-verify-20261106`); only the first is inside the r… | 2027-01-31 |
| AF-20261025-01 | 2026-10-25 | EVIDENCE | degenerate-input / dead-blend-component | Open, needs a user decision (2026-12-24): AF-20261126-10 is graded, and leaving the constant screener score out (reversal only) orders stocks no better, +0.0010 IC, t 0.42. Recommendation: keep the constant, because nei… | 2026-12-31 |
| AF-20261026-54 | 2026-10-26 | INVESTIGATE | data-coverage / onboarding-candidates | 2026-12-17 (Claude, read-only head/status): unchanged; the owner still has to choose which of the candidates to onboard. Recommendation: onboard one, NSE short-selling disclosures (free, daily, cross-sectional), with it… | 2026-12-24 |
| AF-20261030-05 | 2026-10-30 | EVIDENCE | scoring / risk-veto-direction | 2026-12-21 pre-registered test, look-back read: LOW-DATA, no label changed. Penalty-made Sells minus Holds, Rs 5 cr, 25 entry dates (5 independent): -0.006% at 5 sessions, 95% [-0.75, +0.73]; +0.015% at 1 session, 29 da… | 2027-02-26 |
| AF-20261103-15 | 2026-11-03 | INVESTIGATE | deploy-integrity / shared-live-tree | Open, needs a user decision: run production from a release worktree at a known commit. That cutover restarts every service. Until then, restart only once AF-20261103-04 is committed or the user accepts it. 2026-11-04: t… | 2026-12-10 |
| AF-20261103-05 | 2026-11-03 | FIX | security / network-exposure | 2026-12-08 (Copilot, log review): the Mac dev server, started with the same all-interfaces binding, logged blocked file-read probe requests at 14:24 IST; the dev tooling refused all of them and the request source is not… | 2026-12-10 |
| AF-20261103-07 | 2026-11-03 | EVIDENCE | scoring / regime-step-in-labels | 2026-12-21 pre-registered test, look-back read: LOW-DATA, no weight changed. Fixed 0.54/0.46 weights cut label churn from 13.35% to 12.09% a batch (18.4% to 11.1% on the 5 switch batches), and the Buy list stays between… | 2027-02-26 |
| AF-20261106-04 | 2026-11-06 | EVIDENCE | data-integrity / screener-membership-under-capture | 2026-12-17 (Claude, read-only head/status): unchanged: the replay of screener features from open episodes has not been run; it changes `screener_momentum_score` inputs and needs a rebuilt history plus retrain, so it is… | 2026-12-24 |
| AF-20261112-12 | 2026-11-12 | INVESTIGATE | data / possible-unadjusted-history-10x-seam | 2026-12-17 17:05 (Claude): the residual E2E/MBAPL/KRISHANA/MWL/UEL segments listed below were APPLIED, see AF-20261208-04 for counts and rollback. Recheck: 2026-12-21. Earlier: 2026-12-17 evening (Claude): residual segm… | 2026-12-21 |
| AF-20261112-09 | 2026-11-12 | DECISION | scheduling / feature-refresh-before-its-inputs | 2026-12-17 (Claude, read-only): recommendation is the first option, leave it. ml-daily-ops has failed on 14 of its last 18 runs (12-10 exceeded its 234 min budget), and the rebuild would add about 25 min to that chain o… | 2026-12-24 |
| AF-20261113-30 | 2026-11-13 | INVESTIGATE | sources / tej-upstox-bse-candidates | 2026-12-17 (Claude, read-only head/status): unchanged: the three choices (TEJ free key in the owner's name, BSE-only ingest, Upstox 1-minute candles) are the owner's; I did not sign up for anything. Open - needs a user… | 2026-12-24 |
| AF-20261113-03 | 2026-11-13 | FIX | data-gap / futures-history-and-option-history-stop | 2026-12-17 (Claude, read-only head/status): unchanged. Recommendation: do not schedule the nightly run before `oi_buildup` is graded under a pre-registered test (EVIDENCE first, as the row says); ml-daily-ops fails on 1… | 2026-12-24 |
| AF-20261119-05 | 2026-11-19 | EVIDENCE | data-coverage / first-page-only-screener-membership | 2026-12-17 (Claude, read-only head/status): unchanged; not started. Needs the owner's choice of how many screeners to page (all 736, long-term only, or a per-screener cap) against the request budget before the coverage… | 2026-12-24 |
| AF-20261120-07 | 2026-11-20 | FIX | identity / renamed-symbols-dropped-and-stale-static-ma… | 2026-12-17 ~09:25 IST (Claude; owner: do what is best): recurrence guard shipped. The file already had a live test (`test_live_datasource_nse_equity_master.py::test_live_symbol_change_archive_follows_a_known_rename`; ru… | 2026-12-21 |
| AF-20261129-02 | 2026-11-29 | DECISION | scoring-input / thin-session-blanks-rolling-windows | 2026-12-17 (Claude, read-only): unchanged: `feature_store` still holds 147 rows dated 2026-11-08 (a Sunday, the Muhurat session) while `stock_ohlcv` has 0 bars that day; neighbours have 2,522-2,525 rows. Recommendation… | 2026-12-24 |
| AF-20261205-02 | 2026-12-05 | FIX | jobs / weekend-makeup-skipped-and-saturday-misdated | 2026-12-17 (Claude, read-only): the weekday make-up path works: after the 12-16 22:15 to 12-17 07:57 outage the orphaned ml-daily-ops run was reclaimed and requeued at about 08:47 with no weekend rule involved. The only… | 2026-12-24 |
| AF-20261206-01 | 2026-12-06 | EVIDENCE | feature-definition / two-windows-one-column | Open, needs a user decision: rewrite the stored rows or not, and separate the stored `fii_3d_net` from the score's input. The 10-day and 3-day fix is live and checked 2026-12-24 (Claude): PR 191, `bharat-server` restart… | 2027-01-05 |
| AF-20261206-02 | 2026-12-06 | DECISION | strategy-research / intraday-phase-scope | 2026-12-17 (Claude, read-only head/status): unchanged; waits on the owner's review of the Swing Lab and the choice of intraday protocol and data cadence. Needs a user decision: after reviewing the Swing Lab, confirm the… | 2026-12-24 |
| AF-20261207-02 | 2026-12-07 | EVIDENCE | data-integrity / unflagged-price-basis-errors | 2026-12-17 19:00 (Claude): TMPV APPLIED after the owner allowed the exact command: 93 single-row UPDATEs, each reported UPDATE 1; read back against raw bhavcopy x 0.6 and raw volume / 0.6: 114 of 114 bars from 2025-05 t… | 2026-12-21 |
| AF-20261208-04 | 2026-12-08 | EVIDENCE | data-integrity / production-basis-scan | 2026-12-21 (Claude): the dividend-sized breaks listed here are now tracked, with cause and repair script, in AF-20261221-11. 2026-12-17 17:05 (Claude, on the owner's 'run these repairs'): APPLIED. Rollback is the pre-wr… | 2026-12-21 |
| AF-20261208-13 | 2026-12-08 | EVIDENCE | feature-input-integrity / repeated-neutral-pcr-needs-o… | Evening run and retrain both checked 2026-12-25; open only for the roughly 7,000 other ratios that differ from that day's own. `technical_signals` for 12-24 holds 0 rows at 1.0 (219 real, 2,089 blank of 2,308), and `fea… | 2027-01-05 |
| AF-20261209-25 | 2026-12-09 | INVESTIGATE | schedule / intraday-cron-window-wider-than-session | 2026-12-17 (Claude, read-only): the measurement this row proposes cannot be taken from `job_run_history`: it holds 0 rows with a skip status over the last 14 days for any job, so skips are recorded elsewhere (pm2 log or… | 2026-12-24 |
| AF-20261210-06 | 2026-12-10 | EVIDENCE | temporal / signal-lifecycle-factor-expiry | 2026-12-17 ~09:31 IST (Claude; owner: do what is best): session shadow fixed and live-verified. `_record_session_shadow` now scores with `SHADOW_CAT_WT`, the map the live-membership shadow of AF-20261025-01 already uses… | 2027-01-15 |
| AF-20261212-06 | 2026-12-12 | EVIDENCE | data-integrity / derived-vwap-feature-history | Open, needs a user decision (bulk write to `technical_signals`, then a retrain would see changed history): `intraday_features.py backfill --start 2026-08-01` recomputes each date from the repaired bars. First measure wh… | 2026-12-19 |
| AF-20261212-09 | 2026-12-12 | DECISION | data-source / atlas-families-and-identifier-gaps | Needs a user decision on items 1 and 4 (Recheck: 2026-12-19); deploy: none (docs, ontology definitions and regenerated `docs/ontology`; no service restart needed) | 2026-12-19 |
| AF-20261213-05 | 2026-12-13 | EVIDENCE | measurement / alpha-term-constant-and-benchmark-offset | Open, needs a user decision. Recheck: 2026-12-20. A benchmark change cannot move `screener_momentum_score` (alpha is constant); it changes `outcome_20d` (read only by `screeners.router.ts`) and the sparse `alpha_20d`, s… | 2026-12-20 |
| AF-20261215-01 | 2026-12-15 | FIX | study-grader / stale-preopen-call-validity | Open — needs a user decision: the owner chose on 2026-12-15 to leave this pending until an approved Windows read-only execution context is available. The local grader fix and regression pass are complete; production imp… | 2026-12-22 |
| AF-20261220-03 | 2026-12-20 | INVESTIGATE | data-coverage / core-universe-gaps | Open, needs a user decision: whether to join filings across renames for (c). Recheck: 2026-12-27. | 2026-12-27 |
| AF-20261221-04 | 2026-12-21 | DECISION | measurement / instagram-setups | Open, needs a user decision (Recheck: 2026-12-28). 11 of 12 daily setups fail the frozen rule (2012-2026, 0.30% a round trip, against an equal-weight benchmark and a random-entry control with the same exit). D12 (BTST s… | 2026-12-28 |
| AF-20261221-15 | 2026-12-21 | INVESTIGATE | schema-hygiene / retired-empty-tables | Needs a user decision: drop the three tables with their readers and docs, or keep them. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261221-16 | 2026-12-21 | INVESTIGATE | naming / one-name-two-meanings | Needs a user decision: expose an `rsi_14` name through a `semantic.*` view (migration), keeping the base columns. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261222-82 | 2026-12-22 | FIX | frontend / working-tree-served-as-production | Needs a user decision: the switch is live since 2026-12-23 00:37 IST (b8291512) but off, and the server still logs "serving the working tree through Vite". `npm run web:release` type-checks, builds, opens the page and p… | 2026-12-28 |
| AF-20261222-83 | 2026-12-22 | FIX | platform-availability / no-alert-from-outside | Needs a user decision: the owner creates two free checks and puts their URLs in `.env` (`HEALTHCHECK_PLATFORM_URL`, `HEALTHCHECK_BACKUP_URL`). Close once an alert has arrived from a real missed ping. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261223-42 | 2026-12-23 | EVIDENCE | data-integrity / next-session-price-on-prior-row | Retrained and one normal evening seen, 2026-12-25; open because the live ensemble is still the 12-09 model, trained on the uncleaned columns. The retrain ran 2026-12-25 00:42 to 02:38 IST, both steps exit 0 (`logs/retra… | 2027-01-15 |
| AF-20261224-91 | 2026-12-24 | FIX | data-integrity / et-15m-open-and-close-exchanged | Open, needs a user decision (the regrade). `passes()` now rejects an exchanged session and one with under 70% of the exchange volume, and ET is no longer a default source. Upstox was checked on 63 random days no repair… | 2026-12-28 |

### Deploy-pending (restart / migration needed) (39)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20261107-06 | 2026-11-07 | INVESTIGATE | ml / native-exit-crash | Rechecked 2026-12-21: ml-ensemble-train also succeeded on 2026-12-20 (69.4 min) with no abnormal exit; still no run with signals left to score after training. Recheck: 2026-12-28. Earlier: Rechecked 2026-12-08: `ml-ense… | 2026-12-28 |
| AF-20261115-01 | 2026-11-15 | EVIDENCE | data-coverage / forward-earnings-calendar-thin | Update 2026-11-18 20:10 IST: the scheduled step works; open, EVIDENCE and calendar-blocked to about 2027-02-20 (first useful read mid-December). Tonight's ml-daily-ops step wrote snapshot_date 2026-11-18 with no manual… | 2027-02-20 |
| AF-20261117-14 | 2026-11-17 | EVIDENCE | product / event-inside-hold | Open — EVIDENCE (penalty), calendar-blocked; the tags are live. Measurement run 2026-11-20 16:26 IST (`plan_rule_measure.py --rule events`, h5, since 2026-09-01, 9,240 Buy calls, paired within date): ex-date in window,… | 2027-01-20 |
| AF-20261118-01 | 2026-11-18 | FIX | job-runtime / trendlyne-burst-across-schedules | 2026-12-17 (Claude, read-only): half the close condition is now evidenced. `job_run_history` has 18 ml-daily-ops runs since 11-23 (4 success, 14 failed); none of the failed-step lists names a Trendlyne step (they name e… | 2026-12-24 |
| AF-20261120-06 | 2026-11-20 | FIX | keys / screener-appearances-pk-without-source | Re-checked 2026-11-27: identity capture is live (`screener_appearances` PK includes `source`; migration ran 11-23; server restarted since). Still open only for the source-aware consumers, which wait for the paired repla… | 2026-12-10 |
| AF-20261203-01 | 2026-12-03 | EVIDENCE | measurement / combo-reversal-forward-arm | Calendar-blocked. Rules frozen in `docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md` and hashed into `app_settings['combo_reversal_shadow_protocol']` on its first `--persist` run; weekly cohorts from 2026… | 2027-01-04 |
| AF-20261208-01 | 2026-12-08 | FIX | jobs / factor-backtest-failure-reasons-dropped | 2026-12-12 read: not run today: the only way to produce a real failure is a `factor_backtest.py` job, which takes the exclusive heavy slot and loads the whole price panel while the host has about 1 GB of RAM free and an… | 2026-12-19 |
| AF-20261209-14 | 2026-12-09 | FIX | measurement / live-screener-holdout-not-date-grouped | Rechecked 2026-12-23: merged and on the production host; calendar-blocked. Friday 2026-12-25 is an NSE holiday, when this chain is skipped, so the first Friday run is 2027-01-01. Recheck: 2027-01-02. Earlier: DEPLOY-PEN… | 2027-01-02 |
| AF-20261209-27 | 2026-12-09 | FIX | measurement / factor-edge-effective-date-denominator | Rechecked 2026-12-26: calendar-blocked. The fix is on the production host; the newest re-grade in `factor_edge_history` is from 2026-12-20 20:46 IST, before it, and the next weekly job is due 2026-12-27. Recheck: 2027-0… | 2027-01-02 |
| AF-20261220-08 | 2026-12-20 | FIX | job-reliability / sector-enumerate-timeout | Open, DEPLOY-PENDING: the step now looks up core names plus any stock without a sector or industry (954). Close on a run with no failed step. Recheck: 2026-12-26. | 2026-12-26 |
| AF-20261221-09 | 2026-12-21 | data | data / holiday-calendar-2027-missing | OPEN: calendar-blocked. Recheck: 2026-12-28. 2026-12-21 (Claude): the owner approved loading the official list, and none was found. An extended web search returned only lists marked tentative, and they disagree (Holi 22… | 2026-12-28 |
| AF-20261221-17 | 2026-12-21 | DECIDE | presentation / untested-direction-stated-as-fact | DEPLOY-PENDING, fixed 2026-12-26 (PR 235): the sentences in `fnoService.ts`, the `strength` and `rec` fields of the max-pain alerts, and seven option components now describe positioning and state no direction. Close whe… | 2026-12-28 |
| AF-20261222-02 | 2026-12-22 | FIX | data / names-that-stopped-trading-still-quoted-and-gra… | Deployed: `bharat-server` restarted 08:37:48 and `ml-api` 08:37:54 IST on 2026-12-22 with no job active. Read back: MITTAL is gone from the live Gainers list (it still led at +900% until the 08:38:51 refresh), impossibl… | 2026-12-28 |
| AF-20261222-30 | 2026-12-22 | FIX | jobs / intraday-ranker-does-not-wait-for-its-bars | DEPLOY-PENDING (AF-20261126-10 graded 2026-12-24, so its inputs are free to change): fixed on a branch 2026-12-22 (the ranker waits up to 8 minutes after the slot for the fetch that started in its own cycle, then ranks… | 2026-12-28 |
| AF-20261222-25 | 2026-12-22 | FIX | frontend / buy-levels-beside-a-sell-call | Fixed 2026-12-22 (Claude). No entry, stop or target is given when the canonical call is Sell or Strong Sell. On branch `claude/project-thread-a07y85`; DEPLOY-PENDING until merged and `bharat-server` restarted. Close aft… | 2026-12-23 |
| AF-20261222-26 | 2026-12-22 | FIX | data-correctness / nan-return-counted-as-a-win | Rechecked 2026-12-26: calendar-blocked. No live screener backtest has been stored since the fix; the newest is from 2026-12-17 23:07 IST (the 2026-12-20 date below belongs to a different backtest), and all 37 stored tha… | 2027-01-02 |
| AF-20261223-33 | 2026-12-23 | FIX | frontend / split-shown-as-gap-down | DEPLOY-PENDING (laptop update; the job starts the script fresh, no restart): writer half fixed 2026-12-24, after AF-20261126-10 was graded. `preopen_fetcher.py` leaves the gap empty on a split or bonus ex-date from the… | 2027-01-08 |
| AF-20261224-60 | 2026-12-24 | FIX | performance / data-quality-sweep-takes-the-free-memory | Fix built 2026-12-24 (Claude); DEPLOY-PENDING until `bharat-server` restarts on it. The owner chose to reuse passes. The 12:25 IST sweep on 24 Dec, read from `pg_stat_statements` before and after, read about 5.7 GB. The… | 2026-12-26 |
| AF-20261224-61 | 2026-12-24 | FIX | data-integrity / nifty-basis-is-not-a-futures-price | DEPLOY-PENDING (the script is read fresh by its job, so it is live once the live folder has it). Now uses NSE `nse50_fut`: future and index from the same row, next contract on expiry day, and nothing when NSE gives no p… | 2026-12-28 |
| AF-20261224-62 | 2026-12-24 | FIX | data-integrity / screener-exit-written-in-two-steps | Calendar-blocked (reopened 2026-12-25; it was closed on the repair alone): no Trendlyne screener sync has run on the new code yet, the last was 2026-12-24 18:51 IST. Close when a sync that records exits leaves 0 open ro… | 2026-12-29 |
| AF-20261224-63 | 2026-12-24 | FIX | notification / old-headline-sent-again-every-morning | DEPLOY-PENDING (`bharat-server` restart). A headline is now sent once in 30 days. Stop and target alerts stay once a day, and "<Company>: NSE Announcements", the title of every filing, may repeat on a later day. Close a… | 2026-12-28 |
| AF-20261224-110 | 2026-12-24 | FIX | scoring-input / 52-week-patterns-cannot-fire | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-111 | 2026-12-24 | FIX | scoring-input / average-of-too-few-bars | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-112 | 2026-12-24 | FIX | scoring-input / tied-values-ranked-by-input-order | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-113 | 2026-12-24 | FIX | scoring-input / missing-momentum-scored-as-a-downtrend | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-92 | 2026-12-24 | FIX | data-integrity / intraday-bars-never-compared-with-the… | 2026-12-25 ~03:37 IST: 24 December is checked (run by hand by another session, 03:29): `intraday-day-check` passes, 4,731 of 4,765 core stock-days verified, 34 bad and taken out, 0 unchecked. Still to see: the nightly s… | 2026-12-30 |
| AF-20261224-98 | 2026-12-24 | FIX | ops / idle-process-memory | Read 2026-12-25: `bharat-server` holds 3,989 handles (24,194 before) and 427 MB. The chatbot is off by the owner's choice, so its part cannot be read. Recheck: 2026-12-28. Earlier: DEPLOY-PENDING (restart `chatbot` and… | 2026-12-28 |
| AF-20261225-01 | 2026-12-25 | FIX | performance / nightly-sort-carries-the-screener-list | Fixed: `screener_performance.phase_a_bootstrap` (sender confirmed in the log) picks the newest key per stock and day first and joins the list back. On production, 412,920 identical rows (equal checksums): 14 s and 1,087… | 2026-12-30 |
| AF-20261225-03 | 2026-12-25 | FIX | look-ahead / proxy-fcf-yield-at-todays-price-on-old-ro… | Fixed: the yield, its sign, basis and date are written from the fetch day on for both bases. DEPLOY-PENDING: live at the first run after the laptop pulls main. Proxy yields already stored on past rows are not corrected:… | 2026-12-28 |
| AF-20261225-04 | 2026-12-25 | FIX | data-sources / mf-stock-holdings-hides-refusals | Fixed: a refused page is an error, counted and printed, and more than 15% of them fail the step. DEPLOY-PENDING: live at the first run after the laptop pulls main. Whether the 84 were refused is not known; the next run… | 2027-01-02 |
| AF-20261225-10 | 2026-12-25 | FIX | jobs / holiday-ranking-does-not-wait-for-its-inputs | DEPLOY-PENDING: built 2026-12-25, needs a merge and a `bharat-server` restart. The holiday ranking now waits, up to 2.5 h, for the `ml-daily-ops` run of its own batch. Proof to collect: the next weekday holiday, ranking… | 2027-01-27 |
| AF-20261225-07 | 2026-12-25 | FIX | data-integrity / iv-hv-ratio-empty-and-hidden | The NaN half is live (the script is read fresh); the step now runs after the stock IV pass, DEPLOY-PENDING (`bharat-server` restart). Run by hand on 2026-12-25 for 12-24: 224 ratios, 0 NaN (0 and 2,308 before). The rati… | 2026-12-29 |
| AF-20261225-30 | 2026-12-25 | FIX | scoring-input / put-call-ratio-of-any-age | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-31 | 2026-12-25 | FIX | scoring-input / old-news-counted-as-recent | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-32 | 2026-12-25 | FIX | ml-input / news-average-filled-forward | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-26 | 2026-12-25 | FIX | frontend / invented-deal-price-change | Open, DEPLOY-PENDING: the invented 0% is gone from the live page (PR 227, read back 2026-12-25). The same read-back found that 20 of 36 insider and investor rows carry the BSE scrip code as their symbol, so they link to… | 2026-12-29 |
| AF-20261225-60 | 2026-12-25 | FIX | data-retention / database-size | Open, DEPLOY-PENDING: code in this change stops creating four of the indexes, drops all ten (`20261226005000_drop-spare-indexes.cjs`) and keeps ET Marketstats metrics 7 days, not 30. The owner then asked whether the unr… | 2026-12-26 |
| AF-20261226-01 | 2026-12-26 | FIX | data-correctness / one-broker-call-counted-under-sever… | Fixed: a row is kept only when the target in its heading is the target served, with the report's file name settling ties (200 live rows: one broker left in 36 of 38 repeated groups, the file name settles 2; three report… | 2026-12-30 |
| AF-20261226-02 | 2026-12-26 | FIX | data-sources / broker-calls-from-news-not-stored | Built: `newsBrokerCalls.ts` reads calls from the 15-minute news cycle plus five Google News searches into `news_broker_calls`, with publication and first-seen times. Business Standard (needs a feed-reader header) and ET… | 2026-12-30 |

### Calendar-blocked (waiting on elapsed time) (53)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-19 | 2026-09-27 | EVIDENCE | measurement | OPEN — calendar-blocked, and correctly so. Re-check once the 15d SIDEWAYS panel reaches ~20 EFFECTIVE dates (~300 raw dates at h=15; not before ~2027 at current cadence) and the bad-news bucket is not 3-5x smaller than… | 2026-12-10 |
| AF-20260930-14 | 2026-09-30 | FIX | data-freshness | 2026-12-21 read: not converging any more. Of 2,575 ACTIVE names, 257 have no daily row (273 on 12-12), 426 are older than 30 days (402), 1,225 older than 14 days (1,132), oldest 11-17. The 12-18 slice of 110 names was l… | 2027-01-08 |
| AF-20261003-08 | 2026-10-03 | EVIDENCE | measurement | Partly run 2026-10-05: experiments 1 and 10 done, 6 calendar-blocked, 3 and 8 not built. (1) `factor_backtest.py --by-regime` added (point-in-time Nifty trend x vol regimes, NOT the stored `market_regimes`, whose 681/72… | 2026-12-10 |
| AF-20261007-05 | 2026-10-07 | EVIDENCE | measurement | OPEN - measurement done, action calendar-blocked. Confirms `measurement.md`'s standing verdict on `unified_score` by a third route (open-entry, non-overlapping, liquidity-stratified), and adds two things it did not have… | 2026-12-10 |
| AF-20261008-05 | 2026-10-08 | EVIDENCE | scoring-information | Open - calendar-blocked until 2027-02-26 (the redefinition needs the same forward-test arbiter as AF-20261007-05); the misleading presentation is fixed now. The 'most accurate tier' wording on the Top Picks filter and t… | 2027-02-26 |
| AF-20261008-16 | 2026-10-08 | EVIDENCE | ranker-overlays | 2026-11-03 re-check: `CONTEXT.md` now states what the blend and the refusal do today (verified on the 2026-11-02 run). Unchanged otherwise; the unblock date stands. Earlier state: Open - EVIDENCE + calendar-blocked unti… | 2027-02-26 |
| AF-20261008-17 | 2026-10-08 | EVIDENCE | probability-honesty | Shadow refit started 2026-10-29 (user decision): `ml_calibration.shadow_recalibrate_per_horizon` fits one isotonic calibrator per horizon (same WIN vs LOSS/STOP_LOSS target, technical source, 0.5 excluded, same point-in… | 2027-02-26 |
| AF-20261008-21 | 2026-10-08 | EVIDENCE | regime-honesty | Open - EVIDENCE (regime labels set the weights). Measured now: the lag against the 200DMA and the zero-fill. The fixes (5d return from closes, retrain decoupled from DL, flag backfilled rows) change labels and therefore… | 2026-12-10 |
| AF-20261008-22 | 2026-10-08 | EVIDENCE | ml-macro-features | Run 2026-11-28, calendar-blocked (LOW-DATA). Rule fixed first (`docs/audits/2026-11-28-overdue-measurements-preregistration.md`); script and output in `research/out/macro-ablation-20261128/`. 191,207 h5 rows, 99 labelle… | 2027-02-01 |
| AF-20261008-25 | 2026-10-08 | EVIDENCE | unmeasured-veto | Open - EVIDENCE + calendar-blocked until 2027-02-26. Correction 2026-10-30: date-only `screener_membership_snapshot` cannot establish a point-in-time set when same-day runs union; see AF-20261030-10. The veto flag is no… | 2027-02-26 |
| AF-20261008-27 | 2026-10-08 | EVIDENCE | over-engineering | Update 2026-10-29: the phased redesign is written up in `docs/redesign-plan-2026-10-29.md` (point-in-time master, one research harness, portfolio construction replacing the blend, data-surface cut, orchestration), with… | 2027-01-22 |
| AF-20261008-39 | 2026-10-10 | EVIDENCE | macro-series | Read 2026-11-28, depends on AF-20261008-22. BRENT and USDINR `ret_5d` are NULL on all 111 rows since 07-01; `GIFT_NIFTY` and `GIFTNIFTY` differ on 92 of 100 shared dates (91 by more than 0.5 point). The ablation is LOW-… | 2027-02-01 |
| AF-20261008-42 | 2026-10-11 | EVIDENCE | preregistered-shadow-arm | Open - EVIDENCE + calendar-blocked until 2027-06-30. Pre-registered 2026-10-11 before any Q2 value was parsed: weekly cohorts of consolidated reporters (ADT >= Rs10cr), first-reported PAT growth YoY from the filing's ow… | 2027-06-30 |
| AF-20261013-07 | 2026-10-13 | EVIDENCE | model-calibration / no-edge | Open; no threshold, weight or score was changed. The existing zero-dispersion guard dynamically excludes the engine. Correct work is a coordinated horizon-specific label/calibration contract and forward-measured retrain… | 2027-02-26 |
| AF-20261027-06 | 2026-10-27 | EVIDENCE | earnings-season / forward-test | Open - calendar-blocked. Rule frozen in `PROTOCOL['price_lead']` (ep-v2): cohorts whose first reaction is on or after 2026-10-28, one-sided t >= 1.65 over at least 10 results-weeks. Graded nightly in `earnings_preview_b… | 2027-02-20 |
| AF-20261026-73 | 2026-10-27 | EVIDENCE | trading / forward-proof | Open - calendar-blocked until >= 60 forward sessions (earliest ~2027-01-22). Built: `paper_book.py` - a frozen 10-name selective low-turnover long book on the published ranking and on reblend_no_ml, 16 bps/side, graded… | 2027-01-22 |
| AF-20261103-12 | 2026-11-03 | INVESTIGATE | model-promotion / hmm-swap-steps-labels | Rechecked 2026-12-23: calendar-blocked on the first promoted candidate. The live file is still from 2026-10-25 and the candidate from 2026-11-08. Recheck: 2026-12-28. Earlier: Update 2026-11-17: no swap has happened: `h… | 2026-12-28 |
| AF-20261108-02 | 2026-11-08 | EVIDENCE | strategy-research / multi-horizon | Open - EVIDENCE. Next: establish point-in-time feature availability and run identical-universe paired price-plus-delivery versus component comparison with chronological separation and costs; test intraday and long-horiz… | 2026-12-10 |
| AF-20261111-02 | 2026-11-11 | EVIDENCE | preregistered-shadow-arm / sizing | Open - calendar-blocked until 60 forward sessions from 2026-11-12 (earliest ~2027-02-09). Re-check `app_settings['sizing_shadow_report']`; never change PROTOCOL in place (exit 2 = drift, start a version 2). Nothing touc… | 2027-02-09 |
| AF-20261117-16 | 2026-11-17 | EVIDENCE | product / exit-downgrade-events | Run 2026-11-28, calendar-blocked (LOW-DATA). `plan_rule_measure.py --rule downgrade`: 10,516 Buy calls since 09-01, 4,895 downgraded inside the window (4,878 to Hold, 17 to Sell); exit minus hold +0.05% a trade, t 0.08,… | 2027-02-15 |
| AF-20261118-03 | 2026-11-18 | EVIDENCE | scoring / uniform-signal-quality-multiplier | Measured 2026-12-03 (T1, `docs/audits/2026-12-03-unblocked-measurements-preregistration.md` with its amendment; output `research/out/unblocked-20261203/``rest.txt`); open, EVIDENCE, calendar-blocked. Recheck: 2027-01-15… | 2027-01-15 |
| AF-20261119-08 | 2026-11-19 | EVIDENCE | learning-loop / follow-up-arms | Open — calendar-blocked (EVIDENCE). Shadow arm `reblend_sector_rs_gate` (x0.7 haircut on RS_20d < 0, fail-open on NaN) now monitored nightly by `ranker_challenger_gate.py`. Other arms unblock when `call_attribution_summ… | 2026-12-10 |
| AF-20261126-15 | 2026-11-26 | EVIDENCE | measurement / forward-shadow-arm-gap-up-delay | Rechecked 2026-12-23: calendar-blocked. 14 of 150 days graded, mean D -0.031, t -0.10, LOW-DATA. Recheck: 2027-03-31. Earlier: Open: calendar-blocked (updated 2026-11-27). Protocol frozen in production (`app_settings['g… | 2027-03-31 |
| AF-20261202-02 | 2026-12-02 | EVIDENCE | measurement / forward-test-low-data | Calendar-blocked. At about one graded date per session the 5-day horizon needs about 100 graded dates, so roughly 69 more sessions: about mid-March 2027 (estimate, from session counts, not computed with the holiday cale… | 2027-01-04 |
| AF-20261203-10 | 2026-12-03 | EVIDENCE | data-collection / no-continuous-session-orderbook | Built 2026-12-03: `nse_orderbook_depth_fetcher.py` (NSE quote service, five levels each side; MoneyControl's depth route is BSE only), table `nse_orderbook_depth` (migration applied to production), three sweeps a day at… | 2027-03-01 |
| AF-20261203-13 | 2026-12-03 | FIX | data-integrity / regime-rows-on-non-session-dates | Rechecked 2026-12-08: 0 `market_regimes` rows in 2026 lack a NIFTY50 bar, but `regime-detector` has run only on trading days since the fix, so the holiday path is still unseen. Calendar-blocked until a weekday holiday (… | 2026-12-28 |
| AF-20261204-04 | 2026-12-04 | FIX | data-integrity / price-repair-leftovers | 2026-12-06: part (1) done and read back. `feature_engineering.py --symbols <77> --lookback 2200` ran 16:49 IST (inside the 16:00-18:50 window; log `scratchpad/fe_rebuild.log`): 104,292 rows for 77 symbols (the 67 in `re… | 2026-12-13 |
| AF-20261208-12 | 2026-12-08 | INVESTIGATE | datasource-qualification / mac-capture-is-not-windows-… | 2026-12-12 read: the Mac read is superseded by production readings (AF-20261208-17 closed 12-10): data-quality run 2026-12-12 16:13 IST has 0 fail and 9 warn, the production script failure inventory since 12-09 17:08 ho… | 2026-12-19 |
| AF-20261210-16 | 2026-12-10 | EVIDENCE | measurement / low-data-backlog-and-stale-usable-rows | Open, calendar-blocked: 61 columns still LOW-DATA, clearing h5 at 100 dates in about 24-38 sessions. 2026-12-11 07:48 IST the re-grade ran and was persisted (`factor_edge.py --table technical_signals --entry open --hori… | 2027-01-18 |
| AF-20261211-04 | 2026-12-11 | EVIDENCE | measurement / preopen-rows-in-gate-history | Open, calendar-blocked: needs about 20 graded pre-open sessions to compare the gate's trailing edge with and without pre-open rows (count by `computed_ts` 02:20 UTC). Recheck: 2026-12-31 | 2026-12-31 |
| AF-20261211-06 | 2026-12-11 | FIX | data-freshness / unscheduled-candidate-source | Open, calendar-blocked until the first scheduled run (2027-01-22 01:00 IST). DEPLOYED 2026-12-12 16:21 IST (commit b878d65a; `bharat-server` restarted with 0 active jobs across 76 queues; BullMQ scheduler read back afte… | 2027-01-23 |
| AF-20261212-10 | 2026-12-12 | EVIDENCE | data-source / trendlyne-sector-industry-api-live | Rechecked 2026-12-21: tl-sector-map succeeded 2026-12-20 13:34 and both freshness checks pass, but `tl_sector_members` holds 150 of 156 lists. Recheck: 2026-12-27. Earlier: Open, calendar-blocked: read `job_heartbeat` `… | 2026-12-27 |
| AF-20261213-08 | 2026-12-13 | FIX | measurement / survivorship-fill-admits-etfs-entitlemen… | Open - Calendar-blocked until 2026-12-20 (Recheck: 2026-12-20; a Sunday, because available RAM was 1.1 GB on 2026-12-17 and the rerun loads two 1.9 GB panels): the three-arm rerun (`research/out/af-20261213-08/rerun.py`… | 2026-12-20 |
| AF-20261217-08 | 2026-12-17 | EVIDENCE | measurement / market-lab-agreement-shadow-verdict | Open - calendar-blocked; recorder DEPLOYED 2026-12-17. Table `market_lab_agreement_shadow` (migration `20261217100000`, applied to production) seeded with 172 rows (73 agree, 25 disagree, 74 neutral, 0 unmatched; 0 rows… | 2027-02-10 |
| AF-20261217-12 | 2026-12-17 | EVIDENCE | measurement / closed-at-high-forward-arm | Calendar-blocked (futility look ~Dec 2027, verdict ~early 2031). Rules frozen in `docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md`, hashed into `app_settings['closed_at_high_shadow_protocol']` on the fir… | 2027-01-04 |
| AF-20261220-05 | 2026-12-20 | FIX | performance / core-universe-collection-cut | Open, calendar-blocked: the other fetchers' timings come from their next runs; training on rows liquid at the time (`liquid_rows`) is under test against the full-list model. Recheck: 2026-12-27. Note 2026-12-20 21:45: t… | 2026-12-27 |
| AF-20261220-19 | 2026-12-20 | EVIDENCE | measurement / bonus-caution-forward-test | Open, calendar-blocked: forward test frozen in `docs/audits/2026-12-20-bonus-caution-forward-preregistration.md`; counts announcements from 2026-12-21, one verdict at 100 graded or 2028-12-31. No recommendation changes… | 2027-06-30 |
| AF-20261220-20 | 2026-12-20 | INVESTIGATE | performance / fetcher-runtime | Open, calendar-blocked: the next monthly run gives a second timing; compare it per stock with vendor response time. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261221-02 | 2026-12-21 | EVIDENCE | measurement / turn-of-month-shadow | Open, calendar-blocked: the owner approved the forward shadow on 2026-12-21 (`docs/audits/2026-12-21-turn-of-month-forward-preregistration.md`, `research/out/deep-history-20261221/tom_forward.py`, which reproduces the 2… | 2027-01-31 |
| AF-20261221-07 | 2026-12-21 | data | data + frontend / orderflow-confirmation | Read 2026-12-25: rows arrive. 50 stocks a day on 12-22, 12-23 and 12-24, from 09:16 or 09:17 to 15:31 IST; unclear share 1.4%, 1.5% and 1.1%; captured volume against the exchange's day, median 0.92, 0.93 and 0.95 (lowes… | 2027-03-22 |
| AF-20261221-10 | 2026-12-21 | FIX | data-integrity + measurement / dividend-basis-writers-… | OPEN: calendar-blocked until the next scheduled gap-fill runs the new code. Recheck: 2026-12-28. Check: non-suspect bars dated after 2026-12-21 that `split_only`/`split_dividend` writers stored 0.1-15% below the bhavcop… | 2026-12-28 |
| AF-20261222-70 | 2026-12-22 | FIX | data-integrity / yahoo-scaled-bars-still-writable | Rechecked 2026-12-26: calendar-blocked, 2 of 5 sessions clean. On 2026-12-23 and 24, 5,137 non-suspect bars (EQ 4,758, BE 317, BZ 62) were compared with the official file; the only one off is SBCL on 2026-12-23, explain… | 2027-01-02 |
| AF-20261222-41 | 2026-12-22 | FIX | memory / server-memory-limits-reach-only-the-launcher | 2026-12-25: first evening run read from `[MEMORY]`, in the process started 2026-12-24 18:15 IST. `heapUsed` peaked at 540 MB at 21:31 and its low points stayed between 427 and 462 MB from 19:46 to 00:31, so no growth ov… | 2026-12-28 |
| AF-20261222-43 | 2026-12-22 | FIX | performance / serial-bulk-fetch-and-history-rewrites | 2026-12-25 03:35 IST: the other four were run by hand on the owner's word, all exit 0 and no refusal logged, but with little to ask: `mf_holdings` 0 (931 fresh), `financial_ratios` 6 of 6, `working_capital` 83 without d… | 2027-01-02 |
| AF-20261222-60 | 2026-12-22 | FIX | realtime / overnight-news-never-flagged | Fixed: news counts from `generated_at`. Merged as da970d96 (PR 169), live since the 2026-12-23 00:37 IST restart. Calendar-blocked: read back 2026-12-23 11:31 IST, but no bearish headline on a published pick fell betwee… | 2026-12-28 |
| AF-20261224-40 | 2026-12-24 | FIX | scheduling / ranking-waits-for-steps-it-does-not-read | Calendar-blocked; deploy-pending (merge, then a `bharat-server` restart). The 22 steps run in `ml-nightly-extras`, queued when the core run ends; scripts, arguments and core order unchanged. Measurement, reader map and… | 2027-01-04 |
| AF-20261224-41 | 2026-12-24 | FIX | scheduling / ranking-checks-two-of-six-inputs | Calendar-blocked; deploy-pending (merge, then a `bharat-server` restart). All six are in `RANKER_UPSTREAM`; the start stays 22:30 IST and the wait stays at most 40 min (owner decision 2026-12-24). Close after five tradi… | 2027-01-04 |
| AF-20261224-80 | 2026-12-24 | FIX | agents / morning-alpha-credits-passing-mentions | Live since the 2026-12-24 15:35:14 IST `bharat-server` restart on 8679706c (health 200); calendar-blocked until the next Morning Alpha run. Tested on the live version: 39 pytest and 38 vitest passed; on the old code the… | 2026-12-28 |
| AF-20261225-02 | 2026-12-25 | EVIDENCE | measurement / forward-paper-test-10-session-liquid-buys | Calendar-blocked. `liquid_hold_shadow.py` rules are frozen in `app_settings` (`liquid_hold_shadow_protocol`, 2026-12-25 03:04 IST); the nightly step and `liquid-hold-shadow-freshness` went live with the `bharat-server`… | 2027-01-18 |
| AF-20261225-08 | 2026-12-25 | FIX | data-sources / yahoo-ticker-map-names-that-do-not-exist | Fixed: the three entries are gone, so each stock is asked for under its own ticker; live for spawned runs. Calendar-blocked: close when the next scheduled gap-fill logs no FSN.NS. Recheck: 2026-12-29 | 2026-12-29 |
| AF-20261225-21 | 2026-12-25 | FIX | ml / confluence-trainer-reads-todays-ranks | Fixed: the trainer reads `quant_scores_history` strictly before the signal date (history from 2026-08-12, older rows take the default 50). Live on the next nightly `--train`, no restart needed. The gate held honest retr… | 2026-12-29 |
| AF-20261225-22 | 2026-12-25 | FIX | ml / ensemble-trainer-reads-todays-sector-earnings | Fixed: the three training queries select NULL for these figures, so a retrain drops or ignores the four features until a history table exists; scoring uses each saved model's own feature list. A `fetched_at` cut-off was… | 2026-12-28 |
| AF-20261225-13 | 2026-12-25 | ACCEPT | security / lightgbm-crafted-model-file | Open, calendar-blocked: 4.7.0 is the newest release and no fixed one exists. Not reachable here today: we load only models we trained, and no code in `src/server`, `scripts`, `backend-python/app` or `bharat_alpha/src` a… | 2027-01-25 |

### Depends on another row (7)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260905-15 | 2026-09-05 | — | scheduling | open, deliberately not actioned — depends on another change landing first. Revisit when `reconcile_stock_ohlcv_from_bhavcopy.py`'s documented cutover completes and bhavcopy becomes authoritative: at that point `dl-featu… | 2026-12-10 |
| AF-20261001-48 | 2026-10-01 | DEPENDS | measurement | Update 2026-10-29: the calibrator half of this row now has a forward shadow (see AF-20261008-17, `calibration_shadow`, per-horizon fits, test `src/server/tests/test_calibration_shadow.py`). The reward/online-learner poo… | 2026-12-10 |
| AF-20261113-29 | 2026-11-13 | EVIDENCE | sources / trendlyne-replacement-plan | Update 2026-11-19 (owner asked for alternate vendors after the bulk-endpoint work, AF-20261119-03): searched the urls-explorer catalog built 2026-11-18 (`data_dictionary.csv`, 28,892 fields over the 1,068 endpoints that… | 2026-12-10 |
| AF-20261113-28 | 2026-11-13 | FIX | data-integrity / nse-mcp-corporate-action-authority | Update 2026-11-15: a second independent authority exists and is open. TEJ `https://api.tejhq.dev/v1/actions/{SYMBOL}` (no key, anonymous, plain GET) returns per-symbol actions with exchange, isin, ex_date, record_date,… | 2026-12-10 |
| AF-20261208-06 | 2026-12-08 | FIX | writes / keyed-update-deadlock-with-compression-policy | Rechecked 2026-12-23: depends on AF-20261208-10. The writer completes nightly on this host (15 s on 12-22) and the service logs kept from 12-12 on hold no `DeadlockDetected`. The retry itself has not been seen in use. R… | 2027-01-05 |
| AF-20261210-02 | 2026-12-10 | FIX | deploy / pulled-changes-not-deployed-or-reported | 2026-12-12 read: needs an owner decision, not a patch: enabling `core.hooksPath .githooks` plus `DEPLOY_ON_PULL=1` on this host makes every `git pull` migrate, install, build and restart services (when idle), so it chan… | 2026-12-19 |
| AF-20261224-93 | 2026-12-24 | FIX | data-integrity / two-split-factors-differ-from-the-ven… | Open, depends on AF-20261224-92: BOSCHLTD is tracked in AF-20261224-97 (split and bonus on one day); this row covers TEMBO. 65 stock-days (BOSCHLTD 42, TEMBO 23) cannot be matched to the exchange at the stored factor an… | 2026-12-28 |

### Evidence / measurement required (40)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260913-07 | 2026-09-13 | EVIDENCE | ml-input-quality | Open -- changes scores, so measure first (`measurement.md`). Measurement plan: retrain the ensemble with the null guard applied to PRE-fill coverage (and, as a second arm, missingness indicators instead of defaults), co… | 2026-12-10 |
| AF-20260926-08 | 2026-09-26 | EVIDENCE | feature-definition | OPEN — deliberately not changed in this pass. Flipping `feature_engineering._merge_sentiment` to the continuous definition would silently redefine a populated column mid-flight: the trained DL checkpoints and the per-sy… | 2026-12-10 |
| AF-20260927-18 | 2026-09-27 | EVIDENCE | ml-model | OPEN — measured, not yet actionable without a modelling decision. Not a mechanical fix: it changes what the ML label predicts, which per `ml-model-bugs.md` freezes the promotion gate (CV is only comparable within one ta… | 2026-12-10 |
| AF-20261004-07 | 2026-10-04 | EVIDENCE / INVESTIGA | scoring-input-integrity | Open - pending the next live run (code fixed 2026-11-12, spawn-per-run so no restart). `fetch_earnings_dates` returned early when MoneyControl timed out, so `_backfill_days_to_results` (which derives days_to_next_result… | 2026-12-10 |
| AF-20261021-03 | 2026-10-21 | EVIDENCE | data-integrity / warm-up-zero-fill | Rechecked 2026-12-23, open, EVIDENCE: still written daily for one column. `above_sma200` is 0 with `sma200` NULL on 356 to 359 of about 2,590 rows on each session from 12-16 to 12-22; `adx` has no zeros. Recheck: 2027-0… | 2027-01-05 |
| AF-20261024-03 | 2026-10-24 | EVIDENCE | API-performance / diagnostics | Rechecked 2026-12-23, open, EVIDENCE: one production read took 6.8 s, under the 15 s limit. Behaviour during a backup or cold start is still unmeasured. Recheck: 2027-01-05. Earlier: Query/UI repairs deployed 8a3bb6f2;… | 2027-01-05 |
| AF-20261024-04 | 2026-10-24 | EVIDENCE | unconsumed-data / alpha-research | Archive applied and shadow consumer implemented 2026-10-24; alpha promotion remains EVIDENCE-gated. Append-only fundamental_observations captures INSERT/UPDATE on all four source projections and seeded 39,945 BASELINE r… | 2026-12-10 |
| AF-20261026-45 | 2026-10-26 | EVIDENCE | data-honesty / label-economics | Open (EVIDENCE). Not acted on deliberately: a classification-threshold change measured on the same 41 days as AF-20261026-44's weight change would stack two fits on one sample, and the Strong-vs-Buy gap is not significa… | 2026-12-10 |
| AF-20261028-07 | 2026-10-28 | EVIDENCE | position-sizing / unvalidated-breakout-path | Open: determine contribution on actually sized longs using the same batch and evaluate size with and without the breakout leg against frozen forward outcomes, realistic costs and matched risk; do not infer an incrementa… | 2026-12-10 |
| AF-20261028-06 | 2026-10-28 | EVIDENCE | position-sizing / assumed-edge-and-misleading-monitor | Open: replay the actual pre-cost positive positions and attribute cost-driven zeroes separately; evaluate horizon-matched net expected return, cost uncertainty and an abstain rule before changing live sizing. Retain the… | 2026-12-10 |
| AF-20261030-19 | 2026-10-30 | EVIDENCE | analyst-estimates / same-day-partial-replacement | Design append-only per-source estimate observations with trustworthy captured times and decision-input links; distinguish unavailable, failed and genuinely withdrawn fields. Validate point-in-time joins and source-speci… | 2026-12-10 |
| AF-20261030-16 | 2026-10-30 | EVIDENCE | data-provenance / news-first-observed | Preserve immutable first observation plus versioned content and link changes prospectively, and associate the exact visible item versions with the decision before using news in point-in-time replays. Audit existing hist… | 2026-12-10 |
| AF-20261030-13 | 2026-10-30 | EVIDENCE | recommendation-review / selected-wrong-calls | Individual capture, cutoff, measurement and veto issues are tracked by AF-20261030-03 through -05 and -09 through -12. Evaluate event surprise, engine conflicts, liquidity and gap-aware execution prospectively across fu… | 2026-12-10 |
| AF-20261030-11 | 2026-10-30 | EVIDENCE | signal-accuracy / mutable-precursors | Capture and version the relevant precursor values with trustworthy observation times prospectively, validate against frozen decision cutoffs and use them for attribution or replay only when availability is proven. Do no… | 2026-12-10 |
| AF-20261030-09 | 2026-10-30 | EVIDENCE | measurement / ex-post-price-floor | Measure an aligned prior-session price-floor cohort and its exclusions before changing the historical report definition; version the methodology and avoid comparing unlabelled mixed-method trends. Preserve the separatel… | 2026-12-10 |
| AF-20261103-11 | 2026-11-03 | EVIDENCE | scoring-input / regime-read-before-final | Reopened 2026-12-03 (review): the closure earlier today rested on a wrong mechanism. Open, EVIDENCE. Recheck: 2026-12-10. Measured: `market_breadth` for day D is written by `ml-daily-ops` at about 19:50 IST, after the 1… | 2026-12-10 |
| AF-20261103-13 | 2026-11-03 | EVIDENCE | position-sizing / removed-engine-drives-size | Open - EVIDENCE. Decided 2026-11-04 under the user's instruction to use best judgement: keep the tilt, change nothing. No user reads this size as advice: `scoringService.ts` returns `position_size_pct: null` with `posit… | 2027-01-22 |
| AF-20261103-17 | 2026-11-03 | EVIDENCE | scoring-input / cross-date-regime-pick | Open - EVIDENCE: read-only 2026-11-04 replay of the currently stored 2026-10-30 and 11-02 rows, using the production probability ordering with a latest-date tie break, selected the earlier row for 184 of 2,162 symbols;… | 2026-12-10 |
| AF-20261103-08 | 2026-11-03 | EVIDENCE | measurement / flat-grading-cost | Measured 2026-11-03, open as EVIDENCE: all LOW-DATA (14 windows at 1 session, 2 at 5, none at 15; costs start 2026-10-12, 98.1% coverage). The nightly scorecard now reports each signal's own cost beside the flat 0.30% a… | 2026-12-10 |
| AF-20261104-01 | 2026-11-04 | EVIDENCE | measurement / post-run-input-archive | Open: capture the exact values and identities actually consumed by each decision at a trustworthy boundary, then prove a later source mutation cannot alter their replay. The local archive change labels new manifests as… | 2026-12-10 |
| AF-20261119-23 | 2026-11-19 | EVIDENCE | data-timing / annual-only-earnings-surprise | Open - EVIDENCE: a quarterly net-profit surprise is a new model input; at least one reader (`feature_engineering.py` ~L937) does not filter `stock_earnings_beats` by period_type, so it cannot be added to that table with… | 2026-12-10 |
| AF-20261119-12 | 2026-11-19 | EVIDENCE | product / portfolio-risk-view | Open (EVIDENCE) — display diagnostics deployed & verified 2026-11-25: `bharat-server` restarted (PID 28536, uptime 14h); live `getBuyBookRisk` returned `{names: 4, sessions: 120, beta: 1.07, annualVolPct: 20.3, avgPairC… | 2026-12-10 |
| AF-20261130-03 | 2026-11-30 | EVIDENCE | data-correctness / closing-auction-session-not-handled | Rechecked 2026-12-08: impact still not measured. One related reading, not investigated: the HeatCharting bridge's last RELIANCE depth event at 15:31 IST had best bid 1344 above best ask 1296.5. Recheck: 2026-12-15. Earl… | 2026-12-15 |
| AF-20261203-03 | 2026-12-03 | EVIDENCE | measurement / unused-sources-standard-test | Measured 2026-12-03 (pre-registered `docs/audits/2026-12-03-unused-sources-preregistration.md`, output `research/out/unused-sources-20261203/`; harness gate 30/30). Eleven tests, Holm at 5%: price-target upside and revi… | 2027-02-15 |
| AF-20261204-07 | 2026-12-04 | EVIDENCE | macro-feature / eco-calendar-today-only | Rechecked 2026-12-23, open, EVIDENCE: unchanged, no future dates. The 12-22 evening fetch returned 0 events and the latest stored event is 12-21. The search for a source with future dates is still not done. Recheck: 202… | 2027-01-05 |
| AF-20261208-08 | 2026-12-08 | EVIDENCE | measurement / smc-avoid-filters-production | Open. Next action: on the production host, re-run `research/out/smc-structure-20261208/run_study.py` unchanged against the production `stock_ohlcv` (same frozen hashes), then grade the four as pre-registered. Even a rep… | 2026-12-22 |
| AF-20261209-12 | 2026-12-09 | EVIDENCE | temporal / live-screener-run-not-synchronous | Open — EVIDENCE: measure within-run membership/price drift and re-grade combos using an aligned point-in-time definition before trusting same-run combinations or retraining on them. Actual within-run drift was not queri… | 2026-12-10 |
| AF-20261209-23 | 2026-12-09 | EVIDENCE | classification / screener-cci-overbought-bias-conflict | Open — EVIDENCE: do not relabel until a new pre-registered replay supports it. The prior 2026-11-21 semantic relabel replay and 2026-11-27 bias-pin replay both met the harm rule. No label, score or model input changed.… | 2026-12-10 |
| AF-20261209-28 | 2026-12-09 | EVIDENCE | measurement / factor-edge-pooled-auc-and-tail-omission | Open, EVIDENCE, half fixed 2026-12-22: `hit_auc` is now the mean of per-session AUCs, so a score whose level moves between sessions no longer gains from it. It has decided no verdict since 2026-12-11 (AF-20261210-15). `… | 2026-12-28 |
| AF-20261209-29 | 2026-12-09 | EVIDENCE | measurement / factor-edge-unadjusted-verdict-family | Open — EVIDENCE: define the promotion-relevant test family and re-evaluate verdicts with calibrated date-level inference and multiplicity control before interpreting `USABLE` as evidence of edge. No threshold or gate wa… | 2026-12-10 |
| AF-20261210-05 | 2026-12-10 | EVIDENCE | feature-definition / days-since-dividend-stepwise-stale | Open, EVIDENCE: changing a model input's values needs the paired replay (`measurement.md`, audit-loop learner replay) before it lands. Next: confirm the carrier, then recompute daily from `corporate_actions` (MAX ex_dat… | 2026-12-14 |
| AF-20261212-11 | 2026-12-12 | EVIDENCE | feature-coverage / screener-streak-counts-two-of-four-… | Open, EVIDENCE: a model input changes only with paired replay evidence (`measurement.md`). Next: count how many symbol-days would gain or lose a streak value if ETNow and ET Marketstats entries and exits were derived fr… | 2026-12-26 |
| AF-20261215-04 | 2026-12-15 | EVIDENCE | measurement / pynecore-intrabar-retest-changes-signal-… | Open — EVIDENCE: freeze the daily signal decisions and replay fills separately, or prove an adapter preserves those decisions; require the full daily-input identity control to match before reading any retest result. The… | 2026-12-22 |
| AF-20261220-12 | 2026-12-20 | EVIDENCE | data-quality / stale-yahoo-market-cap | Open, EVIDENCE: left as is because the effect is small. `market_cap_style` carries a weight of 0.0099 and the only floor is Rs 500 crore. Fix if a size filter or position limit starts to use it. Recheck: 2027-01-20. | 2027-01-20 |
| AF-20261221-27 | 2026-12-21 | EVIDENCE | jobs / one-off-connection-timeouts | Both recovered without action. The 12-18 session had already been loaded on 12-20, so the failed run lost no data. Reopen as FIX if either returns while the host is awake and no large folder is being deleted. Recheck: 2… | 2027-01-05 |
| AF-20261222-11 | 2026-12-22 | EVIDENCE | measurement / preregistered-study-never-ran | Open, EVIDENCE: no result exists. To run it, delete `run.log` and run `run.sh` outside market hours and the evening chain. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261224-114 | 2026-12-24 | EVIDENCE | scoring-rule / setups-stored-as-no-pattern | Open: EVIDENCE. Arms `KEEP_ALL`, `KEEP_ACTIVE` and `BOTH` ran once on 2026-12-25 in a replay that was INVALID, so nothing is decided; none reached t 2.39. Needs new dates, not a re-run on the same ones. Recheck: 2027-02… | 2027-02-15 |
| AF-20261225-05 | 2026-12-25 | EVIDENCE | ml-input / iv-near-results-can-never-fire | Open: a dead model input, no effect on the published ranking while the ensemble is out of the blend. Correcting it means ATM IV over realised volatility, both in percent, which changes a feature: do it with a retrain an… | 2027-01-15 |
| AF-20261225-06 | 2026-12-25 | EVIDENCE | realtime / company-name-not-recognised-in-headline | Open: matching the company name would admit more headlines, so count what it adds on stored news, right and wrong, before changing the filter. Recheck: 2026-12-31 | 2026-12-31 |
| AF-20261226-03 | 2026-12-26 | EVIDENCE | measurement / broker-call-grade-used-repeated-calls | Open: re-grade with one row per (stock, target, posting time). The October script was not kept (searched the repository, its history and the laptop on 2026-12-26), so this needs a new, pre-registered script. The per-bro… | 2027-01-05 |

### Fix lane (actionable now) (1)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260829-11 | 2026-08-29 | FIX | cross-writer | partially fixed 2026-08-29 -- the two hand-copied KEYWORD implementations are now one: the script imports `classify_screener` from `screener_catalog_enricher.py` instead of carrying its own copy (1,851 chars of duplicat… | 2026-12-10 |

### Investigate / monitor / accept (13)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-10 | 2026-09-27 | INVESTIGATE | architecture | Partly fixed, partly genuinely needs your call — triaged 2026-09-27. (1) FIXED: `build_decision_evidence`'s hardcoded `engines_configured: 7` now imports and reports the real `FULL_ENGINE_COVERAGE` (4) from `unified_ran… | 2026-12-10 |
| AF-20260929-08 | 2026-09-29 | **NEEDS A USER DECIS | data-sources | Open — the decision is whether to onboard the MoneyControl/Trendlyne insider source as the `nse_insider_pit` replacement, and what (if anything) replaces the results-RSS feed. Both are corporate-filings extras: the core… | 2026-12-10 |
| AF-20260929-10 | 2026-09-29 | **FIX — the premise  | scoring-authority | Data import DONE (verified 2026-10-05); the cap-semantics question remains. `alpha.instrument.sector` coverage went 11.7% -> 54.1% (2,316 of 4,281 instruments, `reference/provider_ids.py` imports it from `nse_stocks`);… | 2026-12-10 |
| AF-20261003-09 | 2026-10-03 | NEEDS A USER DECISIO | production-hardening | Open: (a) needs a window with the pm2 services stopped (same ports, tight host RAM, see AF-20260930-26); (b) and (c) are architecture decisions, not patches. Recommendation: do (b) for the three burned tables only, and… | 2026-12-10 |
| AF-20261025-26 | 2026-10-25 | INVESTIGATE | frontend / historical-rollout-reconciliation | Pending next route-scoped contract review, not blocked on the now-closed AF-20261025-05. User-approved v7 retention/build is verified; responsive, keyboard and honest-data repairs are recorded in AF-20261025-27/28/29, w… | 2026-12-10 |
| AF-20261030-17 | 2026-10-30 | INVESTIGATE | data-provenance / stale-news-links | EVIDENCE: quantify mismatches with bounded read-only production samples and audit all consumers, including historical training. Design versioned link observations and an atomic current-state reconciliation without erasi… | 2026-12-10 |
| AF-20261119-02 | 2026-11-19 | INVESTIGATE | plan-lifecycle / strong-buy-never-trailed | Open - EVIDENCE. Including STRONG_BUY changes how those plans exit and grade (`simulate_exit` trails from `trailing_stop`), which feeds the RL gate and every rec_log accuracy figure. Measure first: replay STRONG_BUY pla… | 2026-12-19 |
| AF-20261208-10 | 2026-12-08 | INVESTIGATE | semantic-layer / windows-target-and-consumer-qualifica… | 2026-12-11 (Claude, session f5, Windows production host): the "Windows execution remains unavailable" premise no longer holds. Ontology 1.2.1 is materialized on Windows (2026-12-09 21:50Z); re-run 2026-12-11 07:55 IST:… | 2026-12-18 |
| AF-20261211-07 | 2026-12-11 | INVESTIGATE | data-integrity / intraday-rebased-bars-before-september | Open, evidence: per symbol, check the factor against TEJ/NSE and which writer stored the bars; keep factors at or below 0.8 and days whose rescaled last bar is within 1% of the NSE close; check `unified_signal_outcomes`… | 2026-12-28 |
| AF-20261221-05 | 2026-12-21 | INVESTIGATE | data / intraday-zero-bars | Open, evidence (Recheck: 2026-12-28). Fixed for new data: `_upsert_bars` (shared by `moneycontrol_fetcher`) and `parse_bars` drop zero-priced bars, and both outcome resolvers skip the stored ones. Repaired in production… | 2026-12-28 |
| AF-20261221-20 | 2026-12-21 | INVESTIGATE | tests / pytest-native-access-violation | EVIDENCE: if it recurs, run with `-v` and record the last test named. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261224-97 | 2026-12-24 | INVESTIGATE | data-integrity / split-and-bonus-same-day-factor | Open, EVIDENCE: needs a production read of the row's `source` and of every symbol with two actions on one ex-date, then a fix that multiplies them. `plan_ledger.py` does not read it. Recheck: 2026-12-29. | 2026-12-29 |
| AF-20261224-99 | 2026-12-24 | INVESTIGATE | ops / windows-kernel-pool-growth | EVIDENCE: needs a reboot, then the same pool-tag reading right after it and again after 1 and 3 days. If `File` grows again, turn off one candidate at a time. Recheck: 2026-12-31. | 2026-12-31 |

## Source documents and the open items they feed

Documents that cite ledger IDs. “Open” counts rows still open in the ledger.

| Document | AF ids cited | Open | Open IDs |
|---|---|---|---|
| [audits/2026-11-12-ledger-triage.md](./audits/2026-11-12-ledger-triage.md) | 200 | 66 | AF-20260930-26, AF-20261111-02, AF-20261108-02, AF-20261026-73, AF-20261107-06, AF-20261106-04, … |
| [measurement-history.md](./measurement-history.md) | 138 | 26 | AF-20261030-05, AF-20261019-02, AF-20261118-03, AF-20261008-16, AF-20261221-04, AF-20261221-05, … |
| [redesign-plan-2026-10-29.md](./redesign-plan-2026-10-29.md) | 28 | 12 | AF-20261008-27, AF-20261008-16, AF-20260917-14, AF-20261017-11, AF-20261008-21, AF-20261008-17, … |
| [audits/2026-12-03-unblocked-measurements-preregistration.md](./audits/2026-12-03-unblocked-measurements-preregistration.md) | 8 | 6 | AF-20261103-11, AF-20261118-03, AF-20261203-03, AF-20261103-07, AF-20261103-12, AF-20261021-03 |
| [audits/2026-11-28-overdue-measurements-preregistration.md](./audits/2026-11-28-overdue-measurements-preregistration.md) | 4 | 4 | AF-20261117-16, AF-20260829-12, AF-20261008-22, AF-20261008-39 |
| [audits/2026-12-25-technical-score-replay-2-preregistration.md](./audits/2026-12-25-technical-score-replay-2-preregistration.md) | 4 | 4 | AF-20261224-110, AF-20261225-31, AF-20261225-30, AF-20261225-32 |
| [audits/2026-11-08-strategy-research-audit.md](./audits/2026-11-08-strategy-research-audit.md) | 5 | 3 | AF-20261026-73, AF-20261008-27, AF-20261103-08 |
| [audits/2026-11-21-screener-membership-preregistration.md](./audits/2026-11-21-screener-membership-preregistration.md) | 5 | 3 | AF-20261106-04, AF-20261120-06, AF-20260829-11 |
| [audits/2026-11-21-screener-semantic-replay-rerun-preregistration.md](./audits/2026-11-21-screener-semantic-replay-rerun-preregistration.md) | 6 | 3 | AF-20261106-04, AF-20261120-06, AF-20260829-11 |
| [expert-review-2026-10-08.md](./expert-review-2026-10-08.md) | 11 | 3 | AF-20261008-05, AF-20261008-17, AF-20261008-27 |
| [audits/2026-12-02-retest-preregistration.md](./audits/2026-12-02-retest-preregistration.md) | 8 | 2 | AF-20261126-15, AF-20261111-02 |
| [audits/2026-12-03-unused-sources-preregistration.md](./audits/2026-12-03-unused-sources-preregistration.md) | 2 | 2 | AF-20261024-04, AF-20261203-03 |
| [audits/2026-12-21-label-steadiness-preregistration.md](./audits/2026-12-21-label-steadiness-preregistration.md) | 2 | 2 | AF-20261030-05, AF-20261103-07 |
| [audits/2026-12-23-pcr-flow-input-repair-preregistration.md](./audits/2026-12-23-pcr-flow-input-repair-preregistration.md) | 2 | 2 | AF-20261208-13, AF-20261206-01 |
| [market-semantic-layer.md](./market-semantic-layer.md) | 5 | 2 | AF-20261208-10, AF-20261208-04 |
| [audits/2026-11-26-gap-up-delay-shadow-preregistration.md](./audits/2026-11-26-gap-up-delay-shadow-preregistration.md) | 1 | 1 | AF-20261126-15 |
| [audits/2026-11-26-rerun-and-opportunities-preregistration.md](./audits/2026-11-26-rerun-and-opportunities-preregistration.md) | 3 | 1 | AF-20261025-01 |
| [audits/2026-12-03-combo-reversal-shadow-preregistration.md](./audits/2026-12-03-combo-reversal-shadow-preregistration.md) | 1 | 1 | AF-20261203-01 |
| [audits/2026-12-03-orderbook-depth-preregistration.md](./audits/2026-12-03-orderbook-depth-preregistration.md) | 1 | 1 | AF-20261203-10 |
| [audits/2026-12-17-closed-at-high-shadow-preregistration.md](./audits/2026-12-17-closed-at-high-shadow-preregistration.md) | 1 | 1 | AF-20261217-12 |
| [audits/2026-12-17-niftytrader-early-movement-preregistration.md](./audits/2026-12-17-niftytrader-early-movement-preregistration.md) | 3 | 1 | AF-20261025-01 |
| [audits/2026-12-20-bonus-caution-forward-preregistration.md](./audits/2026-12-20-bonus-caution-forward-preregistration.md) | 3 | 1 | AF-20261220-19 |
| [audits/2026-12-21-deep-history-strategies-preregistration.md](./audits/2026-12-21-deep-history-strategies-preregistration.md) | 1 | 1 | AF-20261217-12 |
| [audits/2026-12-21-instagram-strategies-preregistration.md](./audits/2026-12-21-instagram-strategies-preregistration.md) | 1 | 1 | AF-20261221-04 |
| [audits/2026-12-21-turn-of-month-forward-preregistration.md](./audits/2026-12-21-turn-of-month-forward-preregistration.md) | 1 | 1 | AF-20261221-02 |
| [audits/2026-12-23-trendlyne-lookahead-preregistration.md](./audits/2026-12-23-trendlyne-lookahead-preregistration.md) | 1 | 1 | AF-20261223-42 |
| [audits/2026-12-24-nightly-steps.md](./audits/2026-12-24-nightly-steps.md) | 1 | 1 | AF-20261224-40 |
| [audits/2026-12-24-technical-score-replay-preregistration.md](./audits/2026-12-24-technical-score-replay-preregistration.md) | 1 | 1 | AF-20261224-110 |
| [audits/2026-12-25-liquid-hold-shadow-preregistration.md](./audits/2026-12-25-liquid-hold-shadow-preregistration.md) | 1 | 1 | AF-20261225-02 |
| [audits/2026-12-25-win-probability-live-record-preregistration.md](./audits/2026-12-25-win-probability-live-record-preregistration.md) | 1 | 1 | AF-20261223-42 |
| [regime-buy-step-attribution-2026-11-03.md](./regime-buy-step-attribution-2026-11-03.md) | 3 | 1 | AF-20260927-19 |
| [wrong-direction-case-review-2026-10-29.md](./wrong-direction-case-review-2026-10-29.md) | 7 | 1 | AF-20261030-05 |
| [agent-operations.md](./agent-operations.md) | 4 | 0 |  |
| [audits/2026-11-19-moneycontrol-endpoint-evaluation.md](./audits/2026-11-19-moneycontrol-endpoint-evaluation.md) | 2 | 0 |  |
| [audits/2026-11-19-oi-and-index-contribution-preregistration.md](./audits/2026-11-19-oi-and-index-contribution-preregistration.md) | 2 | 0 |  |
| [audits/2026-11-26-intraday-blend-arms-preregistration.md](./audits/2026-11-26-intraday-blend-arms-preregistration.md) | 1 | 0 |  |
| [audits/2026-11-26-intraday-open-signals-preregistration.md](./audits/2026-11-26-intraday-open-signals-preregistration.md) | 2 | 0 |  |
| [audits/2026-11-26-screener-bias-pins-preregistration.md](./audits/2026-11-26-screener-bias-pins-preregistration.md) | 2 | 0 |  |
| [audits/2026-12-03-participant-positions-preregistration.md](./audits/2026-12-03-participant-positions-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-13-screener-oscillator-policy-preregistration.md](./audits/2026-12-13-screener-oscillator-policy-preregistration.md) | 3 | 0 |  |
| [audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md](./audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-20-bonus-announcement-older-data-preregistration.md](./audits/2026-12-20-bonus-announcement-older-data-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-20-new-strategy-tests-preregistration.md](./audits/2026-12-20-new-strategy-tests-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-22-learned-signal-weights-preregistration.md](./audits/2026-12-22-learned-signal-weights-preregistration.md) | 1 | 0 |  |
| [DATA_SOURCE_INTEGRATION_GUIDE.md](./DATA_SOURCE_INTEGRATION_GUIDE.md) | 1 | 0 |  |
| [INGESTION_PIPELINE.md](./INGESTION_PIPELINE.md) | 3 | 0 |  |
| [recurring-bugs-history.md](./recurring-bugs-history.md) | 2 | 0 |  |

### Documents citing no ledger ID

Reference or narrative material with no tracked follow-up; if one holds an action, open a ledger row and link it.

- [mover_study_report.md](./mover_study_report.md)
- [technical-signals-lineage.md](./technical-signals-lineage.md)
- [audits/2026-12-17-market-lab-agreement-shadow-preregistration.md](./audits/2026-12-17-market-lab-agreement-shadow-preregistration.md)
- [audits/2026-12-21-orderflow-confirmation-preregistration.md](./audits/2026-12-21-orderflow-confirmation-preregistration.md)
- [audits/2026-12-21-seasonality-preregistration.md](./audits/2026-12-21-seasonality-preregistration.md)
- [audits/2026-12-22-telegram-plan-alerts-preregistration.md](./audits/2026-12-22-telegram-plan-alerts-preregistration.md)
- [audits/2026-12-25-unread-tables-preregistration.md](./audits/2026-12-25-unread-tables-preregistration.md)

## Document digests

Hand-maintained summaries (preserved on regeneration); the only part of this file that is edited by hand.

<!-- digests:start -->
#### audits/2026-11-12-ledger-triage.md
- **Purpose:** Records read-only verdicts and next steps for 181 findings open at the 2026-11-12 sweep.
- **Key findings:**
  - Four batches triaged 181 rows; review reopened AF-20260827-14 and AF-20260930-26 after initial closure.
  - Score changes remain gated by 20 independent five-session windows; paper-book and sizing shadows require 60 sessions.
  - Fixable themes included point-in-time input archives, observed-time histories, screener episodes, and SMA NULL handling.
  - Owner choices included Tapetide access, pinned deployment worktree, host binding, off-host backups, and snapshots at 8,586 MB / ~18.1M rows.
- **Recommendations still relevant:**
  - **AF-20261104-01:** capture exact ranker inputs at decision time; test mutation-safe replay.
  - **AF-20261030-16:** preserve first-observed timestamps and version news/link changes.
  - **AF-20261021-03:** keep unavailable warm-up features NULL, not zero.
  - **AF-20261007-05:** defer classification changes until the frozen forward verdict.
- **Open items:** AF-20261111-02, AF-20261108-02, AF-20261107-06, AF-20261103-11, AF-20261103-12, AF-20261103-13, AF-20261103-17, AF-20261103-07, AF-20261103-08, AF-20261030-05, AF-20261030-13, AF-20261028-07, AF-20261028-06, AF-20261027-06, AF-20261026-45, AF-20261026-73, AF-20261024-04, AF-20261025-01, AF-20261007-05, AF-20261008-05, AF-20261008-16, AF-20261008-17, AF-20261008-21, AF-20261008-22, AF-20261008-25, AF-20261008-27, AF-20261008-39, AF-20261008-42, AF-20260913-07, AF-20260927-18, AF-20260927-19, AF-20261001-48, AF-20261003-08, AF-20261013-07 — complete each registered sample/replay at its gate; do not alter protocols or scores meanwhile. AF-20261106-04, AF-20261104-01, AF-20261030-19, AF-20261030-16, AF-20261030-17, AF-20261030-11, AF-20261030-09, AF-20261021-03, AF-20261025-26, AF-20261024-03, AF-20261004-07, AF-20260930-14, AF-20260929-10 — implement/test the listed fix or complete its specified readback, respecting dependencies. AF-20260905-15 — revisit after the bhavcopy cutover. AF-20261103-15, AF-20261103-05, AF-20261026-54, AF-20261021-07, AF-20261023-01, AF-20261017-11, AF-20260926-08, AF-20260911-04, AF-20260910-05, AF-20260829-11, AF-20260829-12, AF-20260917-14, AF-20260927-10, AF-20260929-08, AF-20260930-26, AF-20261003-09, AF-20261008-30 — record the owner’s choice before operational, administrative, or destructive changes. AF-20261019-02 — finish the frozen financial-trend test and append-only PE-band path.
- **Delete safety:** KEEP: cited by .agents/memory/session_journal.md and docs/audit-findings.md as historical triage evidence; no .claude citation.

#### expert-review-2026-10-08.md
- **Purpose:** Reviews October 2026 live evidence on data, rankings, plans, UI, measurement, and architecture.
- **Key findings:**
  - At Rs10cr ADT, IC was +0.052 (5d) / +0.069 (10d) across 40 falling-tape sessions; net excess was +0.15% at 0.30% costs and -0.05% at frozen 0.50%.
  - BUY plans ranged from +1.7% net (June) to -2.4% (September, 68% stopped); intraday averaged -0.5% to -0.9% per signal.
  - No forward edge before 20 independent windows; the 5d gate was estimated for 2027-02-26.
  - Probability calibration was overstated: 0.51 predicted vs 0.32 realised; Brier 0.252 vs 0.219 for base rate.
  - Confluence led the blend; ML measured IC +0.016 and increased complexity without demonstrated marginal value.
  - ~480 job-hours/month and 97 write-only tables (5.7 GB) motivated staged simplification.
- **Recommendations still relevant:**
  - **AF-20261007-05:** keep Buy/Strong Buy changes behind the frozen, liquidity-stratified forward test.
  - **AF-20261008-05:** retain honest tier disclosures; do not redefine tiers before the common forward gate.
  - **AF-20261008-17:** grade the per-horizon calibration shadow against live Brier before swapping.
  - **AF-20261008-27:** defer architecture replacement until the paper-book verdict.
- **Open items:** AF-20261007-05 — collect the frozen 5d windows to the required gate. AF-20261008-05 — wait for the same arbiter before redefining tiers. AF-20261008-17 — grade shadow calibration at its sample floor. AF-20261008-27 — collect paper-book outcomes before architecture decision.
- **Delete safety:** KEEP: cited by `.agents/memory/session_journal.md` as historical review provenance; open findings remain in the ledger.

#### expert-review-2026-10-15-systems-audit.md (file removed 2026-12-14; this digest replaces it, full text in git history)
- **Purpose:** Audits the live data-to-frontend pipeline, with emphasis on price integrity and tradability.
- **Key findings:**
  - Found 15 corporate-action price seams, three inside the preceding ten sessions; false -91% returns contaminated downstream measures.
  - Of the top 50 ranked names, 11 traded below Rs1cr/day and 20 below Rs10cr/day.
  - All 3,408 endpoint-registry entries appeared working despite validation being 32 days old.
  - The 264 public tables included 53 empty and 46 with fewer than 100 rows.
  - 866,574 rows had NULL adjustment basis; 2,259 of 2,419 symbols changed basis within 140 days.
  - All 104 graded dates were below NIFTY's 200-session mean; evidence did not generalize to a bull regime.
  - The ranking duplicated aliases such as INDUSIND/INDUSINDBK and LT/LARSEN; the report corrects its mistaken CHOLAFINSV/3MINDIA pairing.
- **Recommendations still relevant:**
  - **AF-20261112-12:** continue the unresolved corporate-action/price-history cross-check; do not infer returns across unverified seams.
  - **AF-20261007-05:** keep liquidity-tier conclusions under the frozen forward-test gate.
- **Open items:** AF-20261112-12 — complete the remaining cross-source price-history audit. AF-20261007-05 — collect the frozen test before acting on the liquidity result.
- **Delete safety:** safe: only cited in docs.

#### digest-reverse-audit-2026-10-17.md (file removed 2026-12-14; this digest replaces it, full text in git history)
- **Purpose:** Audits successfully delivered recommendation messages from 2026-10-05 through 2026-10-16 against observed price paths.
- **Key findings:**
  - The 50 published multi-day Buy calls had 14 same-day adverse lows of at least 3%; 19 of 25 matured five-session calls lost, averaging -2.365% gross.
  - Four of five daily baskets lagged NIFTY; the overlapping windows were explicitly not independent trials.
  - In 4,004 clean Sell stock-days, 299 closed at least 3% above open and 486 at least 3% below.
  - A corrected pre-open gap study changed mean rank IC from +0.1384 to -0.2073; samples differed by one date, so not a paired estimate.
  - One-price entry bars can’t establish fills; follow-up excluded them and flagged 15 of 2,463 swing plans.
  - The digest now identifies Buy labels as relative ranks, not calibrated win probabilities; no causal stock-move claims were made.
- **Recommendations still relevant:**
  - **AF-20261007-05:** do not tune the ranker from this small retrospective; await the non-overlapping, liquidity-stratified forward gate.
- **Open items:** AF-20261007-05 — continue the frozen forward test to its 20-window threshold.
- **Delete safety:** safe: only cited in docs.

#### mover_study_report.md
- **Purpose:** Summarize a reverse-engineering study of mover cohorts, factors, engine hit rates, and pre-open calls.
- **Key findings / content:**
  - The run analyzes 7,740 events in 12 classes; cost-of-carry has the strongest listed mover-cohort IC (+0.2503) across only 7 dates, so this is exploratory.
  - For canonical calls, 2,676 movers span just 4 dates with snapshots: 689 matched, 554 opposite, 1,433 unflagged. Directional precision is 55.43% among calls, not universe-wide accuracy.
  - Snapshots are unavailable for 9 of 13 event dates; those dates are excluded, not counted as Hold.
  - Top-20 hit rates are low: confluence 1.73%, intraday 1.17%, technical 1.00%. Pre-open factors must be graded against open-to-close returns; mover-cohort IC is not eligible-universe skill.
- **Untracked actions:** none; missing snapshots are disclosed and excluded, with no recovery action proposed.
- **Open items:** none.
- **Delete safety:** KEEP: cited by `src/server/reverse_engineering_study.py` (default output path) and `README.md` (scheduled report); no unique reusable rule.

#### pm2-log-summary-2026-11-24-to-2026-12-08.md (file removed 2026-12-14; this digest replaces it, full text in git history)
- **Purpose:** Provide a redacted aggregate summary of locally available PM2 logs, not a production health verdict.
- **Key findings / content:**
  - 57 files cover all 15 calendar dates; total volume is 181,026,237 bytes and 1,419,467 lines.
  - Keyword scans found 21,115 ERROR/FATAL/CRITICAL lines, 120 warning lines, 3,410 traceback headers, and 547 timeout hits.
  - These are overlapping line-marker counts, not distinct incidents; date coverage does not guarantee every process or stream was complete.
  - Raw runtime logs and payloads are excluded from the report and Git.
- **Untracked actions:** none; the report explicitly disclaims incident counts and health conclusions.
- **Open items:** none.
- **Delete safety:** safe: only cited in docs; no reusable rule or lineage is unique here.

#### regime-buy-step-attribution-2026-11-03.md
- **Purpose:** Attribute the October Buy-count swings and investigate conflicting `technical_signals.nifty_regime` values.
- **Key findings / content:**
  - On two transitions, regime weights explain about 105% of the Buy-count moves: 307→54 and 46→293; engine scores and gates offset part of each change.
  - About 94–95% of names tie near technical score 47.5; HIGH_VOL weights cap tied names at 65, below the Buy threshold of 70. This is a count attribution, not evidence one regime earns better returns.
  - The morning scan collapses labels and uses prior-session timing; the evening grid stamps raw labels. The split affects calibration and sizing, but contributed zero Buys in the tested runs because ML was dropped.
  - Two transitions, four runs, and unknown counterfactual gates limit the replay. The report proposes preregistered tests; it does not justify changing weights, labels, or thresholds.
- **Untracked actions:** none; proposals are tracked in AF-20261103-07, -11, -12, AF-20261008-21, and AF-20261026-45; AF-20261103-16 is closed.
- **Open items:**
  - AF-20261103-07: Measure Buy/Sell effects on relabeled dates before changing weights or labels.
  - AF-20261103-11: Replay labels with final breadth inputs; quantify ranking effects before schedule changes.
  - AF-20261103-12: At the next promoted HMM, compare archived and live labels across 2026.
  - AF-20261008-21: Replay point-in-time HMM features against the objective benchmark when enough dates accrue.
  - AF-20261026-45: Re-measure label economics after 20 independent post-change five-session windows.
- **Delete safety:** KEEP: cited by `docs/audit-findings.md` and `docs/session-log.md`; it contains the full evidence for open AF-20261103-07, not a reusable rule.

#### wrong-direction-case-review-2026-10-29.md
- **Purpose:** Review six selected frozen Sell calls that rose; this is not an accuracy or profitability estimate.
- **Key findings / content:**
  - BSOFT rose 11.89% close-to-close (9.32% open-to-close); AEROFLEX rose 9.37% (1.96% open-to-close), with much of its move at the open.
  - XBRL results were parsed before the batch, but the ranker did not directly consume that table; mutable timestamps do not prove other inputs were available.
  - APOLLOPIPE, DCMSRIND, ATLANTAA, and AGIIL lack verified ex-ante catalysts; liquidity and execution matter.
  - The red-flag multiplier can turn risk warnings into Sell labels; selected misses do not establish causation.
  - It corrects AGIIL’s batch mismatch and ECLERX’s frozen Hold call, and distinguishes open-to-close from close-to-close returns.
- **Untracked actions:** none; capture, cutoff, veto, and cohort follow-ups are in the shared ledger.
- **Open items:**
  - AF-20261030-05: Replay risk-only abstention against the current veto using immutable inputs and costs.
  - AF-20261030-09: Measure a prior-session price-floor cohort before changing methodology.
  - AF-20261030-11: Capture precursor values with reliable timestamps for frozen-cutoff replay.
  - AF-20261030-13: Test event, conflict, liquidity, and gap hypotheses on frozen cohorts.
  - AF-20261030-16: Preserve first-seen news/link versions with decisions.
  - AF-20261008-25: Grade the screener-veto shadow arm on prospective inputs.
  - AF-20261104-01: Archive consumed inputs; prove later mutations cannot alter replay.
- **Delete safety:** KEEP: cited by `docs/audit-findings.md` and `docs/session-log.md`; it is evidence for open review findings, not a unique reusable rule.

#### redesign-plan-2026-10-29.md
- **Purpose:** Propose a phased, measured transition from daily Buy/Sell ranking to cost-aware portfolio construction.
- **Key findings / content:**
  - This is a dated proposal; current measurement guidance and ledger status take precedence.
  - Its evidence then showed no demonstrated post-cost ranking edge, no one-session label clearing estimated costs, and slow factors as unproven candidates.
  - Target design: point-in-time security master/universe, few graded factors, risk model and optimizer, frozen paper book, then a smaller data surface and dependency-aware orchestration.
  - Phases 0–5 have exit tests; portfolio replacement is conditional on a paper-book verdict, not an approved change. Do not reweight on the same short panel or build the portfolio before fixing universe identity.
- **Untracked actions:** none; the plan explicitly delegates actions to linked ledger rows.
- **Open items:**
  - AF-20261008-27 / AF-20261007-05 / AF-20261026-73: Await adequate frozen forward evidence before architecture or classification decisions.
  - AF-20261001-48 / AF-20261008-17: Grade horizon-specific calibration shadows before promotion.
  - AF-20261008-21: Replay point-in-time regime changes against an objective benchmark.
  - AF-20261021-03 / AF-20261025-01: Validate warm-up and degenerate inputs before downstream promotion.
  - AF-20261028-06 / AF-20261028-07: Evaluate sizing and breakout legs against cost-aware forward outcomes.
  - AF-20261023-01: Obtain the owner’s decision on removing or retaining audited tables.
  - AF-20261017-11 / AF-20260917-14: Decide off-host recovery and platform-availability plans.
- **Delete safety:** KEEP: cited by `docs/audit-findings.md` and `docs/superpowers/specs/2026-11-04-clean-slate-rebuild-design.md`; linked to open AF-20261008-27, and is the plan rather than a reusable rule.

#### technical-signals-lineage.md
- **Purpose:** Generate a static, per-column inventory of candidate writers and readers for `technical_signals`.
- **Key findings / content:**
  - The inventory covers 305 columns, 65 writer files, and 78 reader files.
  - Rows are keyed by `(symbol, date)`, but multiple enrichers write columns at different times; a column’s value is as-of its writer run, not necessarily the row date.
  - Edges are conservative static candidates, not proof of runtime execution; the immutable observation ledger is runtime authority.
  - Preserve the point-in-time rule: current/backfilled values alone cannot prove what a decision consumed. The detailed column-by-column map is unique here; the general time caveat is repeated in ontology dictionaries.
- **Untracked actions:** none.
- **Open items:** none.
- **Delete safety:** KEEP: cited by `src/server/ontology/dictionary/technical_signals.json` and `v_technical_signals_current.json`; it is the only detailed column-lineage map.

#### audits/2026-11-19-oi-and-index-contribution-preregistration.md
- **Purpose:** Pre-register tests of all-expiry futures OI and Moneycontrol index contribution before reading forward returns.
- **Frozen rules / method:**
  - OI: 2021-01-01–2026-11-12, 1,448 sessions/307 symbols; liquid universe (ADT20 ≥ Rs 1cr), next-open returns at 1/5/10 sessions, |t| ≥ 2.58 and same IC sign in ≥4/6 years.
  - Index contribution: validate Pearson ≥0.95; test 5-session rotation using non-overlapping 5-session periods, |t| ≥2.58; conditioner split at trailing-252 median.
- **Results / conclusions:**
  - Test A results: not yet measured in this preregistration; pass only leads to cost-aware testing, not ranker weights.
  - Test B results: not yet measured; ~490 sessions/~98 independent periods, and a pass only leads to a shadow arm.
- **Open items:** none.
- **Delete safety:** KEEP: `.claude/rules/measurement.md`, `research/out/af-20261119-09/oi_all_expiry_test.py`, and `research/out/af-20261119-10/index_contribution_test.py` cite/use the frozen protocol.

#### audits/2026-11-19-moneycontrol-endpoint-evaluation.md
- **Purpose:** Catalogue newly observed Moneycontrol endpoints and decide which merit integration or measurement.
- **Frozen rules / method:**
  - Captured 116 endpoint templates from 30 pages; 46 were not already used by the repo. Sampled endpoints with plain curl (browser UA + Referer, no cookies) on 2026-11-19.
  - Compare returned data against existing coverage and measurement needs; classify USE, MEASURE, ALTERNATE ONLY, or SKIP.
- **Results / conclusions:**
  - All listed endpoints returned HTTP 200 with same-day data; `getFnoOiTrends` returns 224 F&O stocks in one call and aggregates expiries, unlike the near-month fetcher.
  - Five-stock sample showed opposite all-expiry/near-month OI directions (e.g. IRFC +9.07% vs −22.07%); verdict: use for OI test. Index contributions: measure; broker calls, empty macro payload, and other overlapping endpoints: skip/alternate.
- **Open items:** none.
- **Delete safety:** KEEP: `research/out/af-20261119-10/register_mc_endpoints.py` uses it; `docs/audit-findings.md` cites it as AF-20261119-09 origin.

#### audits/2026-11-21-screener-membership-preregistration.md
- **Purpose:** Pre-register whether features built from all live open screener episodes differ from the recent-appearance rule.
- **Frozen rules / method:**
  - Compare recent-3-day episodes vs every episode open on date, liveness-gated by `last_seen` within 3 days; drop 20 shared ETnow/MoneyControl screener IDs in both arms.
  - Sessions 2026-09-01–11-19; next-session open-to-close return, ADT20 ≥Rs1cr, |return|≤40%, ≥50 names; harmful only if paired IC-difference t≤−2 in either half; <20 dates is LOW-DATA.
- **Results / conclusions:**
  - Old-arm validation: exact set match on 13/14 dates (Jaccard 1.0000; 0.9937 Nov 5); score correlation 0.9997–1.0000, exact match 67–90% (100% latest).
  - Of 88,527 open episodes, stale rows were ETnow 32, ET Marketstats 300, MoneyControl 0, Trendlyne 0; hypothesis result not yet measured here.
- **Open items:** AF-20260829-11 — owner decide keyword-vs-FinBERT tie-break; AF-20260829-12 — owner choose July-label replay or ACCEPT; AF-20261106-04 — replay open-episode features vs current, then rerun; AF-20261120-06 — finish paired replay before source-aware consumers ship.
- **Delete safety:** KEEP: `.claude/rules/measurement.md`, `scripts/measure_screener_membership_replay.py`, and its frozen report cite/use this protocol.

#### audits/2026-11-21-screener-semantic-replay-rerun-preregistration.md
- **Purpose:** Pre-register a valid-membership rerun of the screener semantic repair replay.
- **Frozen rules / method:**
  - Keep manifest (5,223 decisions), policy and score comparison; next-session open-to-close, ADT≥Rs1cr, |return|≤40%, ≥50 names/date; per-date IC and top-50 excess after 0.32pp costs.
  - Use confirmed open episodes, drop 20 shared IDs; dates 2026-09-01–11-19. Harm if paired IC-difference t≤−2 in either half; <20 dates LOW-DATA.
- **Results / conclusions:**
  - Policy SHA-256 prefix `1447de3f...` matched the manifest on 2026-11-21; script refuses a mismatch.
  - Rerun results: not yet measured in this preregistration. It authorizes no production change; a non-harmful result does not permit relabeling or veto removal.
- **Open items:** AF-20260829-11 — owner decide keyword-vs-FinBERT tie-break; AF-20260829-12 — owner choose July-label replay or ACCEPT; AF-20261106-04 — replay open-episode features vs current, then rerun; AF-20261120-06 — finish paired replay before source-aware consumers ship.
- **Delete safety:** KEEP: `scripts/measure_screener_semantic_repair_episodes.py` and replay JSONs cite/use it. Hash `1447de3f...` is enforced by the script against the frozen manifest; no app_settings hash stated.

#### audits/2026-11-26-gap-up-delay-shadow-preregistration.md
- **Purpose:** Pre-register a forward shadow test of delaying gap-up Buy entries until the 15:00 bar close.
- **Frozen rules / method:**
  - For Buy/Strong Buy names with pre-open gap ≥+1%, compare 15:00-bar-close entry with open; D is gap-up mean saving minus other Buy names’ saving, with ≥1 gap-up and ≥3 controls per day.
  - One look at first 150 graded days; PASS requires mean D>0, one-sided t≥1.65, both halves positive, and gap-up names’ own saving>0; earlier results stay LOW-DATA.
- **Results / conclusions:**
  - In-sample O2 code check: 51 days, 470 gap-up names, D=+0.325%; expressly not forward evidence.
  - No forward session had opened when registered; forward verdict not yet measured. Adoption after any PASS remains an owner decision.
- **Open items:** AF-20261126-15 — wait for the 150th graded day; ledger reports 0/150, LOW-DATA.
- **Delete safety:** KEEP: `src/server/gap_up_delay_shadow.py` and its test implement/pin it; document says protocol hash is frozen in `app_settings` at first persisted run and covers parameters, not code logic.

#### audits/2026-11-26-intraday-blend-arms-preregistration.md
- **Purpose:** Pre-register whether intraday stock ordering improves when breakout is removed.
- **Frozen rules / method:**
  - First 20 sessions from 2026-11-27 with `reversal_score`; compare current A, no-breakout B, reversal-only C, and five-seed shuffled-breakout placebo P.
  - Weights: screener 0.2982, breakout 0.3018, reversal 0.40. Entry is next 15m bar after cycle; exit last session bar. A validity median correlation ≥0.99; B/C need IC gain ≥0.010, t≥2.43, both halves positive, top-decile excess no worse, beat P; cost 15bps/side.
- **Results / conclusions:**
  - Prior 19-session two-part live ranking: IC −0.040, t=−2.94; because reversal was absent and screener was constant, this does not evaluate the published blend.
  - Frozen 20-session cohort results: not yet measured in this document; passing means better ordering, not profit or an automatic weight change.
- **Open items:** AF-20261126-10 — grade after 20 sessions record `reversal_score`.
- **Delete safety:** KEEP: `.claude/rules/measurement.md` and `docs/audit-findings.md` cite the frozen cohort protocol.

#### audits/2026-11-26-intraday-open-signals-preregistration.md
- **Purpose:** Pre-register five intraday signal tests and a live-screener extension on fresh full-universe bars.
- **Frozen rules / method:**
  - F&O, ADT≥Rs10cr; five signals: early-hours output, pre-open imbalance/gap, first-bar return, VWAP deviation. Enter 09:30 (H1–H4) or 10:15 (H5), exit 15:00-bar close; |t|≥2.81 (2.87 after H6).
  - Winning strategy also needs net book>0, t≥2; fixed data guards, no production-weight changes.
- **Results / conclusions:**
  - July benchmark: 23 sessions and 256 configurations; best net at 15bps was −0.004%. This study’s H1–H5 outcomes are not quantified here; H6 was added before its return was read.
  - H1 fix excluded 283 of 14,420 rows with UTC date mismatch; H6 requires ≥3 members/day and does not use unverified stored outcomes.
- **Open items:** AF-20261126-10 — grade after 20 sessions record `reversal_score`.
- **Delete safety:** KEEP: `.claude/rules/measurement.md`, `research/out/intraday-open-signals-20261126/study.py`, and rerun scripts cite/use its frozen study rules.

#### audits/2026-11-26-rerun-and-opportunities-preregistration.md
- **Purpose:** Pre-register current-data reruns, two intraday opportunities, and a capitulation-triple re-evaluation.
- **Frozen rules / method:**
  - Rerun original read-only harnesses without `--persist`; O1 uses F&O names with gaps beyond ±2%, 09:30 entry/15:00 exit, 30bps cost, |t|≥2.47.
  - O2 tests ≥+1% gap delay against other Buy names (≥1/≥3); triple survives only if absolute or hedgeable return has t≥2 and positive in both 2025 and 2026.
- **Results / conclusions:**
  - H3 gap fade was IC −0.035 over 68 pre-open sessions; it motivates in-sample follow-ups only, not a forward result.
  - Capitulation triple rerun spread was +0.489%, t=3.42 over 433 days; absolute/hedged cost-aware verdict awaited the pre-registered decomposition.
- **Open items:** AF-20261025-01 — decide after AF-20261126-10 cohort; AF-20261126-10 — grade after 20 sessions record `reversal_score`.
- **Delete safety:** KEEP: `.claude/rules/measurement.md` and `research/out/rerun-20261126/` scripts cite/use the rerun protocol.

#### audits/2026-11-26-screener-bias-pins-preregistration.md
- **Purpose:** Pre-register a replay to assess correcting screener labels and name-keyword bias with explicit pins.
- **Frozen rules / method:**
  - Replay pinned vs current `screener_momentum_score` on 2026-09-01–11-19, recent-3-day primary membership; same symbols, next-session returns, ADT≥Rs1cr, |return|≤40%, point-in-time Bayesian metadata.
  - Ship unless pinned-minus-current paired IC t≤−2 in either half; <20 dates is LOW-DATA. Report top-50 net after 0.32% cost; shipping is label correction, not edge.
- **Results / conclusions:**
  - 29 catalog rows would change; none is in a risk-red-flag category.
  - Replay outcome: not yet measured in this preregistration; changes are prohibited until the replay verdict.
- **Open items:** none.
- **Delete safety:** KEEP: `src/server/screener_bias_pins.py` and `research/out/screener-intraday-bias-20261126/replay_pins.py` cite/use it; ledger records the later replay decision.

#### audits/2026-11-28-overdue-measurements-preregistration.md
- **Purpose:** Freeze three overdue measurement methods before reading results; prohibit production changes from any outcome.
- **Frozen rules / method:**
  - Downgrade-vs-hold: `plan_rule_measure.py --rule downgrade`, h=5, 25 bps/side; only a positive difference with >=20 effective dates supports reporting exit signals.
  - Screener momentum: `factor_edge.py`, dates >=2026-08-31, open entry, h=1/5/10; post-change only, no liquidity floor.
  - Feature ablation: h=5, turnover >=Rs1cr; paired IC difference, LOW-DATA below 20 effective dates, otherwise require |t|>=2.
- **Results / conclusions:**
  - No run results are included; measurements remain not yet measured in this document.
  - Correction: `screener_scoring_v2.csv` contains an earlier partial set; it was not used, and pre-change labels are absent from database tables.
- **Open items:** AF-20260829-12 — owner decision on post-change evidence; AF-20261008-22/39 — await powered ablation before reassessing macro-series; AF-20261117-16 — rerun after >=20 effective dates (2027-02-15).
- **Delete safety:** KEEP: `.claude/rules/measurement.md` and `research/out/macro-ablation-20261128/ablate.py` cite/use the frozen rules.

#### audits/2026-12-02-retest-preregistration.md
- **Purpose:** Pre-register read-only retests of rejected, open and untested short-horizon ideas.
- **Frozen rules / method:**
  - Existing harnesses rerun unchanged except end date; overlapping history is reproduction, not independent evidence.
  - News sentiment: ADT>=Rs10cr, price>=Rs20, next-session entry; |t|>=2.5, same sign in both halves, and top-decile net return beats universe at t>=2.
  - N2/N3: 2024-01-01..2026-12-01, h=1/5; |t|>=2.5, both halves agree, and net tail-decile excess t>=2. R6 uses Holm 5%; R7 tests combined top-decile books at 0.30% turnover cost.
- **Results / conclusions:**
  - R7 in-sample combined book: +0.15% per 5 sessions, t=1.72, Holm p=0.08, FAIL; no out-of-sample claim.
  - N3 prior period-level IC +0.019, t=5.4, but top decile loses after costs; R2b passed, while R2c's cost-aware book was not yet run.
- **Open items:** AF-20261111-02 — inspect sizing shadow after 60 forward sessions; AF-20261126-10 — grade after 20 reversal-score sessions; AF-20261126-15 — wait for 150 graded days.
- **Delete safety:** KEEP: `research/out/retest-20261202/r5_new_tests.py`, `r6_regrade.py`, `r7_combined.py` cite this protocol.

#### audits/2026-12-03-combo-reversal-shadow-preregistration.md
- **Purpose:** Test whether the R7 sector-relative-return plus delivery-trend book survives a prospective shadow period.
- **Frozen rules / method:**
  - Start 2026-12-04; form cohorts every 5 sessions; ADT>=Rs10cr, close>=Rs20, >=1,000 priced symbols/session; entry next open, exit five sessions later.
  - Three top-decile arms (rebuilt, 30% hold buffer, sector/ADT/volatility-neutralized); 0.30% round-trip cost on changed holdings.
  - Futility at first 52 cohorts; one verdict at first 150, Holm 5%; pass requires positive mean and positive in at least half of qualifying calendar years.
- **Results / conclusions:**
  - R7 in-sample result was +0.15%, t=1.72, Holm p=0.08 (FAIL); no prospective cohort existed when registered.
  - At 150 cohorts, estimated power is ~20% for +0.15% true excess and 82% for +0.30%; a non-pass means “not shown.”
- **Open items:** AF-20261203-01 — restart bharat-server to persist cohorts; recheck after three graded cohorts (2027-01-04).
- **Delete safety:** KEEP: `src/server/combo_reversal_shadow.py` and `src/server/tests/test_combo_reversal_shadow.py` freeze it; code verifies the `app_settings['combo_reversal_shadow_protocol']` hash and rejects drift.

#### audits/2026-12-03-orderbook-depth-preregistration.md
- **Purpose:** Specify depth capture and a first continuous-session order-book imbalance test.
- **Frozen rules / method:**
  - NSE five-level depth; latest F&O stock universe; sweeps at 09:20, 11:20 and 13:20 IST; only 09:20 is judged.
  - D1 best-five and D2 whole-book imbalance; measure to last eligible 5-minute bar by 15:15, controlling open-to-snapshot return.
  - First read at 60 sessions with >=150 names; Holm 5%, same sign in halves; pass also requires positive top-vs-bottom decile book net of 0.083% per leg.
- **Results / conclusions:**
  - No depth snapshots had been joined to returns; results are not yet measured.
  - The 60-session design has ~80% power only for daily IC around 0.4 SD (~0.03 if SD=0.08); earliest read projected first week of March 2027.
- **Open items:** AF-20261203-10 — collect 60 qualifying capture sessions, then run the first read (recheck 2027-03-01).
- **Delete safety:** KEEP: `src/server/nse_orderbook_depth_fetcher.py` cites this capture protocol.

#### audits/2026-12-03-participant-positions-preregistration.md
- **Purpose:** Pre-register participant-wise index futures positioning as a NIFTY50 timing signal.
- **Frozen rules / method:**
  - F1/F2 follow FII net-long share; C1 fades CLIENT share; exclude expiry and following sessions, and residualize on day-D plus trailing 5-session returns.
  - Outcomes: next-open to next-open h=1/5; 6 tests, Holm 5%; require expected sign, consistent halves and >=4/5 years.
  - Book needs alpha>0, calibrated p<0.05, 0.144% round-trip cost and 0.02%/session carry; use larger Newey-West or circular-shift p-value.
- **Results / conclusions:**
  - Inventory: 1,214 sessions (2022-01-03..2026-12-02), five participant rows/day; three NIFTY sessions lacked files.
  - No signal-return test was found; positions are published after close, so usable from D+1 open. Outcomes not yet measured.
- **Open items:** none
- **Delete safety:** KEEP: `.claude/rules/measurement.md` and `research/out/participant-20261203/run.py` cite the protocol.

#### audits/2026-12-03-unblocked-measurements-preregistration.md
- **Purpose:** Freeze read-only EVIDENCE-lane measurements that could run immediately.
- **Frozen rules / method:**
  - Common panel: ADT>=Rs10cr, price>=Rs20, >=1,000 names; next-open, h-session exit; 30-return SQL parity gate (1e-9).
  - Regime replay compares inputs; T1 compares h=5 IC; P1 needs >=60 dates, >=50 names, quintile book, 0.30% cost.
  - RSI comparison is descriptive; no model promotion; PCR pass needs calibrated p<0.05, positive net and same-sign halves.
- **Results / conclusions:**
  - T1 was amended to use 31 nightly snapshots (~6 independent h=5 windows), below the 60-date gate; IC comparison is LOW-DATA.
  - Other outcomes are absent; several tests were deferred for preregistration or promotion approval.
- **Open items:** AF-20261021-03 — repair warm-up-zero writer; AF-20261103-07/11 — finish regime-input replay then decide schedule; AF-20261103-12 — recheck HMM swap/archive gate; AF-20261118-03 — wait for 60 dates; AF-20261119-15 — complete RSI-origin comparison; AF-20261203-03 — assess matched results controls after Q3 season.
- **Delete safety:** KEEP: `.claude/rules/measurement.md`; `research/out/unblocked-20261203/common.py`, `r_regime.py`, `rest.py` cite it.

#### audits/2026-12-03-unused-sources-preregistration.md
- **Purpose:** Pre-register standard cost-aware tests for collected, unscored data sources.
- **Frozen rules / method:**
  - Liquid panel: ADT>=Rs10cr, close>=Rs20, non-suspect, >=1,000 priced names; h=5 next-open entry, point-in-time values only.
  - Daily tests require >=60 dates and >=50 median names; event tests require >=1,000 dated labels and >=8 seasons.
  - Holm 5%; pass requires positive net excess and same-sign halves; daily books charge 0.30% on changed names.
- **Results / conclusions:**
  - Inventory: estimates/surprise are 100% NULL in 4,864 rows/605 symbols; price forecasts have 8,434 snapshots/968 symbols; Trendlyne history covers 2,299 symbols/77 dates.
  - Candidate returns were not yet measured; historical consensus revisions are not point-in-time testable, so prospective shadow is required.
- **Open items:** AF-20261024-04 — continue prospective earnings-revision shadow; AF-20261203-03 — reassess event tests after Q3 season (2027-02-15).
- **Delete safety:** KEEP: `.claude/rules/measurement.md` and `research/out/unused-sources-20261203/run.py` cite this protocol.

#### audits/2026-12-13-screener-oscillator-policy-preregistration.md
- **Purpose:** Pre-register a replay of measured oversold/overbought label corrections before wiring the candidate.
- **Frozen rules / method:**
  - Compare candidate/current labels on 2026-09-01..2026-11-19; next-session open-to-close, ADT>=Rs1cr, |return|<=40%, cost 0.32%.
  - Ship unless paired daily rank-IC difference has t<=-2 in either half; fewer than 20 dates is LOW-DATA; also report top-50 net.
- **Results / conclusions:**
  - Prior NLP test: oversold t=-4.26, overbought t=-0.18; 83 catalog labels would change (not replay results).
  - Benchmark was not replayed: alpha_20d is non-null for 2/1,013 Trendlyne rows, 20/133 MoneyControl, 18/438 ETNow and 0/98 ET.
- **Open items:** none
- **Delete safety:** KEEP: `research/out/screener-oscillator-policy-20261213/replay_oscillator.py` and `src/server/screener_policy_candidates.py` cite it.

#### audits/2026-11-08-strategy-research-audit.md
- **Purpose:** Snapshot production data feasibility and an exploratory five-session momentum baseline.
- **Frozen rules / method:**
  - Not a preregistered test; baseline: momentum_12_1, 2024-01-01..2026-11-06, rebalance every 5 sessions, top 50, ADT>=Rs10cr, 25 bps/side.
  - Evaluation contract requires point-in-time liquid universe, next available open, cost/turnover, walk-forward for 5/21-session outcomes, purging and untouched final period; no pass threshold is set.
- **Results / conclusions:**
  - 90 five-session periods: +0.1287 percentage points net excess/period (t=0.55); NIFTY500 excess +0.0895 points (t=0.24).
  - One-way turnover 0.166; 8 missing exits and 5 clamped returns. Results are exploratory and inconclusive, not evidence of profitability.
- **Open items:** AF-20261008-27 — advance phased redesign review; AF-20261026-73 — evaluate frozen book after 60 forward sessions (earliest 2027-01-22); AF-20261103-08 — recheck cost-aware grading as windows mature.
- **Delete safety:** KEEP: `.agents/memory/session_journal.md` points to this audit as historical research evidence.

#### measurement-history.md
- **Purpose:** Append-only investigation narratives documenting how dated measurements, corrections, and verdicts behind `.claude/rules/measurement.md` were derived.
- **Verdict table:**

| Topic | Verdict | Key number | Date |
|---|---|---|---|
| MarketsMojo financial-trend score | Provisional positive; not wired, pending frozen forward test because historical scores may be restated. | 5-session IC 0.029 (t=6.6); 21-session top-50 net +0.89%/period (t=3.0) at 25 bps. | 2026-11-18 |
| InvestSights PE band history | Void for point-in-time measurement; apparent edge was look-ahead from rewriting history. | Initial IC 0.42 and +3.9%/period (t=7.6) invalid; ACC had 5 band values over 767 rows. | 2026-11-18 |
| High-flyer daily learner | No edge; shadow-only, withheld from frontend. | After 0.30% round-trip cost: excess −0.4377%/day (t=−2.55), 1,230 observations / 41 dates. | 2026-10-16 |
| Canonical `unified_score` | No edge; do not treat as tradeable. | 5d rank IC +0.017 over 42 dates (~8.4 effective at h=5; short-panel). | 2026-08-27 |
| `engine_composite_scores` | No edge under standard harness; remains unwired. | 5d IC +0.083, AUC 0.526 over 46 dates (~9 effective at h=5); 21d AUC 0.540 over 30 dates (~1.4 effective at h=21). | 2026-08-27 |
| Screener contribution to blend | Harmful in the bisection; `smart_money` inert. | Adding screener costs 0.0136 IC at 5d and 0.0163 at 21d; smart-money arm identical to baseline. | 2026-08-23 |
| Technical-signal engines | No edge at 1/5/21d with next-open entry. | `win_probability` open-entry IC/AUC: 0.020/0.500, 0.065/0.510, 0.084/0.523 (38 dates at h=21, ~1.8 effective). | 2026-08-27 |
| `win_probability` native-label grade | Discriminates the model's path-barrier label, but this is not a profit verdict; cost-aware portfolio result says do not trade. | Native-label AUC 0.617 (1d), 0.600 (5d; 63 dates ≈12.6 effective); cost run +1.52%/period, t=1.54, 7 periods, 83.4% turnover. | 2026-08-20 |
| `mean_reversion_14` portfolio | Long-only oversold composite not significant; do not wire into production. | +0.044%/period, t=+0.64; 278 periods, 2/6 years positive. | 2026-08-20 |
| Direct emitted-signal grading | No significant edge at any horizon in the expanded sample; technical next-session result remains underpowered. | 1/5/21d t=−1.16/−1.03/−0.43 over 20/19/12 dates; technical next-open 1d +0.11%, t=+2.13 over 12 dates. | 2026-08-22 |
| `stock_delivery_data.delivery_pct` | Real two-tail direction signal, but not a viable long-only factor after costs. | Quintile spread +0.1917pp/day (t=+7.82); long-only 21d net −1.04%/period (t=−1.48). | 2026-08-12 |
| `gap_down` and `gap_up` portfolios | Both significantly negative net of costs; turnover trap, not continuation or reversal edge. | 21d t=−3.54 and −3.55; 5d `gap_down` t=−9.0. | 2026-08-13 |
| Sector-neutral value/momentum | Sector neutralization rejected; it reduced value results even on an identical universe. | Book-to-price +0.821%/mo (t=2.10) control to +0.456%/mo (t=1.14) neutralized. | 2026-08-12 |
| Individual daily screeners | No individual screener survives multiple-testing correction; population leans negative. | 0/552 survive FDR or Bonferroni; mean 1d excess −0.0596pp (t=−6.46). | 2026-08-11 |
| Intraday screeners | Nothing established as tradeable; sign is weighting-sensitive and effects do not cover costs. | Row-weighted mean −0.019pp; 11/42 positive; best net at 15 bps −0.004%. | 2026-08-11 |
| Daily gainer/loser screeners | Descriptive of the move already made, not predictive continuation. | Next-session excess +0.003pp (t=+0.13) overall. | 2026-08-11 |
| `factor_backtest.py` exit-pricing repair | Harness bug fixed; after remeasurement no factor has a credible positive edge. | 26 factors; `insider_net` rerun t=1.73, below significance and multiple-testing bar. | 2026-08-12 |
| `factor_backtest.py` daily-rebalance benchmark | Benchmark bug fixed; universe return near-invariant to rebalance interval. | +26.13%/yr at 1d, +23.30% at 5d, +20.31% at 21d. | 2026-08-12 |
| ML training label / promotion gate | Triple-barrier label avoids path-barrier label inflation; CV values across labels are not comparable and do not establish live edge. | CV AUC 0.7664 (old label) vs 0.5203 (triple barrier); new held-out AUC 0.5384. | 2026-08-21 |
| BiLSTM promotion | Candidate rejected by saturation guard despite CV AUC; realized edge remains unproven. | Walk-forward AUC 0.6493, but saturation fraction 0.536 exceeded 0.5. | 2026-08-25 |
| Futures positioning scores | Low-data, no verdict; basis is only a watch candidate, not an edge claim. | 3 dates; basis IC +0.156 on 846 rows. | 2026-08-27 |
| Recommendation-log regrade | Corrected historical labels make performance market-like, not evidence of ranking edge. | 10,996 rows regraded; 5,071 labels changed; mean net return +1.69% vs +1.61% gross universe. | 2026-11-18 |

- **Open items:**
  - AF-20261019-02 — Wait for the frozen forward-test decision at 100 sessions (~2027-04); assess the preregistered 3% tier.
  - AF-20261118-03 — Recheck at 60 dates (2027-01-15); measure unified-ranking impact before changing the multiplier.
- **Delete safety:** `git grep -n -F "measurement-history" -- . ':!graphify-out' ':!docs/session-log.md'` cites `.claude/hooks/verify-gate.mjs`, `.claude/hooks/verify-gate.test.mjs`, `.claude/rules/measurement.md`, `.claude/rules/ml-model-bugs.md`, `.claude/skills/onboard-data-source/SKILL.md`, `.claude/skills/verify-gate-runner/SKILL.md`, `CONTEXT.md`, `docs/audit-findings-archive.md`, `docs/audits/2026-12-03-participant-positions-preregistration.md`, `docs/measurement-history.md`, `src/server/factor_backtest.py`, `src/server/ml_ensemble.py`, `src/server/queues.ts`, and `src/server/unified_ranker.py`. **KEEP:** `measurement.md` explicitly points here for derivations; deleting loses the evidence trail, method details, and corrections/retractions supporting dated verdicts.

#### audit_e2e_2026-10-24.json
- **Purpose / result summary:**
  - Records an end-to-end run for 10 selected movers in a 500-name tradeable universe, BEAR regime (probability 0.7046); canonical batch date is 2026-10-26.
  - Overall verdict PASS: 25/25 stages alive and zero failures; `win_probability` feature covered 9/10 selected symbols (AVONMORE missing).
- **Delete safety:** `git grep -n -F "audit_e2e_2026-10-24.json" -- . ':!graphify-out' ':!docs/session-log.md'` returned no cited-by files. Keep if the dated run evidence is needed; deleting loses its selected names, stage/call outputs, and PASS record.

#### factor-drift/*.json
- `baseline.json` and `run-2026-08-12.json` are factor-drift check snapshots; `git grep -n -F "factor-drift" -- . ':!graphify-out' ':!docs/session-log.md'` finds only `scripts/factor_drift_check.py` (the output-directory writer). Keep to preserve the baseline and dated drift evidence; no other in-repo reference was found.
<!-- digests:end -->
