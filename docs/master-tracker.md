# Master tracker — audit, research and observation items

> **Generated — do not edit.** Rebuild with `node scripts/buildMasterTracker.mjs`; `--check` fails if stale.
> A read-only view of [audit-findings.md](./audit-findings.md), the only backlog. Close items there
> (date + evidence, see `.claude/rules/findings-ledger.md`), then rebuild. Nothing here owns state.

Ledger: 544 rows, **192 open**, 352 closed. Source: `docs/audit-findings.md`.

| Bucket | Open |
|---|---|
| Needs a user decision | 49 |
| Deploy-pending (restart / migration needed) | 40 |
| Calendar-blocked (waiting on elapsed time) | 55 |
| Depends on another row | 4 |
| Evidence / measurement required | 36 |
| Investigate / monitor / accept | 8 |

## Next rechecks

| Recheck | ID | Lane | Item |
|---|---|---|---|
| 2026-12-28 | AF-20261211-07 | INVESTIGATE | data-integrity / intraday-rebased-bars-before-september |
| 2026-12-28 | AF-20261107-06 | INVESTIGATE | ml / native-exit-crash |
| 2026-12-28 | AF-20261103-12 | INVESTIGATE | model-promotion / hmm-swap-steps-labels |
| 2026-12-28 | AF-20261215-01 | FIX | study-grader / stale-preopen-call-validity |
| 2026-12-28 | AF-20261220-20 | INVESTIGATE | performance / fetcher-runtime |
| 2026-12-28 | AF-20261221-04 | DECISION | measurement / instagram-setups |
| 2026-12-28 | AF-20261221-05 | INVESTIGATE | data / intraday-zero-bars |
| 2026-12-28 | AF-20261221-10 | FIX | data-integrity + measurement / dividend-basis-writers-and-verdict-wor… |
| 2026-12-28 | AF-20261221-15 | INVESTIGATE | schema-hygiene / retired-empty-tables |
| 2026-12-28 | AF-20261221-16 | INVESTIGATE | naming / one-name-two-meanings |
| 2026-12-28 | AF-20261221-20 | INVESTIGATE | tests / pytest-native-access-violation |
| 2026-12-28 | AF-20261222-02 | FIX | data / names-that-stopped-trading-still-quoted-and-graded |
| 2026-12-28 | AF-20261222-30 | FIX | jobs / intraday-ranker-does-not-wait-for-its-bars |
| 2026-12-28 | AF-20261222-41 | FIX | memory / server-memory-limits-reach-only-the-launcher |
| 2026-12-28 | AF-20261224-61 | FIX | data-integrity / nifty-basis-is-not-a-futures-price |

## Open items by what blocks them

### Needs a user decision (49)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260829-11 | 2026-08-29 | FIX | cross-writer | 2026-12-26 (Claude, overdue pass): needs a user decision. The live labels are now: Decreasing Promoter Pledge bullish, Turnaround Champs bearish, Increasing Trading Activity with Negative Weekly returns bearish. The key… | 2027-01-23 |
| AF-20260829-12 | 2026-08-29 | EVIDENCE | scoring-authority | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation: accept the applied labels, since no reading separates them from the old ones. Recheck: 2027-01-23. Earlier: 2026-12-17 (Cla… | 2027-01-23 |
| AF-20260910-05 | 2026-09-10 | FIX | deploy-reliability | 2026-12-26 (Claude, overdue pass): needs a user decision. Unchanged: the Startup-folder script exists and runs only after a login; no scheduled task exists. Recommendation: create the task to run at boot; it needs an ad… | 2027-01-09 |
| AF-20260911-04 | 2026-09-11 | INVESTIGATE | infrastructure | 2026-12-26 (Claude, overdue pass): needs a user decision, and much improved. Same log parse over the last 7 days, 1,392 checkpoints: sync median 0.04s, p99 15.7s, maximum 101s, 3 over 60s (it was p99 103s, maximum 286s,… | 2027-01-23 |
| AF-20260917-14 | 2026-09-17 | MONITOR | platform-availability | Update 2026-12-21 - still needs a user decision. Every pm2 app received an explicit `Stopping app` at 12:01:37 IST on 12-18 and no daemon ran until 12-20 13:02; who or what stopped it is not established. The host then s… | 2027-01-05 |
| AF-20260927-18 | 2026-09-27 | EVIDENCE | ml-model | 2026-12-26 (Claude, overdue pass): EVIDENCE; needs a user decision on a retrain window. The window it waited for ended with AF-20260913-02 (closed as moot 2026-11-12). Decide it together with AF-20261001-48. Recheck: 20… | 2027-01-23 |
| AF-20260929-08 | 2026-09-29 | **NEEDS A USER DECIS | data-sources | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation: retire both `bharat_alpha` connectors, because `insider_trades` and `insider_transactions` are already filled by this platf… | 2027-01-23 |
| AF-20260930-26 | 2026-09-30 | INVESTIGATE | host-memory | 2026-12-26 (Claude, overdue pass): needs a user decision. 0.5 of 23 GB RAM free, commit 42.7 of 46.0 GB (93%). Largest: WSL 10.9 GB, `llama-server` 4.5 GB, Claude 3.2 GB, VS Code 2.4 GB. Recommendation: unload the local… | 2027-01-09 |
| AF-20261001-48 | 2026-10-01 | DEPENDS | measurement | 2026-12-26 (Claude, overdue pass): EVIDENCE; needs a user decision on a retrain window. The window this row waited for no longer exists: AF-20260913-02 was closed as moot on 2026-11-12 when deep learning was retired. `o… | 2027-01-23 |
| AF-20261003-09 | 2026-10-03 | NEEDS A USER DECISIO | production-hardening | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation unchanged: do (b) for the three burned tables, decline (c), leave (a) until the host has spare memory (0.5 GB free today). R… | 2027-01-23 |
| AF-20261008-30 | 2026-10-09 | DEPENDS | accuracy-honesty-program | 2026-12-26 (Claude, overdue pass): needs a user decision on each F simplification step. no new check was run; the backfills stay declined. Recheck: 2027-02-27. Earlier: 2026-12-17 (Claude, read-only head/status): unchan… | 2027-02-27 |
| AF-20261017-11 | 2026-10-17 | INVESTIGATE | disaster-recovery / correlated-storage-risk | Owner decided 2026-12-23: keep the second copy on the laptop's other drive (D:), after being told C: and D: are one physical disk. First scheduled copy verified 2026-12-23 23:27 IST (6,297,282,685 bytes on both drives,… | 2027-01-15 |
| AF-20261019-02 | 2026-10-19 | INVESTIGATE | data-coverage / unconsumed-data | 2026-12-26 (Claude, overdue pass): calendar-blocked. The owner already decided on 2026-11-18; the first verdict is due about April 2027. The nightly test last reported success on 2026-12-26. Recheck: 2027-04-15. Earlier… | 2027-04-15 |
| AF-20261021-07 | 2026-10-21 | ACCEPT | repo-hygiene / stale-worktrees | 2026-12-21: four extra worktrees are left (`.claude/worktrees/hermes-config-yaml-error-b4bb87`, `postmerge-schema-20261029`, `bsi-incoming-build-20261215`, `bsi-screener-verify-20261106`); only the first is inside the r… | 2027-01-31 |
| AF-20261025-01 | 2026-10-25 | EVIDENCE | degenerate-input / dead-blend-component | Open, needs a user decision (2026-12-24): AF-20261126-10 is graded, and leaving the constant screener score out (reversal only) orders stocks no better, +0.0010 IC, t 0.42. Recommendation: keep the constant, because nei… | 2026-12-31 |
| AF-20261026-54 | 2026-10-26 | INVESTIGATE | data-coverage / onboarding-candidates | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation unchanged: NSE short-selling disclosures only. Recheck: 2027-01-23. Earlier: 2026-12-17 (Claude, read-only head/status): unc… | 2027-01-23 |
| AF-20261030-05 | 2026-10-30 | EVIDENCE | scoring / risk-veto-direction | 2026-12-21 pre-registered test, look-back read: LOW-DATA, no label changed. Penalty-made Sells minus Holds, Rs 5 cr, 25 entry dates (5 independent): -0.006% at 5 sessions, 95% [-0.75, +0.73]; +0.015% at 1 session, 29 da… | 2027-02-26 |
| AF-20261103-15 | 2026-11-03 | INVESTIGATE | deploy-integrity / shared-live-tree | 2026-12-26 (Claude, overdue pass): needs a user decision, and smaller. Pages have been served from a tested build since 2026-12-26 (AF-20261222-82), so unfinished page work no longer goes live. Server `.ts` and Python s… | 2027-01-23 |
| AF-20261103-17 | 2026-11-03 | EVIDENCE | scoring-input / cross-date-regime-pick | 2026-12-26 (Claude, overdue pass): EVIDENCE, larger than recorded, and needs a user decision on whether the maximum is intended. The query takes the HIGHER win probability of two sessions, not the latest, so it carries… | 2027-01-02 |
| AF-20261103-05 | 2026-11-03 | FIX | security / network-exposure | 2026-12-26 (Claude, overdue pass): needs a user decision. Unchanged; details stay out of this public file and were given to the owner directly. Recheck: 2027-01-09. Earlier: 2026-12-08 (Copilot, log review): the Mac dev… | 2027-01-09 |
| AF-20261103-07 | 2026-11-03 | EVIDENCE | scoring / regime-step-in-labels | 2026-12-21 pre-registered test, look-back read: LOW-DATA, no weight changed. Fixed 0.54/0.46 weights cut label churn from 13.35% to 12.09% a batch (18.4% to 11.1% on the 5 switch batches), and the Buy list stays between… | 2027-02-26 |
| AF-20261106-04 | 2026-11-06 | EVIDENCE | data-integrity / screener-membership-under-capture | 2026-12-27 (Claude): measured, still needs a user decision; do not switch alone. On 2026-12-24 the features see 71,692 of 196,037 open memberships. Replay of the active model with all of them: rank correlation 0.9474 an… | 2027-01-23 |
| AF-20261112-12 | 2026-11-12 | INVESTIGATE | data / possible-unadjusted-history-10x-seam | 2026-12-26 (Claude, overdue pass): needs a user decision on AQYLON part (b). no new check was run; the segments in AF-20261208-04 were applied on 2026-12-17. SIKKO, GOLDIAM and the wrong factor rows are the remainder. R… | 2027-01-16 |
| AF-20261112-09 | 2026-11-12 | DECISION | scheduling / feature-refresh-before-its-inputs | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation unchanged: accept it, because only the drift check reads the newest row. Recheck: 2027-01-23. Earlier: 2026-12-17 (Claude, r… | 2027-01-23 |
| AF-20261113-30 | 2026-11-13 | INVESTIGATE | sources / tej-upstox-bse-candidates | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation: decline all three until a tested use needs them. Recheck: 2027-01-23. Earlier: 2026-12-17 (Claude, read-only head/status):… | 2027-01-23 |
| AF-20261113-28 | 2026-11-13 | FIX | data-integrity / nse-mcp-corporate-action-authority | 2026-12-26 (Claude, overdue pass): needs a user decision on whether to build it (depends on AF-20261112-12). No nightly source reads NSE's official MCP or TEJ; TEJ is used only by two repair scripts. Recheck: 2027-01-16… | 2027-01-16 |
| AF-20261113-03 | 2026-11-13 | FIX | data-gap / futures-history-and-option-history-stop | 2026-12-26 (Claude, overdue pass): needs a user decision on a nightly schedule. no new check was run; recommendation unchanged: grade `oi_buildup` first. Recheck: 2027-01-23. Earlier: 2026-12-17 (Claude, read-only head/… | 2027-01-23 |
| AF-20261119-05 | 2026-11-19 | EVIDENCE | data-coverage / first-page-only-screener-membership | 2026-12-26 (Claude, overdue pass): EVIDENCE; needs a user decision on how many screeners to page. No screener holds more than 100 stocks and 150 of 903 hold exactly 100 by open memberships in `screener_appearances` (a d… | 2027-01-23 |
| AF-20261204-04 | 2026-12-04 | FIX | data-integrity / price-repair-leftovers | 2026-12-26 (Claude, overdue pass): needs a user decision on (3); (2) still lacks an exchange record. No HeatCharting table exists. LANCER: NSE itself published a previous close of 149.70 on its 2026-08-17 return after t… | 2027-01-16 |
| AF-20261205-02 | 2026-12-05 | FIX | jobs / weekend-makeup-skipped-and-saturday-misdated | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation unchanged: accept. Recheck: 2027-01-23. Earlier: 2026-12-17 (Claude, read-only): the weekday make-up path works: after the 1… | 2027-01-23 |
| AF-20261206-01 | 2026-12-06 | EVIDENCE | feature-definition / two-windows-one-column | Open, needs a user decision: rewrite the stored rows or not, and separate the stored `fii_3d_net` from the score's input. The 10-day and 3-day fix is live and checked 2026-12-24 (Claude): PR 191, `bharat-server` restart… | 2027-01-05 |
| AF-20261206-02 | 2026-12-06 | DECISION | strategy-research / intraday-phase-scope | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation: do not start intraday research; every intraday input tested so far has no edge. Recheck: 2027-02-27. Earlier: 2026-12-17 (C… | 2027-02-27 |
| AF-20261208-04 | 2026-12-08 | EVIDENCE | data-integrity / production-basis-scan | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; still open: TMPV, the 64 names with a non-clean ratio, KSOLVES, SIKKO, HERITGFOOD and the 92 names MoneyControl errored on. Recheck: 2027-01-16. Earlier… | 2027-01-16 |
| AF-20261208-13 | 2026-12-08 | EVIDENCE | feature-input-integrity / repeated-neutral-pcr-needs-o… | Evening run and retrain both checked 2026-12-25; open only for the roughly 7,000 other ratios that differ from that day's own. `technical_signals` for 12-24 holds 0 rows at 1.0 (219 real, 2,089 blank of 2,308), and `fea… | 2027-01-05 |
| AF-20261209-25 | 2026-12-09 | INVESTIGATE | schedule / intraday-cron-window-wider-than-session | 2026-12-26 (Claude, overdue pass): needs a user decision, now counted. Server logs from 2026-12-21 17:05 to 12-25 00:00: 21 out-of-hours skips each for `intraday-fetcher` and `live-screener-collect` against 96 completio… | 2027-01-23 |
| AF-20261210-06 | 2026-12-10 | EVIDENCE | temporal / signal-lifecycle-factor-expiry | 2026-12-17 ~09:31 IST (Claude; owner: do what is best): session shadow fixed and live-verified. `_record_session_shadow` now scores with `SHADOW_CAT_WT`, the map the live-membership shadow of AF-20261025-01 already uses… | 2027-01-15 |
| AF-20261210-02 | 2026-12-10 | FIX | deploy / pulled-changes-not-deployed-or-reported | 2026-12-26 (Claude, overdue pass): needs a user decision. `core.hooksPath` is unset and `DEPLOY_ON_PULL` is absent on this host, so a pull deploys nothing. The orchestrator now publishes pages through `npm run web:relea… | 2027-01-09 |
| AF-20261212-06 | 2026-12-12 | EVIDENCE | data-integrity / derived-vwap-feature-history | 2026-12-26 (Claude, overdue pass): needs a user decision. The feature showed no edge when last graded (2026-09-11, open entry: IC 0.002 at 5, 0.014 at 10, 0.009 at 21 sessions), on the unrepaired values. Recommendation:… | 2027-01-23 |
| AF-20261212-09 | 2026-12-12 | DECISION | data-source / atlas-families-and-identifier-gaps | 2026-12-26 (Claude, overdue pass): needs a user decision on items 1 and 4. no new check was run; no source was added. Recheck: 2027-01-23. Earlier: Needs a user decision on items 1 and 4 (Recheck: 2026-12-19); deploy: n… | 2027-01-23 |
| AF-20261213-05 | 2026-12-13 | EVIDENCE | measurement / alpha-term-constant-and-benchmark-offset | 2026-12-26 (Claude, overdue pass): needs a user decision. no new check was run; recommendation: compute alpha only over rows that have a benchmark, after a replay. Recheck: 2027-01-23. Earlier: Open, needs a user decisi… | 2027-01-23 |
| AF-20261215-01 | 2026-12-15 | FIX | study-grader / stale-preopen-call-validity | Fixed 2026-12-26 on the owner's yes; pending the next live run (Sunday 2026-12-27 14:00 IST). `_preopen_snapshot` now drops expired calls and undated Buy calls only; Sell, Strong Sell and Hold count again. Run read-only… | 2026-12-28 |
| AF-20261220-03 | 2026-12-20 | INVESTIGATE | data-coverage / core-universe-gaps | Open, needs a user decision: whether to join filings across renames for (c). 2026-12-27 (Claude): (e) verified, the Sunday run wrote 662 profiles; (f) verified, `breakout_probability` for 2026-12-16 is 2,302 of 2,302. R… | 2027-01-10 |
| AF-20261221-04 | 2026-12-21 | DECISION | measurement / instagram-setups | Open, needs a user decision (Recheck: 2026-12-28). 11 of 12 daily setups fail the frozen rule (2012-2026, 0.30% a round trip, against an equal-weight benchmark and a random-entry control with the same exit). D12 (BTST s… | 2026-12-28 |
| AF-20261221-15 | 2026-12-21 | INVESTIGATE | schema-hygiene / retired-empty-tables | Needs a user decision: drop the three tables with their readers and docs, or keep them. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261221-16 | 2026-12-21 | INVESTIGATE | naming / one-name-two-meanings | Needs a user decision: expose an `rsi_14` name through a `semantic.*` view (migration), keeping the base columns. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261222-83 | 2026-12-22 | FIX | platform-availability / no-alert-from-outside | Needs a user decision: the owner creates two free checks and puts their URLs in `.env` (`HEALTHCHECK_PLATFORM_URL`, `HEALTHCHECK_BACKUP_URL`). Close once an alert has arrived from a real missed ping. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261223-42 | 2026-12-23 | EVIDENCE | data-integrity / next-session-price-on-prior-row | Retrained and one normal evening seen, 2026-12-25; open because the live ensemble is still the 12-09 model, trained on the uncleaned columns. The retrain ran 2026-12-25 00:42 to 02:38 IST, both steps exit 0 (`logs/retra… | 2027-01-15 |
| AF-20261224-91 | 2026-12-24 | FIX | data-integrity / et-15m-open-and-close-exchanged | Open, needs a user decision (the regrade). `passes()` now rejects an exchanged session and one with under 70% of the exchange volume, and ET is no longer a default source. Upstox was checked on 63 random days no repair… | 2026-12-28 |
| AF-20261226-29 | 2026-12-26 | EVIDENCE | ml-input-quality / fill-step-skips-a-day | 2026-12-27 (Claude): EVIDENCE, calendar-blocked. Fix live since 01:12 IST 2026-12-27 (owner said go ahead); the first real run is Monday 12-28, about 20:15. Not yet seen working on a real night. Correction: there are TW… | 2026-12-29 |

### Deploy-pending (restart / migration needed) (40)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20261107-06 | 2026-11-07 | INVESTIGATE | ml / native-exit-crash | Rechecked 2026-12-21: ml-ensemble-train also succeeded on 2026-12-20 (69.4 min) with no abnormal exit; still no run with signals left to score after training. Recheck: 2026-12-28. Earlier: Rechecked 2026-12-08: `ml-ense… | 2026-12-28 |
| AF-20261115-01 | 2026-11-15 | EVIDENCE | data-coverage / forward-earnings-calendar-thin | Update 2026-11-18 20:10 IST: the scheduled step works; open, EVIDENCE and calendar-blocked to about 2027-02-20 (first useful read mid-December). Tonight's ml-daily-ops step wrote snapshot_date 2026-11-18 with no manual… | 2027-02-20 |
| AF-20261117-14 | 2026-11-17 | EVIDENCE | product / event-inside-hold | Open — EVIDENCE (penalty), calendar-blocked; the tags are live. Measurement run 2026-11-20 16:26 IST (`plan_rule_measure.py --rule events`, h5, since 2026-09-01, 9,240 Buy calls, paired within date): ex-date in window,… | 2027-01-20 |
| AF-20261120-06 | 2026-11-20 | FIX | keys / screener-appearances-pk-without-source | 2026-12-26 (Claude, overdue pass): EVIDENCE: identity capture is live; the source-aware consumers wait for the paired replay. no new check was run; nothing is deploy-pending here any more. Recheck: 2027-01-23. Earlier:… | 2027-01-23 |
| AF-20261203-01 | 2026-12-03 | EVIDENCE | measurement / combo-reversal-forward-arm | Calendar-blocked. Rules frozen in `docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md` and hashed into `app_settings['combo_reversal_shadow_protocol']` on its first `--persist` run; weekly cohorts from 2026… | 2027-01-04 |
| AF-20261209-14 | 2026-12-09 | FIX | measurement / live-screener-holdout-not-date-grouped | Rechecked 2026-12-23: merged and on the production host; calendar-blocked. Friday 2026-12-25 is an NSE holiday, when this chain is skipped, so the first Friday run is 2027-01-01. Recheck: 2027-01-02. Earlier: DEPLOY-PEN… | 2027-01-02 |
| AF-20261209-27 | 2026-12-09 | FIX | measurement / factor-edge-effective-date-denominator | Rechecked 2026-12-26: calendar-blocked. The fix is on the production host; the newest re-grade in `factor_edge_history` is from 2026-12-20 20:46 IST, before it, and the next weekly job is due 2026-12-27. Recheck: 2027-0… | 2027-01-02 |
| AF-20261222-02 | 2026-12-22 | FIX | data / names-that-stopped-trading-still-quoted-and-gra… | Deployed: `bharat-server` restarted 08:37:48 and `ml-api` 08:37:54 IST on 2026-12-22 with no job active. Read back: MITTAL is gone from the live Gainers list (it still led at +900% until the 08:38:51 refresh), impossibl… | 2026-12-28 |
| AF-20261222-30 | 2026-12-22 | FIX | jobs / intraday-ranker-does-not-wait-for-its-bars | DEPLOY-PENDING (AF-20261126-10 graded 2026-12-24, so its inputs are free to change): fixed on a branch 2026-12-22 (the ranker waits up to 8 minutes after the slot for the fetch that started in its own cycle, then ranks… | 2026-12-28 |
| AF-20261222-25 | 2026-12-22 | FIX | frontend / buy-levels-beside-a-sell-call | 2026-12-26 (Claude, overdue pass): live and tested, waiting for a sighting. no new check was run; the earlier dates in this cell hid the 2027-01-15 one. Recheck: 2027-01-15. Earlier: Fixed 2026-12-22 (Claude). No entry,… | 2027-01-15 |
| AF-20261222-26 | 2026-12-22 | FIX | data-correctness / nan-return-counted-as-a-win | Rechecked 2026-12-26: calendar-blocked. No live screener backtest has been stored since the fix; the newest is from 2026-12-17 23:07 IST (the 2026-12-20 date below belongs to a different backtest), and all 37 stored tha… | 2027-01-02 |
| AF-20261223-33 | 2026-12-23 | FIX | frontend / split-shown-as-gap-down | DEPLOY-PENDING (laptop update; the job starts the script fresh, no restart): writer half fixed 2026-12-24, after AF-20261126-10 was graded. `preopen_fetcher.py` leaves the gap empty on a split or bonus ex-date from the… | 2027-01-08 |
| AF-20261224-61 | 2026-12-24 | FIX | data-integrity / nifty-basis-is-not-a-futures-price | Open, calendar-blocked: stored history repaired 2026-12-26: 94 dates of `NIFTY_BASIS_PCT` and `NIFTY_CONTANGO` (2026-07-06 to 12-24) rebuilt from the exchange F&O file and two Saturdays deleted; 24 December reads +8.49.… | 2026-12-28 |
| AF-20261224-62 | 2026-12-24 | FIX | data-integrity / screener-exit-written-in-two-steps | Open, calendar-blocked: no Trendlyne screener sync has run on the new code (last 24 December 18:51 IST). Read 26 December: 0 open rows without a membership, 0 pairs open twice. Close after Monday's evening sync if both… | 2026-12-29 |
| AF-20261224-63 | 2026-12-24 | FIX | notification / old-headline-sent-again-every-morning | DEPLOY-PENDING (`bharat-server` restart). A headline is now sent once in 30 days. Stop and target alerts stay once a day, and "<Company>: NSE Announcements", the title of every filing, may repeat on a later day. Close a… | 2026-12-28 |
| AF-20261224-110 | 2026-12-24 | FIX | scoring-input / 52-week-patterns-cannot-fire | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-111 | 2026-12-24 | FIX | scoring-input / average-of-too-few-bars | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-112 | 2026-12-24 | FIX | scoring-input / tied-values-ranked-by-input-order | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-113 | 2026-12-24 | FIX | scoring-input / missing-momentum-scored-as-a-downtrend | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261224-92 | 2026-12-24 | FIX | data-integrity / intraday-bars-never-compared-with-the… | 2026-12-25 ~03:37 IST: 24 December is checked (run by hand by another session, 03:29): `intraday-day-check` passes, 4,731 of 4,765 core stock-days verified, 34 bad and taken out, 0 unchecked. Still to see: the nightly s… | 2026-12-30 |
| AF-20261225-01 | 2026-12-25 | FIX | performance / nightly-sort-carries-the-screener-list | Open, calendar-blocked: the nightly job has not run on the new code (last 24 December 22:19 IST, 8 files, about 2.99 GB, old code). Read the Postgres log after Monday 28 December. Recheck: 2026-12-29. Earlier: Fixed: `s… | 2026-12-29 |
| AF-20261225-04 | 2026-12-25 | FIX | data-sources / mf-stock-holdings-hides-refusals | Fixed: a refused page is an error, counted and printed, and more than 15% of them fail the step. DEPLOY-PENDING: live at the first run after the laptop pulls main. Whether the 84 were refused is not known; the next run… | 2027-01-02 |
| AF-20261225-10 | 2026-12-25 | FIX | jobs / holiday-ranking-does-not-wait-for-its-inputs | DEPLOY-PENDING: built 2026-12-25, needs a merge and a `bharat-server` restart. The holiday ranking now waits, up to 2.5 h, for the `ml-daily-ops` run of its own batch. Proof to collect: the next weekday holiday, ranking… | 2027-01-27 |
| AF-20261225-07 | 2026-12-25 | FIX | data-integrity / iv-hv-ratio-empty-and-hidden | The NaN half is live (the script is read fresh); the step now runs after the stock IV pass, DEPLOY-PENDING (`bharat-server` restart). Run by hand on 2026-12-25 for 12-24: 224 ratios, 0 NaN (0 and 2,308 before). The rati… | 2026-12-29 |
| AF-20261225-30 | 2026-12-25 | FIX | scoring-input / put-call-ratio-of-any-age | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-31 | 2026-12-25 | FIX | scoring-input / old-news-counted-as-recent | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-32 | 2026-12-25 | FIX | ml-input / news-average-filled-forward | Open, calendar-blocked: merged (PR 215) on the owner's yes and live since the `bharat-server` restart of 2026-12-25 16:23 IST. No scoring run has used it yet: 25 December was a holiday. Close after the first run, Monday… | 2026-12-29 |
| AF-20261225-60 | 2026-12-25 | FIX | data-retention / database-size | Open, calendar-blocked: the 7-day history code is live since the `bharat-server` restart of 26 December 13:39 IST. 615,404 of 3,084,607 `mc_general_metrics` rows are still older than 7 days; the next ET Marketstats sync… | 2026-12-29 |
| AF-20261226-21 | 2026-12-26 | FIX | jobs / long-python-call-cut-at-five-minutes-and-run-ag… | Fixed 2026-12-26: `alphaQuantClient.ts` uses axios, as `pythonApi.ts` does, and a header or body timeout is no longer retried. DEPLOY-PENDING: live at the next `bharat-server` restart. Close when a run longer than five… | 2026-12-30 |
| AF-20261226-22 | 2026-12-26 | FIX | monitoring / holiday-read-as-a-stale-job | Fixed 2026-12-26: `getStaleJobs` also takes out time that fell on a trading holiday, from the session window the late-job check already uses. DEPLOY-PENDING: live at the next `bharat-server` restart. Close on the next h… | 2027-01-27 |
| AF-20261226-23 | 2026-12-26 | FIX | monitoring / newest-session-treated-as-a-holiday | Fixed 2026-12-26 and read live with the new code: only 25 December is a holiday. DEPLOY-PENDING: live at the next `bharat-server` restart. Close when the running server's late list is read after the restart. Recheck: 20… | 2026-12-28 |
| AF-20261227-01 | 2026-12-27 | FIX | data-integrity / frozen-quant-scores | 2026-12-27 (Claude): fixed. The run deletes what it did not rewrite, reads active names and clean bars only, and `quant-scores-freshness-coverage` warns on old rows. Replayed on live prices: 154 names' confluence input… | 2026-12-28 |
| AF-20261227-02 | 2026-12-27 | FIX | job-order / risk-metrics-after-scorer | 2026-12-27 (Claude): fixed, order swapped in `screeners.jobs.ts`, both writers stamp. `bharat-server` and `ml-api` restarted 2026-12-27 02:51 IST, health 200. DEPLOY-PENDING: live code, first output is the 2026-12-28 ru… | 2026-12-28 |
| AF-20261227-05 | 2026-12-27 | FIX | backtest / costs-timing-metrics | Reopened 2026-12-27 (Claude): DEPLOY-PENDING. Still old in `alphaquant-api` (running since 2026-12-24; it serves the daily stock scoring, the universe backtest and portfolio analytics): needs its restart (owner decision… | 2026-12-28 |
| AF-20261227-06 | 2026-12-27 | FIX | macro-input / repo-rate-never-stored | 2026-12-27 (Claude): fixed and read back. Read from the RBI home page; live rows for 2026-12-27: repo 6.0, 10-year minus repo 1.27. `macro-series-freshness` now watches it. The scorer's rate-change input compares the la… | 2026-12-28 |
| AF-20261227-08 | 2026-12-27 | FIX | measurement / correlation-of-prices | 2026-12-27 (Claude): fixed. Both use returns on shared dates. Latest 21-day sector values move by at most 0.13. `sector_global_corr_21d` is a model input, so the active model was replayed read-only on 2026-12-24 with th… | 2026-12-28 |
| AF-20261227-09 | 2026-12-27 | FIX | data-integrity / quarantine-ignored | Reopened 2026-12-27 (Claude): DEPLOY-PENDING. Still old in `alphaquant-api` (running since 2026-12-24; it serves the daily stock scoring, the universe backtest and portfolio analytics): needs its restart (owner decision… | 2026-12-28 |
| AF-20261227-12 | 2026-12-27 | FIX | execution / prices-off-tick | 2026-12-27 (Claude): fixed in the shared level functions of both languages, the confluence setup, the trailing stop, the ranker's fallback entry zones, the intraday levels, the exit policy, the strategist agent and the… | 2026-12-28 |
| AF-20261227-14 | 2026-12-27 | FIX | data-integrity / frozen-pattern-win-rates | 2026-12-27 (Claude): fixed. The run deletes what it did not rewrite, in the same transaction and only when it wrote something; the dated history table keeps the past. `bharat-server` and `ml-api` restarted 2026-12-27 02… | 2026-12-28 |
| AF-20261227-18 | 2026-12-27 | FIX | scoring / screener-direction-opposite-to-name | 2026-12-27 (Claude): corrected by owner decision, against a failed measurement. Rule set before the run: apply unless a half reads t <= -2. Both parts failed it (54 dates, next-day rank IC: labels +0.011 to 0.000, secon… | 2026-12-28 |

### Calendar-blocked (waiting on elapsed time) (55)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-19 | 2026-09-27 | EVIDENCE | measurement | 2026-12-26 (Claude, overdue pass): calendar-blocked. 30 SIDEWAYS and 16 BEAR sessions exist since 2026-08-10; the row needs about 300. Recheck: 2027-12-31. Earlier: OPEN — calendar-blocked, and correctly so. Re-check on… | 2027-12-31 |
| AF-20260930-14 | 2026-09-30 | FIX | data-freshness | 2026-12-21 read: not converging any more. Of 2,575 ACTIVE names, 257 have no daily row (273 on 12-12), 426 are older than 30 days (402), 1,225 older than 14 days (1,132), oldest 11-17. The 12-18 slice of 110 names was l… | 2027-01-08 |
| AF-20261003-08 | 2026-10-03 | EVIDENCE | measurement | 2026-12-26 (Claude, overdue pass): EVIDENCE. Experiment 6 has passed the date this row set (about 20 five-session periods): `nt_index_pcr_ts` holds 129 days (2026-06-30..12-25), about 25 periods. Splitting them by put-c… | 2027-01-16 |
| AF-20261007-05 | 2026-10-07 | EVIDENCE | measurement | 2026-12-26 (Claude, overdue pass): calendar-blocked. The frozen forward test (`forward_test_report`, hash 13210b4e2c3ae688) still runs nightly, last 2026-12-25; its 100-session point is unchanged at about late February… | 2027-03-01 |
| AF-20261008-05 | 2026-10-08 | EVIDENCE | scoring-information | Open - calendar-blocked until 2027-02-26 (the redefinition needs the same forward-test arbiter as AF-20261007-05); the misleading presentation is fixed now. The 'most accurate tier' wording on the Top Picks filter and t… | 2027-02-26 |
| AF-20261008-16 | 2026-10-08 | EVIDENCE | ranker-overlays | 2026-11-03 re-check: `CONTEXT.md` now states what the blend and the refusal do today (verified on the 2026-11-02 run). Unchanged otherwise; the unblock date stands. Earlier state: Open - EVIDENCE + calendar-blocked unti… | 2027-02-26 |
| AF-20261008-17 | 2026-10-08 | EVIDENCE | probability-honesty | Shadow refit started 2026-10-29 (user decision): `ml_calibration.shadow_recalibrate_per_horizon` fits one isotonic calibrator per horizon (same WIN vs LOSS/STOP_LOSS target, technical source, 0.5 excluded, same point-in… | 2027-02-26 |
| AF-20261008-21 | 2026-10-08 | EVIDENCE | regime-honesty | 2026-12-26 (Claude, overdue pass): EVIDENCE, no longer calendar-blocked. 94 point-in-time regime dates exist since 2026-08-10 (the row asked for 60+), so the replay can run. The lag is confirmed: all 30 SIDEWAYS session… | 2027-01-09 |
| AF-20261008-22 | 2026-10-08 | EVIDENCE | ml-macro-features | Run 2026-11-28, calendar-blocked (LOW-DATA). Rule fixed first (`docs/audits/2026-11-28-overdue-measurements-preregistration.md`); script and output in `research/out/macro-ablation-20261128/`. 191,207 h5 rows, 99 labelle… | 2027-02-01 |
| AF-20261008-25 | 2026-10-08 | EVIDENCE | unmeasured-veto | Open - EVIDENCE + calendar-blocked until 2027-02-26. Correction 2026-10-30: date-only `screener_membership_snapshot` cannot establish a point-in-time set when same-day runs union; see AF-20261030-10. The veto flag is no… | 2027-02-26 |
| AF-20261008-27 | 2026-10-08 | EVIDENCE | over-engineering | Update 2026-10-29: the phased redesign is written up in `docs/redesign-plan-2026-10-29.md` (point-in-time master, one research harness, portfolio construction replacing the blend, data-surface cut, orchestration), with… | 2027-01-22 |
| AF-20261008-39 | 2026-10-10 | EVIDENCE | macro-series | Read 2026-11-28, depends on AF-20261008-22. BRENT and USDINR `ret_5d` are NULL on all 111 rows since 07-01; `GIFT_NIFTY` and `GIFTNIFTY` differ on 92 of 100 shared dates (91 by more than 0.5 point). The ablation is LOW-… | 2027-02-01 |
| AF-20261008-42 | 2026-10-11 | EVIDENCE | preregistered-shadow-arm | Open - EVIDENCE + calendar-blocked until 2027-06-30. Pre-registered 2026-10-11 before any Q2 value was parsed: weekly cohorts of consolidated reporters (ADT >= Rs10cr), first-reported PAT growth YoY from the filing's ow… | 2027-06-30 |
| AF-20261013-07 | 2026-10-13 | EVIDENCE | model-calibration / no-edge | Open; no threshold, weight or score was changed. The existing zero-dispersion guard dynamically excludes the engine. Correct work is a coordinated horizon-specific label/calibration contract and forward-measured retrain… | 2027-02-26 |
| AF-20261024-04 | 2026-10-24 | EVIDENCE | unconsumed-data / alpha-research | 2026-12-26 (Claude, overdue pass): calendar-blocked. The nightly run this row waited to see has happened: `earnings_revision_shadow` was generated 2026-12-25 and covers 9,133 symbol-period metrics; the archive holds 25,… | 2027-03-31 |
| AF-20261026-45 | 2026-10-26 | EVIDENCE | data-honesty / label-economics | 2026-12-26 (Claude, overdue pass): calendar-blocked. 41 of the 100 sessions after 2026-10-26 have passed (8 of 20 separate 5-session windows). Recheck: 2027-03-26. Earlier: Open (EVIDENCE). Not acted on deliberately: a… | 2027-03-26 |
| AF-20261027-06 | 2026-10-27 | EVIDENCE | earnings-season / forward-test | Open - calendar-blocked. Rule frozen in `PROTOCOL['price_lead']` (ep-v2): cohorts whose first reaction is on or after 2026-10-28, one-sided t >= 1.65 over at least 10 results-weeks. Graded nightly in `earnings_preview_b… | 2027-02-20 |
| AF-20261026-73 | 2026-10-27 | EVIDENCE | trading / forward-proof | Open - calendar-blocked until >= 60 forward sessions (earliest ~2027-01-22). Built: `paper_book.py` - a frozen 10-name selective low-turnover long book on the published ranking and on reblend_no_ml, 16 bps/side, graded… | 2027-01-22 |
| AF-20261103-12 | 2026-11-03 | INVESTIGATE | model-promotion / hmm-swap-steps-labels | Rechecked 2026-12-23: calendar-blocked on the first promoted candidate. The live file is still from 2026-10-25 and the candidate from 2026-11-08. Recheck: 2026-12-28. Earlier: Update 2026-11-17: no swap has happened: `h… | 2026-12-28 |
| AF-20261103-08 | 2026-11-03 | EVIDENCE | measurement / flat-grading-cost | 2026-12-26 (Claude, overdue pass): calendar-blocked. 51 sessions since costs began on 2026-10-12, about 10 of the 20 separate 5-session windows needed. Recheck: 2027-03-10. Earlier: Measured 2026-11-03, open as EVIDENCE… | 2027-03-10 |
| AF-20261108-02 | 2026-11-08 | EVIDENCE | strategy-research / multi-horizon | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the paired price-plus-delivery comparison has not been run, and no strategy is promoted. Recheck: 2027-01-23. Earlier: Open - EVIDENCE. Next: establish… | 2027-01-23 |
| AF-20261111-02 | 2026-11-11 | EVIDENCE | preregistered-shadow-arm / sizing | Open - calendar-blocked until 60 forward sessions from 2026-11-12 (earliest ~2027-02-09). Re-check `app_settings['sizing_shadow_report']`; never change PROTOCOL in place (exit 2 = drift, start a version 2). Nothing touc… | 2027-02-09 |
| AF-20261117-16 | 2026-11-17 | EVIDENCE | product / exit-downgrade-events | Run 2026-11-28, calendar-blocked (LOW-DATA). `plan_rule_measure.py --rule downgrade`: 10,516 Buy calls since 09-01, 4,895 downgraded inside the window (4,878 to Hold, 17 to Sell); exit minus hold +0.05% a trade, t 0.08,… | 2027-02-15 |
| AF-20261118-03 | 2026-11-18 | EVIDENCE | scoring / uniform-signal-quality-multiplier | Measured 2026-12-03 (T1, `docs/audits/2026-12-03-unblocked-measurements-preregistration.md` with its amendment; output `research/out/unblocked-20261203/``rest.txt`); open, EVIDENCE, calendar-blocked. Recheck: 2027-01-15… | 2027-01-15 |
| AF-20261119-08 | 2026-11-19 | EVIDENCE | learning-loop / follow-up-arms | 2026-12-26 (Claude, overdue pass): calendar-blocked. 24 of the 100 sessions after 2026-11-19 have passed. Recheck: 2027-04-21. Earlier: Open — calendar-blocked (EVIDENCE). Shadow arm `reblend_sector_rs_gate` (x0.7 hairc… | 2027-04-21 |
| AF-20261126-15 | 2026-11-26 | EVIDENCE | measurement / forward-shadow-arm-gap-up-delay | Rechecked 2026-12-23: calendar-blocked. 14 of 150 days graded, mean D -0.031, t -0.10, LOW-DATA. Recheck: 2027-03-31. Earlier: Open: calendar-blocked (updated 2026-11-27). Protocol frozen in production (`app_settings['g… | 2027-03-31 |
| AF-20261202-02 | 2026-12-02 | EVIDENCE | measurement / forward-test-low-data | Calendar-blocked. At about one graded date per session the 5-day horizon needs about 100 graded dates, so roughly 69 more sessions: about mid-March 2027 (estimate, from session counts, not computed with the holiday cale… | 2027-01-04 |
| AF-20261203-10 | 2026-12-03 | EVIDENCE | data-collection / no-continuous-session-orderbook | Built 2026-12-03: `nse_orderbook_depth_fetcher.py` (NSE quote service, five levels each side; MoneyControl's depth route is BSE only), table `nse_orderbook_depth` (migration applied to production), three sweeps a day at… | 2027-03-01 |
| AF-20261208-12 | 2026-12-08 | INVESTIGATE | datasource-qualification / mac-capture-is-not-windows-… | 2026-12-26 (Claude, overdue pass): INVESTIGATE, depends on AF-20261208-10. no new check was run; the seven earnings-date ids and the feature_store recomputation are still open. Recheck: 2027-01-16. Earlier: 2026-12-12 r… | 2027-01-16 |
| AF-20261210-16 | 2026-12-10 | EVIDENCE | measurement / low-data-backlog-and-stale-usable-rows | Open, calendar-blocked: 61 columns still LOW-DATA, clearing h5 at 100 dates in about 24-38 sessions. 2026-12-11 07:48 IST the re-grade ran and was persisted (`factor_edge.py --table technical_signals --entry open --hori… | 2027-01-18 |
| AF-20261211-04 | 2026-12-11 | EVIDENCE | measurement / preopen-rows-in-gate-history | Open, calendar-blocked: needs about 20 graded pre-open sessions to compare the gate's trailing edge with and without pre-open rows (count by `computed_ts` 02:20 UTC). Recheck: 2026-12-31 | 2026-12-31 |
| AF-20261211-06 | 2026-12-11 | FIX | data-freshness / unscheduled-candidate-source | Open, calendar-blocked until the first scheduled run (2027-01-22 01:00 IST). DEPLOYED 2026-12-12 16:21 IST (commit b878d65a; `bharat-server` restarted with 0 active jobs across 76 queues; BullMQ scheduler read back afte… | 2027-01-23 |
| AF-20261217-08 | 2026-12-17 | EVIDENCE | measurement / market-lab-agreement-shadow-verdict | Open - calendar-blocked; recorder DEPLOYED 2026-12-17. Table `market_lab_agreement_shadow` (migration `20261217100000`, applied to production) seeded with 172 rows (73 agree, 25 disagree, 74 neutral, 0 unmatched; 0 rows… | 2027-02-10 |
| AF-20261217-12 | 2026-12-17 | EVIDENCE | measurement / closed-at-high-forward-arm | Calendar-blocked (futility look ~Dec 2027, verdict ~early 2031). Rules frozen in `docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md`, hashed into `app_settings['closed_at_high_shadow_protocol']` on the fir… | 2027-01-04 |
| AF-20261220-05 | 2026-12-20 | FIX | performance / core-universe-collection-cut | Open, calendar-blocked: the other fetchers' timings come from their next runs; training on rows liquid at the time (`liquid_rows`) is under test against the full-list model. 2026-12-27 (Claude): no trading session since… | 2026-12-30 |
| AF-20261220-19 | 2026-12-20 | EVIDENCE | measurement / bonus-caution-forward-test | Open, calendar-blocked: forward test frozen in `docs/audits/2026-12-20-bonus-caution-forward-preregistration.md`; counts announcements from 2026-12-21, one verdict at 100 graded or 2028-12-31. No recommendation changes… | 2027-06-30 |
| AF-20261220-20 | 2026-12-20 | INVESTIGATE | performance / fetcher-runtime | Open, calendar-blocked: the next monthly run gives a second timing; compare it per stock with vendor response time. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261221-02 | 2026-12-21 | EVIDENCE | measurement / turn-of-month-shadow | Open, calendar-blocked: the owner approved the forward shadow on 2026-12-21 (`docs/audits/2026-12-21-turn-of-month-forward-preregistration.md`, `research/out/deep-history-20261221/tom_forward.py`, which reproduces the 2… | 2027-01-31 |
| AF-20261221-07 | 2026-12-21 | data | data + frontend / orderflow-confirmation | Read 2026-12-25: rows arrive. 50 stocks a day on 12-22, 12-23 and 12-24, from 09:16 or 09:17 to 15:31 IST; unclear share 1.4%, 1.5% and 1.1%; captured volume against the exchange's day, median 0.92, 0.93 and 0.95 (lowes… | 2027-03-22 |
| AF-20261221-10 | 2026-12-21 | FIX | data-integrity + measurement / dividend-basis-writers-… | OPEN: calendar-blocked until the next scheduled gap-fill runs the new code. Recheck: 2026-12-28. Check: non-suspect bars dated after 2026-12-21 that `split_only`/`split_dividend` writers stored 0.1-15% below the bhavcop… | 2026-12-28 |
| AF-20261222-70 | 2026-12-22 | FIX | data-integrity / yahoo-scaled-bars-still-writable | Rechecked 2026-12-26: calendar-blocked, 2 of 5 sessions clean. On 2026-12-23 and 24, 5,137 non-suspect bars (EQ 4,758, BE 317, BZ 62) were compared with the official file; the only one off is SBCL on 2026-12-23, explain… | 2027-01-02 |
| AF-20261222-41 | 2026-12-22 | FIX | memory / server-memory-limits-reach-only-the-launcher | 2026-12-25: first evening run read from `[MEMORY]`, in the process started 2026-12-24 18:15 IST. `heapUsed` peaked at 540 MB at 21:31 and its low points stayed between 427 and 462 MB from 19:46 to 00:31, so no growth ov… | 2026-12-28 |
| AF-20261222-43 | 2026-12-22 | FIX | performance / serial-bulk-fetch-and-history-rewrites | 2026-12-25 03:35 IST: the other four were run by hand on the owner's word, all exit 0 and no refusal logged, but with little to ask: `mf_holdings` 0 (931 fresh), `financial_ratios` 6 of 6, `working_capital` 83 without d… | 2027-01-02 |
| AF-20261222-60 | 2026-12-22 | FIX | realtime / overnight-news-never-flagged | Open, calendar-blocked: for the 23 and 24 December lists 17 bearish high-impact headlines each fell in the window, none on a published pick. For the 28 December list one so far (JSWSTEEL, 25 December 19:00 IST), a five-… | 2027-01-05 |
| AF-20261224-40 | 2026-12-24 | FIX | scheduling / ranking-waits-for-steps-it-does-not-read | Calendar-blocked; deploy-pending (merge, then a `bharat-server` restart). The 22 steps run in `ml-nightly-extras`, queued when the core run ends; scripts, arguments and core order unchanged. Measurement, reader map and… | 2027-01-04 |
| AF-20261224-41 | 2026-12-24 | FIX | scheduling / ranking-checks-two-of-six-inputs | Calendar-blocked; deploy-pending (merge, then a `bharat-server` restart). All six are in `RANKER_UPSTREAM`; the start stays 22:30 IST and the wait stays at most 40 min (owner decision 2026-12-24). Close after five tradi… | 2027-01-04 |
| AF-20261224-80 | 2026-12-24 | FIX | agents / morning-alpha-credits-passing-mentions | Live since the 2026-12-24 15:35:14 IST `bharat-server` restart on 8679706c (health 200); calendar-blocked until the next Morning Alpha run. Tested on the live version: 39 pytest and 38 vitest passed; on the old code the… | 2026-12-28 |
| AF-20261225-02 | 2026-12-25 | EVIDENCE | measurement / forward-paper-test-10-session-liquid-buys | Calendar-blocked. `liquid_hold_shadow.py` rules are frozen in `app_settings` (`liquid_hold_shadow_protocol`, 2026-12-25 03:04 IST); the nightly step and `liquid-hold-shadow-freshness` went live with the `bharat-server`… | 2027-01-18 |
| AF-20261225-08 | 2026-12-25 | FIX | data-sources / yahoo-ticker-map-names-that-do-not-exist | Open, calendar-blocked: gap-fill skipped the 25 December holiday, so the absence of FSN.NS lines since then proves nothing. Read after Monday 28 December. Recheck: 2026-12-29. Earlier: Fixed: the three entries are gone,… | 2026-12-29 |
| AF-20261225-21 | 2026-12-25 | FIX | ml / confluence-trainer-reads-todays-ranks | Fixed: the trainer reads `quant_scores_history` strictly before the signal date (history from 2026-08-12, older rows take the default 50). Live on the next nightly `--train`, no restart needed. The gate held honest retr… | 2026-12-29 |
| AF-20261225-22 | 2026-12-25 | FIX | ml / ensemble-trainer-reads-todays-sector-earnings | Fixed: the three training queries select NULL for these figures, so a retrain drops or ignores the four features until a history table exists; scoring uses each saved model's own feature list. A `fetched_at` cut-off was… | 2026-12-28 |
| AF-20261225-13 | 2026-12-25 | ACCEPT | security / lightgbm-crafted-model-file | Open, calendar-blocked: 4.7.0 is the newest release and no fixed one exists. Not reachable here today: we load only models we trained, and no code in `src/server`, `scripts`, `backend-python/app` or `bharat_alpha/src` a… | 2027-01-25 |
| AF-20261226-01 | 2026-12-26 | FIX | data-correctness / one-broker-call-counted-under-sever… | Fixed: a row is kept only when the target in its heading is the target served, with the report's file name settling ties (200 live rows: one broker left in 36 of 38 repeated groups, the file name settles 2; three report… | 2026-12-30 |
| AF-20261226-10 | 2026-12-26 | FIX | data-integrity / bars-scaled-for-dividends-and-one-mis… | Open, calendar-blocked. Recheck: 2027-01-12. After the two January splits, check that the nightly job applied them, confirm the KMSUGAR event at NSE, then ask the owner once for all remaining bars. List: `backups/audit-… | 2027-01-12 |
| AF-20261226-32 | 2026-12-26 | EVIDENCE | measurement / four-shadow-versions-of-the-score | 2026-12-26 (Claude): EVIDENCE, calendar-blocked. LOW-DATA: 25 to 27 graded sessions, about 5 independent windows, and the four ideas came from the same period, so these readings are not a test. Only sessions after 2026-… | 2027-01-23 |

### Depends on another row (4)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260905-15 | 2026-09-05 | — | scheduling | 2026-12-26 (Claude, overdue pass): depends on the bhavcopy cutover, which has not happened. `queues.ts` still describes the NSE reconcile as running alongside the Yahoo write. The first reader named here is gone: deep l… | 2027-01-23 |
| AF-20261113-29 | 2026-11-13 | EVIDENCE | sources / trendlyne-replacement-plan | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the replacement plan stands and no Trendlyne input was swapped. Recheck: 2027-01-23. Earlier: Update 2026-11-19 (owner asked for alternate vendors after… | 2027-01-23 |
| AF-20261208-06 | 2026-12-08 | FIX | writes / keyed-update-deadlock-with-compression-policy | Rechecked 2026-12-23: depends on AF-20261208-10. The writer completes nightly on this host (15 s on 12-22) and the service logs kept from 12-12 on hold no `DeadlockDetected`. The retry itself has not been seen in use. R… | 2027-01-05 |
| AF-20261208-10 | 2026-12-08 | INVESTIGATE | semantic-layer / windows-target-and-consumer-qualifica… | 2026-12-26 (Claude, overdue pass): INVESTIGATE; depends on a retrain artifact to replay. no new check was run; the artifact replay and point-in-time certification are still open. Recheck: 2027-01-16. Earlier: 2026-12-11… | 2027-01-16 |

### Evidence / measurement required (36)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260913-07 | 2026-09-13 | EVIDENCE | ml-input-quality | 2026-12-26 (Claude, overdue pass): EVIDENCE. The guard still runs after the fill, unchanged. It matters more than thought: AF-20261226-29 shows 64 columns going blank on alternate nights; they feed 68 of the 412 active… | 2027-01-23 |
| AF-20260926-08 | 2026-09-26 | EVIDENCE | feature-definition | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; deep learning, whose checkpoints blocked the change, was retired on 2026-11-11, so the remaining step is choosing one definition and replaying the ensem… | 2027-01-23 |
| AF-20261004-07 | 2026-10-04 | EVIDENCE / INVESTIGA | scoring-input-integrity | 2026-12-26 (Claude, overdue pass): EVIDENCE. `scripts/integrity_sweep.py` re-run read-only: exit 1, now on 2 scoring-critical tables instead of 6. `technical_signals`: `pcr_vol` (blank on purpose, AF-20261208-13), `earn… | 2027-01-09 |
| AF-20261021-03 | 2026-10-21 | EVIDENCE | data-integrity / warm-up-zero-fill | Open, EVIDENCE: the writer is fixed 2026-12-26 (PR 235): `above_sma200`, `adx`, `di_plus`, `di_minus`, `atr_14` and `atr_pct` stay empty during warm-up. Stored history is not repaired, and a rebuild of a 504-day window… | 2026-12-29 |
| AF-20261024-03 | 2026-10-24 | EVIDENCE | API-performance / diagnostics | Rechecked 2026-12-23, open, EVIDENCE: one production read took 6.8 s, under the 15 s limit. Behaviour during a backup or cold start is still unmeasured. Recheck: 2027-01-05. Earlier: Query/UI repairs deployed 8a3bb6f2;… | 2027-01-05 |
| AF-20261028-07 | 2026-10-28 | EVIDENCE | position-sizing / unvalidated-breakout-path | 2026-12-26 (Claude, overdue pass): EVIDENCE. `max(ml_bet, bo_bet)` is unchanged in `unified_ranker.py`; the comparison without the breakout leg has not been run. Recheck: 2027-01-23. Earlier: Open: determine contributio… | 2027-01-23 |
| AF-20261028-06 | 2026-10-28 | EVIDENCE | position-sizing / assumed-edge-and-misleading-monitor | 2026-12-26 (Claude, overdue pass): EVIDENCE. `DEFAULT_EXPECTED_EDGE_PCT = 5.0` is unchanged in `unified_ranker.py`; the replay has not been run. Recheck: 2027-01-23. Earlier: Open: replay the actual pre-cost positive po… | 2027-01-23 |
| AF-20261030-19 | 2026-10-30 | EVIDENCE | analyst-estimates / same-day-partial-replacement | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the append-only archive of AF-20261024-04 covers four other tables, not `analyst_estimates_history`. Recheck: 2027-01-23. Earlier: Design append-only pe… | 2027-01-23 |
| AF-20261030-16 | 2026-10-30 | EVIDENCE | data-provenance / news-first-observed | 2026-12-26 (Claude, overdue pass): EVIDENCE. `news_symbol_link` still has no receipt time (columns: news_id, symbol, published_at, sentiment_score). Recheck: 2027-01-23. Earlier: Preserve immutable first observation plu… | 2027-01-23 |
| AF-20261030-13 | 2026-10-30 | EVIDENCE | recommendation-review / selected-wrong-calls | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; its parts are tracked by the AF-20261030 rows it names. Recheck: 2027-01-23. Earlier: Individual capture, cutoff, measurement and veto issues are tracke… | 2027-01-23 |
| AF-20261030-11 | 2026-10-30 | EVIDENCE | signal-accuracy / mutable-precursors | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; precursor values are still read from the mutable table. AF-20261226-29 is a concrete case: past days are filled in after they were scored. Recheck: 2027… | 2027-01-23 |
| AF-20261030-09 | 2026-10-30 | EVIDENCE | measurement / ex-post-price-floor | 2026-12-26 (Claude, overdue pass): EVIDENCE, now sized. Over 24 sessions (2026-11-20..12-24) 38 of 54,306 stock-days entered the Rs 20 cohort only by that day's close, 15 of them rising 5% or more, and 52 left it. The b… | 2027-01-23 |
| AF-20261103-13 | 2026-11-03 | EVIDENCE | position-sizing / removed-engine-drives-size | Open - EVIDENCE. Decided 2026-11-04 under the user's instruction to use best judgement: keep the tilt, change nothing. No user reads this size as advice: `scoringService.ts` returns `position_size_pct: null` with `posit… | 2027-01-22 |
| AF-20261104-01 | 2026-11-04 | EVIDENCE | measurement / post-run-input-archive | 2026-12-26 (Claude, overdue pass): EVIDENCE. `ranker_input_snapshot.py` still marks its archives `unverified_database_observation`; values are not captured as they are consumed. Recheck: 2027-01-23. Earlier: Open: captu… | 2027-01-23 |
| AF-20261119-23 | 2026-11-19 | EVIDENCE | data-timing / annual-only-earnings-surprise | 2026-12-26 (Claude, overdue pass): EVIDENCE. `earnings_surprise_fetcher.py` still requests `frequency=12` only. Recheck: 2027-01-23. Earlier: Open - EVIDENCE: a quarterly net-profit surprise is a new model input; at lea… | 2027-01-23 |
| AF-20261119-12 | 2026-11-19 | EVIDENCE | product / portfolio-risk-view | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the display part is live; the exposure rule still needs a `paper_book.py` measurement. Recheck: 2027-01-23. Earlier: Open (EVIDENCE) — display diagnosti… | 2027-01-23 |
| AF-20261203-03 | 2026-12-03 | EVIDENCE | measurement / unused-sources-standard-test | Measured 2026-12-03 (pre-registered `docs/audits/2026-12-03-unused-sources-preregistration.md`, output `research/out/unused-sources-20261203/`; harness gate 30/30). Eleven tests, Holm at 5%: price-target upside and revi… | 2027-02-15 |
| AF-20261204-07 | 2026-12-04 | EVIDENCE | macro-feature / eco-calendar-today-only | Rechecked 2026-12-23, open, EVIDENCE: unchanged, no future dates. The 12-22 evening fetch returned 0 events and the latest stored event is 12-21. The search for a source with future dates is still not done. Recheck: 202… | 2027-01-05 |
| AF-20261209-23 | 2026-12-09 | EVIDENCE | classification / screener-cci-overbought-bias-conflict | 2026-12-26 (Claude, overdue pass): EVIDENCE. `screener_master` now holds "15 min CCI Overbought" as neutral, as the tests expect (AF-20261213-04), but `screener_scoring_v2.csv` still labels the CCI Overbought family bul… | 2027-01-23 |
| AF-20261209-29 | 2026-12-09 | EVIDENCE | measurement / factor-edge-unadjusted-verdict-family | 2026-12-26 (Claude, overdue pass): EVIDENCE, half done. `_verdict` now needs an absolute IC of 0.03 and a calibrated p under 0.05. The family correction is still missing: over the 97 latest whole-universe readings that… | 2027-01-23 |
| AF-20261210-05 | 2026-12-10 | EVIDENCE | feature-definition / days-since-dividend-stepwise-stale | 2026-12-26 (Claude, overdue pass): EVIDENCE, carrier found. `densify_feature_matrix.py` copies the previous session's value forward: `days_since_dividend` is not in its `NEVER_FILL` list. On 2026-12-24, when the step sk… | 2027-01-02 |
| AF-20261212-11 | 2026-12-12 | EVIDENCE | feature-coverage / screener-streak-counts-two-of-four-… | 2026-12-26 (Claude, overdue pass): EVIDENCE, partly counted. 714 symbols with an open ETnow or ET Marketstats membership have no open streak in `screener_history_log` (3,208 symbols against 3,151). The per-day count and… | 2027-01-23 |
| AF-20261215-04 | 2026-12-15 | EVIDENCE | measurement / pynecore-intrabar-retest-changes-signal-… | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the retest has no valid output and its blocker stands. Recheck: 2027-01-23. Earlier: Open — EVIDENCE: freeze the daily signal decisions and replay fills… | 2027-01-23 |
| AF-20261220-12 | 2026-12-20 | EVIDENCE | data-quality / stale-yahoo-market-cap | Open, EVIDENCE: left as is because the effect is small. `market_cap_style` carries a weight of 0.0099 and the only floor is Rs 500 crore. Fix if a size filter or position limit starts to use it. Recheck: 2027-01-20. | 2027-01-20 |
| AF-20261221-27 | 2026-12-21 | EVIDENCE | jobs / one-off-connection-timeouts | Both recovered without action. The 12-18 session had already been loaded on 12-20, so the failed run lost no data. Reopen as FIX if either returns while the host is awake and no large folder is being deleted. Recheck: 2… | 2027-01-05 |
| AF-20261224-114 | 2026-12-24 | EVIDENCE | scoring-rule / setups-stored-as-no-pattern | Open: EVIDENCE. Arms `KEEP_ALL`, `KEEP_ACTIVE` and `BOTH` ran once on 2026-12-25 in a replay that was INVALID, so nothing is decided; none reached t 2.39. Needs new dates, not a re-run on the same ones. Recheck: 2027-02… | 2027-02-15 |
| AF-20261225-05 | 2026-12-25 | EVIDENCE | ml-input / iv-near-results-can-never-fire | Open: a dead model input, no effect on the published ranking while the ensemble is out of the blend. Correcting it means ATM IV over realised volatility, both in percent, which changes a feature: do it with a retrain an… | 2027-01-15 |
| AF-20261226-03 | 2026-12-26 | EVIDENCE | measurement / broker-call-grade-used-repeated-calls | Open: re-grade with one row per (stock, target, posting time). The October script was not kept (searched the repository, its history and the laptop on 2026-12-26), so this needs a new, pre-registered script. The per-bro… | 2027-01-05 |
| AF-20261226-04 | 2026-12-26 | EVIDENCE | scoring / falling-price-screen-as-company-risk | Open: EVIDENCE. Changing it moves labels, and the similar relabel in AF-20261105-03 failed its replay, so replay 8653 and 8654 with `scripts/measure_veto_removal_replay.py` (its targets are fixed to 8486 and 8651, so ad… | 2027-01-09 |
| AF-20261226-30 | 2026-12-26 | EVIDENCE | ml-input-quality / earnings-shocker-flag | Open, EVIDENCE: `ml_ensemble.py` and `movement_predictor.py` read the flag. Next: (a) run the backfill from stored rows on a timeout; (b) define a shocker by result date and size of move, or drop the input, after a repl… | 2027-01-09 |
| AF-20261226-31 | 2026-12-26 | EVIDENCE | measurement / all-time-win-rate-tile | Tile and grader code fixed on the owner's yes (2026-12-26); stored grades still need a user decision. `simulate_exit` now fills a stop at the bar's open when it opened beyond the stop, and every loader passes the open;… | 2027-01-09 |
| AF-20261226-33 | 2026-12-26 | EVIDENCE | ml-input-quality / pre-open-columns-never-written | 2026-12-26 (Claude): EVIDENCE. Found, not fixed: writing the true values changes model inputs, and past days hold copied ones. The AF-20261226-29 fix stops the copying, which leaves these columns blank until this row is… | 2027-01-05 |
| AF-20261226-34 | 2026-12-26 | EVIDENCE | ml-input-quality / carry-limit-restarts-every-night | 2026-12-26 (Claude): EVIDENCE. Not part of the AF-20261226-29 fix, on purpose: every past session was built this way, so changing it alters training and scoring together. Next action: keep each column's last real report… | 2027-01-23 |
| AF-20261227-04 | 2026-12-27 | EVIDENCE | measurement / screener-direction | 2026-12-27 (Claude): EVIDENCE. Verdict no; ranker weight stays 0. Only sessions after 2026-12-24 can test the learned weights again; about 100 are needed. Recheck: 2027-05-24. | 2027-05-24 |
| AF-20261227-10 | 2026-12-27 | EVIDENCE | feature-definition / adx-two-definitions | 2026-12-27 (Claude): history rewritten with the owner's yes. `scripts/repair/repair_grid_adx.py` updated 219,836 grid rows in production (1,641 kept: no usable bar); the share above 25 went from 0.582 to 0.377 and the s… | 2026-12-29 |
| AF-20261227-13 | 2026-12-27 | EVIDENCE | ml-input / sector-benchmark-map | 2026-12-27 (Claude): fixed, on the owner's condition that the replay is small. Every stored label now has a benchmark (S&P 500 unless it is Energy, Materials or Financials), and the benchmark's previous session is used.… | 2026-12-29 |

### Investigate / monitor / accept (8)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-10 | 2026-09-27 | INVESTIGATE | architecture | Open: item 3b fixed 2026-12-26 (PR 235): an engine with no weight in any regime is recorded as context, not as support (`test_semantic_evidence.py::test_an_engine_without_weight_is_context_not_support`). The remaining i… | 2027-01-15 |
| AF-20260929-10 | 2026-09-29 | **FIX — the premise  | scoring-authority | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the unknown-sector bucket needs a measured before and after. Recheck: 2027-01-23. Earlier: Data import DONE (verified 2026-10-05); the cap-semantics que… | 2027-01-23 |
| AF-20261030-17 | 2026-10-30 | INVESTIGATE | data-provenance / stale-news-links | 2026-12-26 (Claude, overdue pass): EVIDENCE, now sized. Last 14 days, 16,479 links: 9 (0.05%) name a stock no longer in the article, 1,876 article stocks have no link, and 1,865 links (11%) hold a sentiment score that d… | 2027-01-23 |
| AF-20261119-02 | 2026-11-19 | INVESTIGATE | plan-lifecycle / strong-buy-never-trailed | Open - EVIDENCE. Recheck: 2028-02-01. Measured on production 2026-12-26 as registered: only 3 windows of 15 sessions exist, trail minus fixed stop is +0.003% for STRONG_BUY (t 0.03) and +0.028% for BUY (t 0.31), LOW-DAT… | 2028-02-01 |
| AF-20261211-07 | 2026-12-11 | INVESTIGATE | data-integrity / intraday-rebased-bars-before-september | Open, evidence: per symbol, check the factor against TEJ/NSE and which writer stored the bars; keep factors at or below 0.8 and days whose rescaled last bar is within 1% of the NSE close; check `unified_signal_outcomes`… | 2026-12-28 |
| AF-20261221-05 | 2026-12-21 | INVESTIGATE | data / intraday-zero-bars | Open, evidence (Recheck: 2026-12-28). Fixed for new data: `_upsert_bars` (shared by `moneycontrol_fetcher`) and `parse_bars` drop zero-priced bars, and both outcome resolvers skip the stored ones. Repaired in production… | 2026-12-28 |
| AF-20261221-20 | 2026-12-21 | INVESTIGATE | tests / pytest-native-access-violation | EVIDENCE: if it recurs, run with `-v` and record the last test named. Recheck: 2026-12-28. | 2026-12-28 |
| AF-20261224-99 | 2026-12-24 | INVESTIGATE | ops / windows-kernel-pool-growth | EVIDENCE: needs a reboot, then the same pool-tag reading right after it and again after 1 and 3 days. If `File` grows again, turn off one candidate at a time. Recheck: 2026-12-31. | 2026-12-31 |

## Source documents and the open items they feed

Documents that cite ledger IDs. “Open” counts rows still open in the ledger.

| Document | AF ids cited | Open | Open IDs |
|---|---|---|---|
| [audits/2026-11-12-ledger-triage.md](./audits/2026-11-12-ledger-triage.md) | 200 | 64 | AF-20260930-26, AF-20261111-02, AF-20261108-02, AF-20261026-73, AF-20261107-06, AF-20261106-04, … |
| [measurement-history.md](./measurement-history.md) | 147 | 28 | AF-20261030-05, AF-20261019-02, AF-20261118-03, AF-20261008-16, AF-20261221-04, AF-20261221-05, … |
| [redesign-plan-2026-10-29.md](./redesign-plan-2026-10-29.md) | 28 | 12 | AF-20261008-27, AF-20261008-16, AF-20260917-14, AF-20261017-11, AF-20261008-21, AF-20261008-17, … |
| [audits/2026-12-03-unblocked-measurements-preregistration.md](./audits/2026-12-03-unblocked-measurements-preregistration.md) | 8 | 5 | AF-20261118-03, AF-20261203-03, AF-20261103-07, AF-20261103-12, AF-20261021-03 |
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
| [audits/2026-12-27-screener-direction-preregistration.md](./audits/2026-12-27-screener-direction-preregistration.md) | 1 | 1 | AF-20261227-04 |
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
