# Master tracker — audit, research and observation items

> **Generated — do not edit.** Rebuild with `node scripts/buildMasterTracker.mjs`; `--check` fails if stale.
> A read-only view of [audit-findings.md](./audit-findings.md), the only backlog. Close items there
> (date + evidence, see `.claude/rules/findings-ledger.md`), then rebuild. Nothing here owns state.

Ledger: 666 rows, **157 open**, 509 closed. Source: `docs/audit-findings.md`.

| Bucket | Open |
|---|---|
| Needs a user decision | 13 |
| Deploy-pending (restart / migration needed) | 18 |
| Calendar-blocked (waiting on elapsed time) | 82 |
| Depends on another row | 7 |
| Evidence / measurement required | 30 |
| Fix lane (actionable now) | 1 |
| Investigate / monitor / accept | 6 |

## Next rechecks

| Recheck | ID | Lane | Item |
|---|---|---|---|
| 2027-01-02 | AF-20261209-14 | FIX | measurement / live-screener-holdout-not-date-grouped |
| 2027-01-02 | AF-20261220-05 | FIX | performance / core-universe-collection-cut |
| 2027-01-02 | AF-20261222-26 | FIX | data-correctness / nan-return-counted-as-a-win |
| 2027-01-02 | AF-20261222-43 | FIX | performance / serial-bulk-fetch-and-history-rewrites |
| 2027-01-02 | AF-20261225-04 | FIX | data-sources / mf-stock-holdings-hides-refusals |
| 2027-01-02 | AF-20261228-24 | FIX | identity / new-listings-without-vendor-codes |
| 2027-01-02 | AF-20261231-01 | FIX | jobs / schedule-and-run-rule-typed-many-times |
| 2027-01-02 | AF-20261231-12 | FIX | data-correctness / option-features-run-before-their-data |
| 2027-01-02 | AF-20261231-13 | FIX | data-correctness / news-count-one-run-behind |
| 2027-01-02 | AF-20261231-06 | FIX | screeners / membership-step-copied-four-times |
| 2027-01-02 | AF-20261231-14 | FIX | data-correctness / left-stocks-never-removed-from-lists |
| 2027-01-02 | AF-20261231-15 | FIX | data-correctness / retired-lists-still-counted-as-bullish |
| 2027-01-03 | AF-20261224-99 | INVESTIGATE | ops / windows-kernel-pool-growth |
| 2027-01-04 | AF-20261202-02 | EVIDENCE | measurement / forward-test-low-data |
| 2027-01-04 | AF-20261203-01 | EVIDENCE | measurement / combo-reversal-forward-arm |

## Open items by what blocks them

### Needs a user decision (13)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260930-26 | 2026-09-30 | INVESTIGATE | host-memory | Decided 2027-01-01, calendar-blocked: measure again once the finished chats are closed. The owner agreed to unload the local model when idle; it already does (loads on request for four nightly jobs, unloads after 60 idl… | 2027-01-09 |
| AF-20261017-11 | 2026-10-17 | INVESTIGATE | disaster-recovery / correlated-storage-risk | Owner decided 2027-01-01: an encrypted copy on an external USB drive once a week, the last two kept, a restore tested every three months. Rejected: a cloud account. Needs the user: the drive is not there yet. Recheck: 2… | 2027-01-15 |
| AF-20261103-05 | 2026-11-03 | FIX | security / network-exposure | Owner decided 2027-01-01 which devices need access. The change is small and goes live with the next approved restart, which still needs the user's yes. Details stay out of this public file. Recheck: 2027-01-09. Earlier:… | 2027-01-09 |
| AF-20261222-83 | 2026-12-22 | FIX | platform-availability / no-alert-from-outside | Owner decided 2027-01-01: yes. Waits for the owner to create the two free checks, so it still needs a user step. Recheck: 2027-01-11. Earlier: 2026-12-28 (Claude): still waiting for the owner: neither URL is in `.env`.… | 2027-01-11 |
| AF-20261228-04 | 2026-12-28 | EVIDENCE | data-integrity / two-series-in-one-flow-column | 2027-01-02 (Claude): open, EVIDENCE; the history is loaded, the owner reversed the 2027-01-01 decision once a source for NSE's figure was found. `scripts/repair/load_nse_flow_history.py` put NSE's provisional figure, wi… | 2027-01-15 |
| AF-20261230-27 | 2026-12-30 | EVIDENCE | measurement / replacement-model-against-todays-score | Open, calendar-blocked; no decision is waiting (2027-01-01, Claude: the owner agreed on 2026-12-31 to follow the model on paper). One look when 150 sessions from 2026-12-31 can be graded. Recheck: 2027-08-20. Study: "Re… | 2027-08-20 |
| AF-20261231-14 | 2026-12-31 | FIX | data-correctness / left-stocks-never-removed-from-lists | Owner decided 2027-01-01: yes, as proposed. Work for the clean-up of 2027-01-02: backup, before and after of the list counts and confluence scores, then the fix. Still needs a user decision: the deletion and the change… | 2027-01-02 |
| AF-20270101-05 | 2027-01-01 | DECIDE | scoring-input / checklist-points-not-earned-on-evidence | needs a user decision. Recheck: 2027-03-31. Correcting it changes live scores, which needs a registered test first, and the dated filings held lack 7 of the 9 inputs for one. The owner chose to rename it (AF-20270101-03… | 2027-03-31 |
| AF-20270102-03 | 2027-01-02 | INVESTIGATE | data-coverage / filed-actions-feed-nearly-empty | 2027-01-02 (Claude): open, needs a user decision: retire this feed or keep it. Evidence: `corporate_actions` already gets the same events from NSE's own list every day (source `NSE_BULK`), and NSE's files hold every spl… | 2027-01-09 |
| AF-20270102-14 | 2027-01-02 | FIX | data-correctness / another-companys-quote | Open, needs a user decision: clear the quote and its copies for these rows (backup first). Recheck: 2027-01-09 | 2027-01-09 |
| AF-20270102-16 | 2027-01-02 | INVESTIGATE | scoring / results-date-cut-never-fires | Open, needs a user decision: test the cut on past signals with NSE's board-meeting notices (from 2011) and then connect it, or remove it. It changes live scores while forward tests run. Recheck: 2027-01-31 | 2027-01-31 |
| AF-20270102-17 | 2027-01-02 | INVESTIGATE | scoring / pattern-multiplier-is-a-constant | Open, needs a user decision: compare each pattern with the average rate of all stocks on the same days instead of with 45%, tested on stored signals first, or remove the step. Recheck: 2027-01-31 | 2027-01-31 |
| AF-20270102-31 | 2027-01-02 | EVIDENCE | scoring / screener-categories-from-a-wrong-name-and-ne… | Open, needs a user decision, calendar-blocked: clean-up of 2027-01-09. Recheck: 2027-01-09. Before (1), count the Buys the two new red flags would remove. | 2027-01-09 |

### Deploy-pending (restart / migration needed) (18)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20261107-06 | 2026-11-07 | INVESTIGATE | ml / native-exit-crash | Rechecked 2026-12-27: `ml-ensemble-train` succeeded again (73 min, peak 15,174 MB) with no abnormal exit; not shown whether any signals were left to score after training. Recheck: 2027-01-04. Earlier: Rechecked 2026-12-… | 2027-01-04 |
| AF-20261115-01 | 2026-11-15 | EVIDENCE | data-coverage / forward-earnings-calendar-thin | 2027-01-02 (Claude): open, EVIDENCE, calendar-blocked as before. NSE's board-meeting notices back to 2011 were downloaded and checked, but not stored: the measurement here compares projected dates with filings from this… | 2027-02-20 |
| AF-20261117-14 | 2026-11-17 | EVIDENCE | product / event-inside-hold | Open — EVIDENCE (penalty), calendar-blocked; the tags are live. Measurement run 2026-11-20 16:26 IST (`plan_rule_measure.py --rule events`, h5, since 2026-09-01, 9,240 Buy calls, paired within date): ex-date in window,… | 2027-01-20 |
| AF-20261120-06 | 2026-11-20 | FIX | keys / screener-appearances-pk-without-source | 2026-12-26 (Claude, overdue pass): EVIDENCE: identity capture is live; the source-aware consumers wait for the paired replay. no new check was run; nothing is deploy-pending here any more. Recheck: 2027-01-23. Earlier:… | 2027-01-23 |
| AF-20261203-01 | 2026-12-03 | EVIDENCE | measurement / combo-reversal-forward-arm | Calendar-blocked. Rules frozen in `docs/audits/2026-12-03-combo-reversal-shadow-preregistration.md` and hashed into `app_settings['combo_reversal_shadow_protocol']` on its first `--persist` run; weekly cohorts from 2026… | 2027-01-04 |
| AF-20261204-07 | 2026-12-04 | EVIDENCE | macro-feature / eco-calendar-today-only | 2026-12-30 (Claude): one normal run of the fetcher stored 19 India and 130 US events up to 2027-01-29. The scheduled run of 19:46 IST then kept them by itself (18 India and 111 US events after 30 December), so the calen… | 2027-01-05 |
| AF-20261209-14 | 2026-12-09 | FIX | measurement / live-screener-holdout-not-date-grouped | Rechecked 2026-12-23: merged and on the production host; calendar-blocked. Friday 2026-12-25 is an NSE holiday, when this chain is skipped, so the first Friday run is 2027-01-01. Recheck: 2027-01-02. Earlier: DEPLOY-PEN… | 2027-01-02 |
| AF-20261222-26 | 2026-12-22 | FIX | data-correctness / nan-return-counted-as-a-win | Rechecked 2026-12-26: calendar-blocked. No live screener backtest has been stored since the fix; the newest is from 2026-12-17 23:07 IST (the 2026-12-20 date below belongs to a different backtest), and all 37 stored tha… | 2027-01-02 |
| AF-20261223-33 | 2026-12-23 | FIX | frontend / split-shown-as-gap-down | Open, calendar-blocked. Read on production 2027-01-01 01:29 to 01:41 IST: no split or bonus ex-date since the fix (SBCL on 24 December was fetched at 09:10, before it). Next known: STYLAMIND, 2027-01-08. The live-screen… | 2027-01-08 |
| AF-20261224-80 | 2026-12-24 | FIX | agents / morning-alpha-credits-passing-mentions | 2026-12-30: the Vedanta fix works in the list of 30 December, but BSE was credited with "BSE : Tender Offer (Buyback) of Equity Shares of Kama Holdings Limited", where BSE is only the exchange. Fixed in the list: the le… | 2027-01-05 |
| AF-20261229-12 | 2026-12-29 | FIX | data-correctness / fields-used-against-their-meaning | 2027-01-01 (Claude): one more fund-holding stock. GUJTHEM read three times its real fund holding in 42 stored rows; blanked with the owner's yes at 01:25 IST and read back (`repair_mf_holdings_tripled.py`). The expiry c… | 2027-01-26 |
| AF-20261230-33 | 2026-12-30 | FIX | ml / tuned-settings-not-in-the-saved-model | Open, DEPLOY-PENDING (needs a restart of `bharat-server`). The owner left the choice to Claude on 2026-12-31. The weekly job no longer tunes, so `test_auc` describes the saved model. Passing the tuned settings on was re… | 2027-01-04 |
| AF-20261230-35 | 2026-12-30 | FIX | jobs / exit-policy-trained-unread | Open, DEPLOY-PENDING (needs a restart of `bharat-server`). Step, registry entry and model-age check removed with the owner's yes (2026-12-31); its old heartbeat is ignored, so it does not read as stale. The file stays f… | 2027-01-04 |
| AF-20261230-40 | 2026-12-30 | FIX | page-correctness / stored-close-shown-as-live-price | 2026-12-30 (Claude): fixed in code, DEPLOY-PENDING: merge, update the production folder, web release. The page asks `getLiveStockQuote` every 30 seconds and shows its own change; without a quote the stored price is labe… | 2027-01-05 |
| AF-20261231-06 | 2026-12-31 | FIX | screeners / membership-step-copied-four-times | Open, calendar-blocked; the restart is done (2027-01-01 01:17 IST, new code in the running version). All four syncs last ran on 31 December, before it. Close after the evening syncs of 2027-01-01 show entries and exits… | 2027-01-02 |
| AF-20270101-03 | 2027-01-01 | FIX | product / second-answer-beside-the-ranking | Live since 2027-01-01 15:36 IST (`bharat-server`) and 15:37 (pages), names and single rating read back; calendar-blocked until the next strategist run shows no Telegram message. `chatbot` is stopped by the owner's choic… | 2027-01-08 |
| AF-20270101-04 | 2027-01-01 | FIX | grading / benchmark-read-under-a-symbol-we-do-not-hold | DEPLOY-PENDING. Recheck: 2027-01-08. Python, so it applies on the first run after the live folder is updated (a merge alone does not do that). Check that the next `agent_audit_reports` rows have a non-zero `nifty_return… | 2027-01-08 |
| AF-20270102-30 | 2027-01-02 | FIX | scoring / screener-lists-without-or-with-a-wrong-direc… | Open, DEPLOY-PENDING: merge and a `bharat-server` restart need the owner's yes. Recheck: 2027-01-04. Stored data is corrected and live since 2027-01-02: 13 names in both label tables, 42 labels changed, 150 locks in `sc… | 2027-01-04 |

### Calendar-blocked (waiting on elapsed time) (82)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-18 | 2026-09-27 | EVIDENCE | ml-model | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; owner approved the comparison, now measured. The per-horizon fit is not better than the pooled one at 5 and 15 days and has no ranking ability at any horizon (figures in… | 2027-02-26 |
| AF-20260927-19 | 2026-09-27 | EVIDENCE | measurement | 2026-12-26 (Claude, overdue pass): calendar-blocked. 30 SIDEWAYS and 16 BEAR sessions exist since 2026-08-10; the row needs about 300. Recheck: 2027-12-31. Earlier: OPEN — calendar-blocked, and correctly so. Re-check on… | 2027-12-31 |
| AF-20260930-14 | 2026-09-30 | FIX | data-freshness | 2026-12-21 read: not converging any more. Of 2,575 ACTIVE names, 257 have no daily row (273 on 12-12), 426 are older than 30 days (402), 1,225 older than 14 days (1,132), oldest 11-17. The 12-18 slice of 110 names was l… | 2027-01-08 |
| AF-20261001-48 | 2026-10-01 | EVIDENCE | measurement | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; owner approved the comparison, now measured. `calibration_shadow` graded against the live column on 56,090 decisive outcomes that came after the frozen prediction: 1 day,… | 2027-02-26 |
| AF-20261007-05 | 2026-10-07 | EVIDENCE | measurement | 2026-12-26 (Claude, overdue pass): calendar-blocked. The frozen forward test (`forward_test_report`, hash 13210b4e2c3ae688) still runs nightly, last 2026-12-25; its 100-session point is unchanged at about late February… | 2027-03-01 |
| AF-20261008-05 | 2026-10-08 | EVIDENCE | scoring-information | Open - calendar-blocked until 2027-02-26 (the redefinition needs the same forward-test arbiter as AF-20261007-05); the misleading presentation is fixed now. The 'most accurate tier' wording on the Top Picks filter and t… | 2027-02-26 |
| AF-20261008-16 | 2026-10-08 | EVIDENCE | ranker-overlays | 2026-11-03 re-check: `CONTEXT.md` now states what the blend and the refusal do today (verified on the 2026-11-02 run). Unchanged otherwise; the unblock date stands. Earlier state: Open - EVIDENCE + calendar-blocked unti… | 2027-02-26 |
| AF-20261008-17 | 2026-10-08 | EVIDENCE | probability-honesty | Shadow refit started 2026-10-29 (user decision): `ml_calibration.shadow_recalibrate_per_horizon` fits one isotonic calibrator per horizon (same WIN vs LOSS/STOP_LOSS target, technical source, 0.5 excluded, same point-in… | 2027-02-26 |
| AF-20261008-22 | 2026-10-08 | EVIDENCE | ml-macro-features | Run 2026-11-28, calendar-blocked (LOW-DATA). Rule fixed first (`docs/audits/2026-11-28-overdue-measurements-preregistration.md`); script and output in `research/out/macro-ablation-20261128/`. 191,207 h5 rows, 99 labelle… | 2027-02-01 |
| AF-20261008-25 | 2026-10-08 | EVIDENCE | unmeasured-veto | Open - EVIDENCE + calendar-blocked until 2027-02-26. Correction 2026-10-30: date-only `screener_membership_snapshot` cannot establish a point-in-time set when same-day runs union; see AF-20261030-10. The veto flag is no… | 2027-02-26 |
| AF-20261008-27 | 2026-10-08 | EVIDENCE | over-engineering | Update 2026-10-29: the phased redesign is written up in `docs/redesign-plan-2026-10-29.md` (point-in-time master, one research harness, portfolio construction replacing the blend, data-surface cut, orchestration), with… | 2027-01-22 |
| AF-20261008-30 | 2026-10-09 | DEPENDS | accuracy-honesty-program | 2026-12-28 (Claude): calendar-blocked; owner approved postponing the simplification steps until the forward test reports. Recheck: 2027-02-27. Earlier: 2026-12-26 (Claude, overdue pass): needed a user decision on each F… | 2027-02-27 |
| AF-20261008-39 | 2026-10-10 | EVIDENCE | macro-series | 2027-01-02 (Claude): open, EVIDENCE, depends on AF-20261008-22. The BRENT and USDINR half is done: the nightly fetch never calculated `ret_5d`; it does now, and 131 of 136 rows each are filled (the first five have no ea… | 2027-02-01 |
| AF-20261008-42 | 2026-10-11 | EVIDENCE | preregistered-shadow-arm | Open - EVIDENCE + calendar-blocked until 2027-06-30. Pre-registered 2026-10-11 before any Q2 value was parsed: weekly cohorts of consolidated reporters (ADT >= Rs10cr), first-reported PAT growth YoY from the filing's ow… | 2027-06-30 |
| AF-20261013-07 | 2026-10-13 | EVIDENCE | model-calibration / no-edge | Open; no threshold, weight or score was changed. The existing zero-dispersion guard dynamically excludes the engine. Correct work is a coordinated horizon-specific label/calibration contract and forward-measured retrain… | 2027-02-26 |
| AF-20261019-02 | 2026-10-19 | INVESTIGATE | data-coverage / unconsumed-data | 2026-12-28 (Claude): calendar-blocked, no decision is waiting (it was filed as one by mistake). The owner decided on 2026-11-18; first verdict about April 2027. Recheck: 2027-04-15. Earlier: 2026-12-26 (Claude, overdue… | 2027-04-15 |
| AF-20261024-04 | 2026-10-24 | EVIDENCE | unconsumed-data / alpha-research | 2026-12-26 (Claude, overdue pass): calendar-blocked. The nightly run this row waited to see has happened: `earnings_revision_shadow` was generated 2026-12-25 and covers 9,133 symbol-period metrics; the archive holds 25,… | 2027-03-31 |
| AF-20261026-45 | 2026-10-26 | EVIDENCE | data-honesty / label-economics | 2026-12-26 (Claude, overdue pass): calendar-blocked. 41 of the 100 sessions after 2026-10-26 have passed (8 of 20 separate 5-session windows). Recheck: 2027-03-26. Study: "What each Buy and Sell label earns". Earlier: O… | 2027-03-26 |
| AF-20261027-06 | 2026-10-27 | EVIDENCE | earnings-season / forward-test | Open - calendar-blocked. Rule frozen in `PROTOCOL['price_lead']` (ep-v2): cohorts whose first reaction is on or after 2026-10-28, one-sided t >= 1.65 over at least 10 results-weeks. Graded nightly in `earnings_preview_b… | 2027-02-20 |
| AF-20261026-73 | 2026-10-27 | EVIDENCE | trading / forward-proof | Open - calendar-blocked until >= 60 forward sessions (earliest ~2027-01-22). Built: `paper_book.py` - a frozen 10-name selective low-turnover long book on the published ranking and on reblend_no_ml, 16 bps/side, graded… | 2027-01-22 |
| AF-20261030-05 | 2026-10-30 | EVIDENCE | scoring / risk-veto-direction | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; owner approved waiting. The Sell-label rule stays as it is until the forward test ends (100 dates or 2027-06-30). Recheck: 2027-02-26. Earlier: 2026-12-21 pre-registered… | 2027-02-26 |
| AF-20261103-12 | 2026-11-03 | INVESTIGATE | model-promotion / hmm-swap-steps-labels | 2026-12-29 (Claude): calendar-blocked: the owner decided to keep the regime model frozen until the forward test ends (100 dates or 2027-06-30). Asked and answered on 2026-12-29 in the session "Open sessions and dependen… | 2027-02-26 |
| AF-20261103-17 | 2026-11-03 | EVIDENCE | scoring-input / cross-date-regime-pick | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; no decision is waiting (it was filed as one by mistake). Final read at 100 sessions. Recheck: 2027-02-01. Earlier: 2026-12-27 (Claude, owner approved a test only): LOW-DA… | 2027-02-01 |
| AF-20261103-07 | 2026-11-03 | EVIDENCE | scoring / regime-step-in-labels | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; owner approved waiting. The regime weights stay as they are until the forward test ends (100 dates or 2027-06-30). Recheck: 2027-02-26. Earlier: 2026-12-21 pre-registered… | 2027-02-26 |
| AF-20261103-08 | 2026-11-03 | EVIDENCE | measurement / flat-grading-cost | 2026-12-26 (Claude, overdue pass): calendar-blocked. 51 sessions since costs began on 2026-10-12, about 10 of the 20 separate 5-session windows needed. Recheck: 2027-03-10. Earlier: Measured 2026-11-03, open as EVIDENCE… | 2027-03-10 |
| AF-20261111-02 | 2026-11-11 | EVIDENCE | preregistered-shadow-arm / sizing | Open - calendar-blocked until 60 forward sessions from 2026-11-12 (earliest ~2027-02-09). Re-check `app_settings['sizing_shadow_report']`; never change PROTOCOL in place (exit 2 = drift, start a version 2). Nothing touc… | 2027-02-09 |
| AF-20261117-16 | 2026-11-17 | EVIDENCE | product / exit-downgrade-events | Run 2026-11-28, calendar-blocked (LOW-DATA). `plan_rule_measure.py --rule downgrade`: 10,516 Buy calls since 09-01, 4,895 downgraded inside the window (4,878 to Hold, 17 to Sell); exit minus hold +0.05% a trade, t 0.08,… | 2027-02-15 |
| AF-20261118-03 | 2026-11-18 | EVIDENCE | scoring / uniform-signal-quality-multiplier | Measured 2026-12-03 (T1, `docs/audits/2026-12-03-unblocked-measurements-preregistration.md` with its amendment; output `research/out/unblocked-20261203/``rest.txt`); open, EVIDENCE, calendar-blocked. Recheck: 2027-01-15… | 2027-01-15 |
| AF-20261119-08 | 2026-11-19 | EVIDENCE | learning-loop / follow-up-arms | 2026-12-26 (Claude, overdue pass): calendar-blocked. 24 of the 100 sessions after 2026-11-19 have passed. Recheck: 2027-04-21. Study: "Three rules learned from past calls". Earlier: Open — calendar-blocked (EVIDENCE). S… | 2027-04-21 |
| AF-20261126-15 | 2026-11-26 | EVIDENCE | measurement / forward-shadow-arm-gap-up-delay | Rechecked 2026-12-23: calendar-blocked. 14 of 150 days graded, mean D -0.031, t -0.10, LOW-DATA. Recheck: 2027-03-31. Study: "Waiting before buying a share that gaps up". Earlier: Open: calendar-blocked (updated 2026-11… | 2027-03-31 |
| AF-20261202-02 | 2026-12-02 | EVIDENCE | measurement / forward-test-low-data | Calendar-blocked. At about one graded date per session the 5-day horizon needs about 100 graded dates, so roughly 69 more sessions: about mid-March 2027 (estimate, from session counts, not computed with the holiday cale… | 2027-01-04 |
| AF-20261203-10 | 2026-12-03 | EVIDENCE | data-collection / no-continuous-session-orderbook | Built 2026-12-03: `nse_orderbook_depth_fetcher.py` (NSE quote service, five levels each side; MoneyControl's depth route is BSE only), table `nse_orderbook_depth` (migration applied to production), three sweeps a day at… | 2027-03-01 |
| AF-20261208-12 | 2026-12-08 | INVESTIGATE | datasource-qualification / mac-capture-is-not-windows-… | 2026-12-26 (Claude, overdue pass): INVESTIGATE, depends on AF-20261208-10. no new check was run; the seven earnings-date ids and the feature_store recomputation are still open. Recheck: 2027-01-16. Earlier: 2026-12-12 r… | 2027-01-16 |
| AF-20261210-06 | 2026-12-10 | EVIDENCE | temporal / signal-lifecycle-factor-expiry | 2026-12-28 (Claude): EVIDENCE, no decision is waiting (it was filed as one by mistake). The session shadow is collecting; compare it with the live rule once it has enough sessions. Recheck: 2027-01-30. Earlier: 2026-12-… | 2027-01-30 |
| AF-20261210-16 | 2026-12-10 | EVIDENCE | measurement / low-data-backlog-and-stale-usable-rows | Open, calendar-blocked: 61 columns still LOW-DATA, clearing h5 at 100 dates in about 24-38 sessions. 2026-12-11 07:48 IST the re-grade ran and was persisted (`factor_edge.py --table technical_signals --entry open --hori… | 2027-01-18 |
| AF-20261211-04 | 2026-12-11 | EVIDENCE | measurement / preopen-rows-in-gate-history | Open, calendar-blocked. Read on production 2027-01-01 01:29 to 01:41 IST: 14 of about 20 pre-open sessions graded. Grades are stored per stock and day, not per cycle, so the comparison needs the pre-open rows of `intrad… | 2027-01-12 |
| AF-20261211-06 | 2026-12-11 | FIX | data-freshness / unscheduled-candidate-source | Open, calendar-blocked until the first scheduled run (2027-01-22 01:00 IST). DEPLOYED 2026-12-12 16:21 IST (commit b878d65a; `bharat-server` restarted with 0 active jobs across 76 queues; BullMQ scheduler read back afte… | 2027-01-23 |
| AF-20261213-05 | 2026-12-13 | EVIDENCE | measurement / alpha-term-constant-and-benchmark-offset | 2026-12-28 (Claude): EVIDENCE, calendar-blocked; owner approved the replay, now run. Pre-registered in `research/out/screener-alpha-20261228/`. LOW-DATA: 4 independent score dates against the 20 it asks for. Computing a… | 2027-03-31 |
| AF-20261217-12 | 2026-12-17 | EVIDENCE | measurement / closed-at-high-forward-arm | Calendar-blocked (futility look ~Dec 2027, verdict ~early 2031). Rules frozen in `docs/audits/2026-12-17-closed-at-high-shadow-preregistration.md`, hashed into `app_settings['closed_at_high_shadow_protocol']` on the fir… | 2027-01-04 |
| AF-20261220-03 | 2026-12-20 | INVESTIGATE | data-coverage / core-universe-gaps | 2026-12-29 (Claude): deployed; only the wait is left. The merged script is in the production folder and is read fresh, but it runs in the Saturday `nse-sync`, not nightly as written below; its last run was 2026-12-26, b… | 2027-01-05 |
| AF-20261220-05 | 2026-12-20 | FIX | performance / core-universe-collection-cut | Open. Read on production 2027-01-01 01:29 to 01:41 IST, median before (1 to 7 December) and on 28 to 31 December: `marketsmojo_technical` 1,006 to 208 s, `extra_endpoints` 727 to 522 s, `analyst_estimates` 220 to 151 s,… | 2027-01-02 |
| AF-20261220-19 | 2026-12-20 | EVIDENCE | measurement / bonus-caution-forward-test | Open, calendar-blocked: forward test frozen in `docs/audits/2026-12-20-bonus-caution-forward-preregistration.md`; counts announcements from 2026-12-21, one verdict at 100 graded or 2028-12-31. No recommendation changes… | 2027-06-30 |
| AF-20261221-02 | 2026-12-21 | EVIDENCE | measurement / turn-of-month-shadow | Open, calendar-blocked: the owner approved the forward shadow on 2026-12-21 (`docs/audits/2026-12-21-turn-of-month-forward-preregistration.md`, `research/out/deep-history-20261221/tom_forward.py`, which reproduces the 2… | 2027-01-31 |
| AF-20261221-07 | 2026-12-21 | data | data + frontend / orderflow-confirmation | Read 2026-12-25: rows arrive. 50 stocks a day on 12-22, 12-23 and 12-24, from 09:16 or 09:17 to 15:31 IST; unclear share 1.4%, 1.5% and 1.1%; captured volume against the exchange's day, median 0.92, 0.93 and 0.95 (lowes… | 2027-03-22 |
| AF-20261222-41 | 2026-12-22 | FIX | memory / server-memory-limits-reach-only-the-launcher | 2026-12-28 (Claude): the memory readings are complete. One process served the whole market day of 2026-12-28 (09:10 to 17:54 IST): peak `heapUsed` 140 MB. The next one peaked at 353 MB by 22:10, through the evening jobs… | 2027-01-04 |
| AF-20261222-43 | 2026-12-22 | FIX | performance / serial-bulk-fetch-and-history-rewrites | 2026-12-25 03:35 IST: the other four were run by hand on the owner's word, all exit 0 and no refusal logged, but with little to ask: `mf_holdings` 0 (931 fresh), `financial_ratios` 6 of 6, `working_capital` 83 without d… | 2027-01-02 |
| AF-20261225-02 | 2026-12-25 | EVIDENCE | measurement / forward-paper-test-10-session-liquid-buys | Calendar-blocked. `liquid_hold_shadow.py` rules are frozen in `app_settings` (`liquid_hold_shadow_protocol`, 2026-12-25 03:04 IST); the nightly step and `liquid-hold-shadow-freshness` went live with the `bharat-server`… | 2027-01-18 |
| AF-20261225-04 | 2026-12-25 | FIX | data-sources / mf-stock-holdings-hides-refusals | 2026-12-29 (Claude): deployed; only the wait is left. The fix is in the production folder and is read fresh by its job. Calendar-blocked: next run 2027-01-02. Recheck: 2027-01-02. Earlier: Fixed: a refused page is an er… | 2027-01-02 |
| AF-20261225-10 | 2026-12-25 | FIX | jobs / holiday-ranking-does-not-wait-for-its-inputs | 2026-12-29 (Claude): deployed; only the wait is left. In the running `bharat-server` (started 2026-12-29 08:41 IST). Calendar-blocked on the next weekday holiday. Recheck: 2027-01-27. Earlier: Built 2026-12-25. The holi… | 2027-01-27 |
| AF-20261225-13 | 2026-12-25 | ACCEPT | security / lightgbm-crafted-model-file | Open, calendar-blocked: 4.7.0 is the newest release and no fixed one exists. Not reachable here today: we load only models we trained, and no code in `src/server`, `scripts`, `backend-python/app` or `bharat_alpha/src` a… | 2027-01-25 |
| AF-20261226-10 | 2026-12-26 | FIX | data-integrity / bars-scaled-for-dividends-and-one-mis… | Open, calendar-blocked. Recheck: 2027-01-12. 2026-12-28 (Claude): KMSUGAR done. NSE lists a demerger, ex-date 1 October 2026; its 1,430 earlier bars were multiplied by the recorded 0.8 with `repair_rescale_segment.py` (… | 2027-01-12 |
| AF-20261226-21 | 2026-12-26 | FIX | jobs / long-python-call-cut-at-five-minutes-and-run-ag… | 2026-12-29 (Claude): deployed; only the wait is left. In the running `bharat-server` (started 2026-12-29 08:41 IST). This job has no schedule: it runs only when someone starts it, and the queue holds no run since the fa… | 2027-01-09 |
| AF-20261226-22 | 2026-12-26 | FIX | monitoring / holiday-read-as-a-stale-job | 2026-12-29 (Claude): deployed; only the wait is left. In the running `bharat-server` (started 2026-12-29 08:41 IST). Calendar-blocked on the next weekday holiday. Recheck: 2027-01-27. Earlier: Fixed 2026-12-26: `getStal… | 2027-01-27 |
| AF-20261226-32 | 2026-12-26 | EVIDENCE | measurement / four-shadow-versions-of-the-score | 2026-12-26 (Claude): EVIDENCE, calendar-blocked. LOW-DATA: 25 to 27 graded sessions, about 5 independent windows, and the four ideas came from the same period, so these readings are not a test. Only sessions after 2026-… | 2027-01-23 |
| AF-20261227-23 | 2026-12-27 | EVIDENCE | measurement / retired-on-wrong-data | 2027-01-02 (Claude): checked, no verdict yet, EVIDENCE. `cs_ranker` has 99 graded sessions (2026-08-03 to 2026-12-24) and the rule needs 100, so it was not run; the 100th, 2026-12-28, can be graded after the close of 20… | 2027-01-05 |
| AF-20261228-24 | 2026-12-28 | FIX | identity / new-listings-without-vendor-codes | OPEN, calendar-blocked (first scheduled run is Saturday 2027-01-02). Recheck: 2027-01-02. Live 2026-12-29: merged as PR 277, `bharat-server` restarted 08:41 IST, lookup run once on production: 161 codes saved (Tickertap… | 2027-01-02 |
| AF-20261229-18 | 2026-12-29 | EVIDENCE | measurement / ipo-lock-in-and-combination | Open, calendar-blocked: frozen verdicts H1, H2, H3 PASS, H4 FAIL. Judgement after further checks: H2 is solid as an avoid rule (-2.26% in 8 sessions, t -4.65, absent in listings from before the rule existed); H1 has fad… | 2028-07-31 |
| AF-20261230-24 | 2026-12-30 | EVIDENCE | measurement / combined-avoid-filter-on-published-buys | Open, calendar-blocked until 2028-01-31 (200 qualifying sessions from 2026-12-31; early stop at 100, about 2027-06-30). History run once: LOW-DATA, as fixed in advance (72 sessions, 14.4 independent periods, and every r… | 2027-06-30 |
| AF-20261230-32 | 2026-12-30 | FIX | measurement / screener-combination-grade-not-what-the-… | Open, calendar-blocked: live since 2026-12-30 17:25 IST. Graded on the active filters only, one line per button. Test `test_a_combination_is_graded_on_what_its_button_returns` fails on the old code (100% against 50% in… | 2027-01-05 |
| AF-20261231-01 | 2026-12-31 | FIX | jobs / schedule-and-run-rule-typed-many-times | Open, calendar-blocked on the trading-day proof below. PR 323 merged as 9bd5aa43; `bharat-server` restarted 16:50 IST 2026-12-31. Read back: all 79 live schedules identical before and after, and the first five jobs to f… | 2027-01-02 |
| AF-20261231-03 | 2026-12-31 | EVIDENCE | recommendations / shortlist-of-ten | Open for its forward test only (calendar-blocked). Live 2026-12-31, restart 17:53 and website release 17:54 IST. First night read back at 22:52 IST: `unified-ranker` succeeded 22:34 and `recommendations-digest` 22:40 IS… | 2027-01-04 |
| AF-20261231-12 | 2026-12-31 | FIX | data-correctness / option-features-run-before-their-da… | Open, calendar-blocked until 2027-01-02 (the first evening run on the new order). 2027-01-01, live and repaired: `bharat-server` restarted 13:12:39 IST on `dd4985aa`; the repair below was applied at 13:18 after a backup… | 2027-01-02 |
| AF-20261231-13 | 2026-12-31 | FIX | data-correctness / news-count-one-run-behind | Open, calendar-blocked until 2027-01-02 (the first evening run on the new order; `bharat-server` restarted 2027-01-01 13:12:39 IST on `dd4985aa`). 2027-01-01 (Claude), owner said yes to building it: the link step now ru… | 2027-01-02 |
| AF-20261231-15 | 2026-12-31 | FIX | data-correctness / retired-lists-still-counted-as-bull… | Open, calendar-blocked until 2027-01-02 (one evening of list syncs and scoring). 2027-01-01 (Claude, approved by the owner): the rows are repaired in production. After a backup of the five tables (`backups/af-20261231-1… | 2027-01-02 |
| AF-20270101-08 | 2027-01-01 | DECIDE | product / live-closing-alerts-for-the-ten | Decided by the owner, not built. Calendar-blocked: its own chat on 2027-01-02/03, after the Saturday clean-up; watched live on 2027-01-04. Checks to show failing first: one message per stock and level, none on a single… | 2027-01-04 |
| AF-20270101-09 | 2027-01-01 | FIX | data-sources / vendor-page-behind-a-bot-check | Open, calendar-blocked: clean-up of 2027-01-09. Recheck: 2027-01-09. Recommended: show our own figures where we hold them (ratios, shareholding, returns, pivots, sales and profit growth) and drop the rest with the call.… | 2027-01-09 |
| AF-20270101-10 | 2027-01-01 | FIX | data-correctness / vendor-negative-volume | Calendar-blocked to 2027-01-04 (Claude): live, waiting for the first session with the fix. Merged as e05b3884 (PR 345), in the live folder 2027-01-01 17:37 IST, no restart needed. Read-back 2027-01-01 20:24 IST: `intrad… | 2027-01-04 |
| AF-20270102-01 | 2027-01-02 | FIX | ops / one-slow-vendor-spell-fails-ml-daily-ops | Open, calendar-blocked: merged (PR 350) and in the live folder since 2027-01-02 00:33 IST; the next run is Monday evening. Tries are now 60 s long and spread over about four minutes. The missed fetch was run again at 00… | 2027-01-04 |
| AF-20270102-02 | 2027-01-02 | FIX | monitoring / switched-off-chatbot-reported-late | Open, calendar-blocked: merged (PR 350), `bharat-server` restarted 2027-01-02 00:33 IST; waits for the first digest sent with it (08:15 IST). The digest now says "switched off" on its own line. Only the pm2 state `stopp… | 2027-01-04 |
| AF-20270102-06 | 2027-01-02 | FIX | data-correctness / full-lists-served-empty-recorded-as… | Open, calendar-blocked: merged as PR 354 and live since 2027-01-02 03:03 IST (`getLiveVersion` reports `bharat-server` on ba738679; no job was active). The first live proof is the sync of Monday 2027-01-04, 18:20 IST; c… | 2027-01-05 |
| AF-20270102-07 | 2027-01-02 | INVESTIGATE | data-coverage / memberships-missing-from-history-log | Open, calendar-blocked: clean-up of 2027-01-09. Decide whether the streak should use these dates at all. Recheck: 2027-01-09 | 2027-01-09 |
| AF-20270102-09 | 2027-01-02 | FIX | data-correctness / frozen-vendor-quotes-stored-as-today | Open, calendar-blocked: merged as PR 358 and live since 2027-01-02 04:22 IST (`getLiveVersion`: 7969dfe8). `vendor_check.py` refuses a quote older than the stock's last exchange session, a price not above zero or a nega… | 2027-01-05 |
| AF-20270102-22 | 2027-01-02 | FIX | identity / renamed-stock-missing-from-fixed-lists | Open, calendar-blocked: clean-up of 2027-01-09. Recheck: 2027-01-09. Stored row repaired 2027-01-02 with the owner's yes: `tlid` 52914 and `tlname` tci-express-ltd copied from TCIEXP to TCIEXG after Trendlyne's page for… | 2027-01-09 |
| AF-20270102-10 | 2027-01-02 | EVIDENCE | measurement / slow-list-against-index-fund | Open, calendar-blocked until the pause on studies ends on 2027-01-31. Recheck: 2027-02-01. Study: "Slow list against a momentum index fund, after tax". Next action: agree the design with the owner, register the rules, t… | 2027-02-01 |
| AF-20270102-11 | 2027-01-02 | EVIDENCE | measurement / results-fall-forward-test | Open, calendar-blocked: 0 event-weeks on 2027-01-01; early stop at 30, verdict at 80 (about 2029-08). Recheck: 2027-12-31. Study: "Shares that fall 3% or more on results". Read `app_settings` key `news_leads_shadow`; ru… | 2027-12-31 |
| AF-20270102-12 | 2027-01-02 | EVIDENCE | measurement / nifty-after-funds-buy-futures | Open, calendar-blocked: 0 windows on 2027-01-01; early stop at 100 weekly windows (about 2029-01), verdict at 250 (about 2032-01). Recheck: 2029-01-15. Study: "Nifty after domestic institutions buy index futures". Same… | 2029-01-15 |
| AF-20270102-15 | 2027-01-02 | FIX | data-coverage / missing-price-weeks | Open, calendar-blocked: clean-up of 2027-01-09. Recheck: 2027-01-09 | 2027-01-09 |
| AF-20270102-21 | 2027-01-02 | FIX | data-correctness / vendor-days-stored-under-the-wrong-… | Open, calendar-blocked: clean-up of 2027-01-09. Blank the option rows of both days after a backup (owner's yes), and decide whether the seven quote days are worth re-dating. Recheck: 2027-01-09 | 2027-01-09 |
| AF-20270102-24 | 2027-01-02 | EVIDENCE | scoring-input / bearish-patterns-stored-as-no-pattern | Open, calendar-blocked: it changes the live list, and the forward test (AF-20261202-02) and the Shortlist test (AF-20261231-03) are running. Recheck: 2027-03-01. Next: decide with AF-20270102-17, both move the same scor… | 2027-03-01 |
| AF-20270102-25 | 2027-01-02 | EVIDENCE | ml-training / inputs-that-started-late | Open, calendar-blocked: clean-up of 2027-01-16. Recheck: 2027-01-16. Next: train once with and once without the late inputs on the same dates and compare rank IC per date; then leave out inputs that are not filled throu… | 2027-01-16 |
| AF-20270102-26 | 2027-01-02 | FIX | data-correctness / fund-flows-blank-on-newest-day | Open, calendar-blocked: clean-up of 2027-01-09. Recheck: 2027-01-09. Next: join each day to the last flow row before it, with a test shown failing first on a day without its own row. | 2027-01-09 |
| AF-20270102-27 | 2027-01-02 | EVIDENCE | recommendations / screener-count-sets-target-and-holdi… | Open, calendar-blocked: it changes the live list, and the forward test (AF-20261202-02) and the Shortlist test (AF-20261231-03) are running. Recheck: 2027-03-01. Next: count the plans that change when the screener part… | 2027-03-01 |

### Depends on another row (7)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20261113-29 | 2026-11-13 | EVIDENCE | sources / trendlyne-replacement-plan | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the replacement plan stands and no Trendlyne input was swapped. Recheck: 2027-01-23. Earlier: Update 2026-11-19 (owner asked for alternate vendors after… | 2027-01-23 |
| AF-20261208-06 | 2026-12-08 | FIX | writes / keyed-update-deadlock-with-compression-policy | Open. Read on production 2027-01-01 01:29 to 01:41 IST: no deadlock with compression since 8 December, and `ohlcv_quality` finished on every night with a log (18, 21 to 25, 28 to 31 December). The retry has never been n… | 2027-01-23 |
| AF-20261208-10 | 2026-12-08 | INVESTIGATE | semantic-layer / windows-target-and-consumer-qualifica… | 2026-12-26 (Claude, overdue pass): INVESTIGATE; depends on a retrain artifact to replay. no new check was run; the artifact replay and point-in-time certification are still open. Recheck: 2027-01-16. Earlier: 2026-12-11… | 2027-01-16 |
| AF-20261223-42 | 2026-12-23 | EVIDENCE | data-integrity / next-session-price-on-prior-row | 2026-12-28 (Claude): EVIDENCE, no decision is waiting (it was filed as one by mistake). The model named below as live was replaced on 2026-12-27: the weekly retrain promoted ensemble 456 and exit policy 455, both traine… | 2027-01-26 |
| AF-20261230-34 | 2026-12-30 | EVIDENCE | ml / win-probability-is-a-rank | Open, depends on AF-20261227-25. Not shown to change the mute decision. Next step when that test ends: store the raw output and refit the slope on it. Recheck: 2027-06-30. | 2027-06-30 |
| AF-20261231-09 | 2026-12-31 | FIX | backend / endpoints-with-no-page | Depends on AF-20261231-08: delete them with their tests once the owner has kept the page removals, so a page can still be brought back cheaply until then. Recheck: 2027-01-14. | 2027-01-14 |
| AF-20261231-10 | 2026-12-31 | FIX | jobs / idle-run-recorded-as-success | Open, depends on AF-20261231-01 (same file). To do: return `{ skipped: true }` there, and give both jobs late deadlines inside market hours first, because without the idle successes their late alerts would fire every ev… | 2027-01-09 |

### Evidence / measurement required (30)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260913-07 | 2026-09-13 | EVIDENCE | ml-input-quality | 2026-12-26 (Claude, overdue pass): EVIDENCE. The guard still runs after the fill, unchanged. It matters more than thought: AF-20261226-29 shows 64 columns going blank on alternate nights; they feed 68 of the 412 active… | 2027-01-23 |
| AF-20260926-08 | 2026-09-26 | EVIDENCE | feature-definition | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; deep learning, whose checkpoints blocked the change, was retired on 2026-11-11, so the remaining step is choosing one definition and replaying the ensem… | 2027-01-23 |
| AF-20261021-03 | 2026-10-21 | EVIDENCE | data-integrity / warm-up-zero-fill | 2026-12-29 (Claude): Open, EVIDENCE: the first evening run on the fixed writer is clean, only old history is left. 28 December: 2,589 `feature_store` rows, no false zero in `above_sma200`, `adx`, `di_plus` or `atr_14` (… | 2027-01-26 |
| AF-20261024-03 | 2026-10-24 | EVIDENCE | API-performance / diagnostics | Rechecked 2026-12-23, open, EVIDENCE: one production read took 6.8 s, under the 15 s limit. Behaviour during a backup or cold start is still unmeasured. Recheck: 2027-01-05. Earlier: Query/UI repairs deployed 8a3bb6f2;… | 2027-01-05 |
| AF-20261028-06 | 2026-10-28 | EVIDENCE | position-sizing / assumed-edge-and-misleading-monitor | 2026-12-26 (Claude, overdue pass): EVIDENCE. `DEFAULT_EXPECTED_EDGE_PCT = 5.0` is unchanged in `unified_ranker.py`; the replay has not been run. Recheck: 2027-01-23. Earlier: Open: replay the actual pre-cost positive po… | 2027-01-23 |
| AF-20261030-19 | 2026-10-30 | EVIDENCE | analyst-estimates / same-day-partial-replacement | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the append-only archive of AF-20261024-04 covers four other tables, not `analyst_estimates_history`. Recheck: 2027-01-23. Earlier: Design append-only pe… | 2027-01-23 |
| AF-20261030-16 | 2026-10-30 | EVIDENCE | data-provenance / news-first-observed | 2026-12-26 (Claude, overdue pass): EVIDENCE. `news_symbol_link` still has no receipt time (columns: news_id, symbol, published_at, sentiment_score). Recheck: 2027-01-23. Earlier: Preserve immutable first observation plu… | 2027-01-23 |
| AF-20261030-11 | 2026-10-30 | EVIDENCE | signal-accuracy / mutable-precursors | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; precursor values are still read from the mutable table. AF-20261226-29 is a concrete case: past days are filled in after they were scored. Recheck: 2027… | 2027-01-23 |
| AF-20261030-09 | 2026-10-30 | EVIDENCE | measurement / ex-post-price-floor | 2026-12-26 (Claude, overdue pass): EVIDENCE, now sized. Over 24 sessions (2026-11-20..12-24) 38 of 54,306 stock-days entered the Rs 20 cohort only by that day's close, 15 of them rising 5% or more, and 52 left it. The b… | 2027-01-23 |
| AF-20261103-13 | 2026-11-03 | EVIDENCE | position-sizing / removed-engine-drives-size | Open, EVIDENCE. 2027-01-01 (Claude): also carries AF-20261028-07. At the paper book's verdict, compare the size of sized longs with and without the breakout leg on the same batch, after costs. Recheck: 2027-01-22. Earli… | 2027-01-22 |
| AF-20261104-01 | 2026-11-04 | EVIDENCE | measurement / post-run-input-archive | 2026-12-26 (Claude, overdue pass): EVIDENCE. `ranker_input_snapshot.py` still marks its archives `unverified_database_observation`; values are not captured as they are consumed. Recheck: 2027-01-23. Earlier: Open: captu… | 2027-01-23 |
| AF-20261119-23 | 2026-11-19 | EVIDENCE | data-timing / annual-only-earnings-surprise | 2026-12-26 (Claude, overdue pass): EVIDENCE. `earnings_surprise_fetcher.py` still requests `frequency=12` only. Recheck: 2027-01-23. Earlier: Open - EVIDENCE: a quarterly net-profit surprise is a new model input; at lea… | 2027-01-23 |
| AF-20261119-12 | 2026-11-19 | EVIDENCE | product / portfolio-risk-view | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the display part is live; the exposure rule still needs a `paper_book.py` measurement. Recheck: 2027-01-23. Earlier: Open (EVIDENCE) — display diagnosti… | 2027-01-23 |
| AF-20261203-03 | 2026-12-03 | EVIDENCE | measurement / unused-sources-standard-test | Measured 2026-12-03 (pre-registered `docs/audits/2026-12-03-unused-sources-preregistration.md`, output `research/out/unused-sources-20261203/`; harness gate 30/30). Eleven tests, Holm at 5%: price-target upside and revi… | 2027-02-15 |
| AF-20261208-13 | 2026-12-08 | EVIDENCE | feature-input-integrity / repeated-neutral-pcr-needs-o… | Open, EVIDENCE. Read on production 2027-01-01 01:29 to 01:41 IST: no ratio dated after 24 December differs from that day's own. 6,045 older ones differ (July 86, August 1,324, September 1,527, October 1,586, November 1,… | 2027-01-09 |
| AF-20261209-23 | 2026-12-09 | EVIDENCE | classification / screener-cci-overbought-bias-conflict | 2026-12-26 (Claude, overdue pass): EVIDENCE. `screener_master` now holds "15 min CCI Overbought" as neutral, as the tests expect (AF-20261213-04), but `screener_scoring_v2.csv` still labels the CCI Overbought family bul… | 2027-01-23 |
| AF-20261209-29 | 2026-12-09 | EVIDENCE | measurement / factor-edge-unadjusted-verdict-family | 2026-12-26 (Claude, overdue pass): EVIDENCE, half done. `_verdict` now needs an absolute IC of 0.03 and a calibrated p under 0.05. The family correction is still missing: over the 97 latest whole-universe readings that… | 2027-01-23 |
| AF-20261212-11 | 2026-12-12 | EVIDENCE | feature-coverage / screener-streak-counts-two-of-four-… | 2026-12-26 (Claude, overdue pass): EVIDENCE, partly counted. 714 symbols with an open ETnow or ET Marketstats membership have no open streak in `screener_history_log` (3,208 symbols against 3,151). The per-day count and… | 2027-01-23 |
| AF-20261215-04 | 2026-12-15 | EVIDENCE | measurement / pynecore-intrabar-retest-changes-signal-… | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the retest has no valid output and its blocker stands. Recheck: 2027-01-23. Study: "Strategy retest with 15-minute prices". Earlier: Open — EVIDENCE: fr… | 2027-01-23 |
| AF-20261220-12 | 2026-12-20 | EVIDENCE | data-quality / stale-yahoo-market-cap | Open, EVIDENCE: left as is because the effect is small. `market_cap_style` carries a weight of 0.0099 and the only floor is Rs 500 crore. Fix if a size filter or position limit starts to use it. Recheck: 2027-01-20. | 2027-01-20 |
| AF-20261224-114 | 2026-12-24 | EVIDENCE | scoring-rule / setups-stored-as-no-pattern | Open: EVIDENCE. Arms `KEEP_ALL`, `KEEP_ACTIVE` and `BOTH` ran once on 2026-12-25 in a replay that was INVALID, so nothing is decided; none reached t 2.39. Needs new dates, not a re-run on the same ones. Recheck: 2027-02… | 2027-02-15 |
| AF-20261225-05 | 2026-12-25 | EVIDENCE | ml-input / iv-near-results-can-never-fire | 2026-12-29 (Claude): formula corrected, waiting for the retrain (EVIDENCE). `iv_hv_ratio` is now at-the-money implied volatility over 20-day realised volatility, both in percent; 101,854 stored rows were recomputed and… | 2027-01-04 |
| AF-20261226-04 | 2026-12-26 | EVIDENCE | scoring / falling-price-screen-as-company-risk | Open: EVIDENCE. Changing it moves labels, and the similar relabel in AF-20261105-03 failed its replay, so replay 8653 and 8654 with `scripts/measure_veto_removal_replay.py` (its targets are fixed to 8486 and 8651, so ad… | 2027-01-09 |
| AF-20261226-30 | 2026-12-26 | EVIDENCE | ml-input-quality / earnings-shocker-flag | 2026-12-27 (Claude): (a) fixed, the fill now runs from the stored list when MoneyControl fails; live from the next nightly run. The blank rows of 12-23 and 12-24 stay blank: the stored list was refetched on 12-25 and wo… | 2027-01-09 |
| AF-20261226-31 | 2026-12-26 | EVIDENCE | measurement / all-time-win-rate-tile | 2026-12-28 (Claude): EVIDENCE, no decision is waiting (it was filed as one by mistake). Work left: retired sources and repeats in the all-time line, 11,651 Sell rows that carry a Buy's levels, 316 exits outside the day'… | 2027-01-09 |
| AF-20261226-34 | 2026-12-26 | EVIDENCE | ml-input-quality / carry-limit-restarts-every-night | Open, EVIDENCE. 2027-01-01 (Claude): also carries AF-20261210-05. In the same replay, take `days_since_dividend` out of `CARRY` and compute it daily from `corporate_actions`. Recheck: 2027-01-23. Earlier: 2026-12-26 (Cl… | 2027-01-23 |
| AF-20261227-04 | 2026-12-27 | EVIDENCE | measurement / screener-direction | 2026-12-27 (Claude): EVIDENCE. Verdict no; ranker weight stays 0. Only sessions after 2026-12-24 can test the learned weights again; about 100 are needed. Recheck: 2027-05-24. Study: "Screener weights learned from past… | 2027-05-24 |
| AF-20261227-25 | 2026-12-27 | EVIDENCE | ranker / ml-mute-gate-pools-dates | 2026-12-27 (Claude): open, EVIDENCE; nothing changed in the ranker. Replay of 77 past sessions with the ML order left in: IC difference +0.0065 (t 0.97), top 50 after costs +0.14% per 5 sessions (t 1.05), not enough. Fo… | 2027-06-15 |
| AF-20261229-10 | 2026-12-29 | EVIDENCE | entry-rules / unused-fields-put-to-work | 2026-12-29 (Claude): built and live: both services restarted 21:19 IST and the web release passed 21:21 IST on 2026-12-29, commit 357d9c95. Exchange price bands from `mc_pricefeed_daily` and a five-session caution after… | 2027-06-30 |
| AF-20270102-18 | 2027-01-02 | EVIDENCE | measurement / rupee-sensitivity-idea | Open, EVIDENCE: an idea, not started; no new study before 2027-01-31 unless the owner names it, and the slow-list study comes first. Recheck: 2027-01-31 | 2027-01-31 |

### Fix lane (actionable now) (1)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20261224-91 | 2026-12-24 | FIX | data-integrity / et-15m-open-and-close-exchanged | Open. Read on production 2027-01-01 01:29 to 01:41 IST, 1,901 stock-days on the saved list (57 of the 1,958 are not on it): 1,872 verified, 2 taken out, 27 never checked and still holding ET bars. A trial check of those… | 2027-01-09 |

### Investigate / monitor / accept (6)

| ID | Found | Lane | Class | Current state | Recheck |
|---|---|---|---|---|---|
| AF-20260927-10 | 2026-09-27 | INVESTIGATE | architecture | Open: item 3b fixed 2026-12-26 (PR 235): an engine with no weight in any regime is recorded as context, not as support (`test_semantic_evidence.py::test_an_engine_without_weight_is_context_not_support`). The remaining i… | 2027-01-15 |
| AF-20260929-10 | 2026-09-29 | **FIX — the premise  | scoring-authority | 2026-12-26 (Claude, overdue pass): EVIDENCE. no new check was run; the unknown-sector bucket needs a measured before and after. Recheck: 2027-01-23. Earlier: Data import DONE (verified 2026-10-05); the cap-semantics que… | 2027-01-23 |
| AF-20261003-09 | 2026-10-03 | NEEDS A USER DECISIO | production-hardening | 2026-12-29 (Claude): decided, not started: owner approved the recommendation on 2026-12-28. Do (b), known-at times for the three burned tables only; (c) is declined; (a) stays as it is until the host has spare memory. R… | 2027-01-12 |
| AF-20261030-17 | 2026-10-30 | INVESTIGATE | data-provenance / stale-news-links | 2026-12-27 (Claude): EVIDENCE, readers audited. Four read the copied score: `event_triggers.py` (advisory), `earnings_preview.py` and `reverse_engineering_study.py` (research), and `ml_ensemble.py::own_news_fallback_joi… | 2027-01-23 |
| AF-20261119-02 | 2026-11-19 | INVESTIGATE | plan-lifecycle / strong-buy-never-trailed | Open - EVIDENCE. Recheck: 2028-02-01. Measured on production 2026-12-26 as registered: only 3 windows of 15 sessions exist, trail minus fixed stop is +0.003% for STRONG_BUY (t 0.03) and +0.028% for BUY (t 0.31), LOW-DAT… | 2028-02-01 |
| AF-20261224-99 | 2026-12-24 | INVESTIGATE | ops / windows-kernel-pool-growth | Open, EVIDENCE. The laptop booted 2026-12-31 13:00 IST. First reading 12.6 hours later: nonpaged pool 2.1 GB, paged 1.2 GB, `File` 0.16 GB in 422,555 objects, `FMfn` 0.26 GB (after 7.3 days up: 4.8, 4.2, 1.4 and 1.9 GB)… | 2027-01-03 |

## Source documents and the open items they feed

Documents that cite ledger IDs. “Open” counts rows still open in the ledger.

| Document | AF ids cited | Open | Open IDs |
|---|---|---|---|
| [audits/2026-11-12-ledger-triage.md](./audits/2026-11-12-ledger-triage.md) | 200 | 45 | AF-20260930-26, AF-20261111-02, AF-20261026-73, AF-20261107-06, AF-20261104-01, AF-20261103-12, … |
| [measurement-history.md](./measurement-history.md) | 171 | 24 | AF-20261030-05, AF-20261019-02, AF-20261118-03, AF-20261008-16, AF-20261217-12, AF-20261221-02, … |
| [redesign-plan-2026-10-29.md](./redesign-plan-2026-10-29.md) | 28 | 8 | AF-20261008-27, AF-20261008-16, AF-20261017-11, AF-20261008-17, AF-20261001-48, AF-20261021-03, … |
| [datamap.md](./datamap.md) | 7 | 7 | AF-20261008-42, AF-20261229-10, AF-20261229-18, AF-20261204-07, AF-20261008-17, AF-20261001-48, … |
| [audits/2026-12-03-unblocked-measurements-preregistration.md](./audits/2026-12-03-unblocked-measurements-preregistration.md) | 8 | 5 | AF-20261118-03, AF-20261203-03, AF-20261103-07, AF-20261103-12, AF-20261021-03 |
| [audits/2026-12-30-combined-avoid-filter-preregistration.md](./audits/2026-12-30-combined-avoid-filter-preregistration.md) | 6 | 5 | AF-20261230-24, AF-20261220-19, AF-20261229-18, AF-20261229-10, AF-20261225-02 |
| [audits/2026-11-08-strategy-research-audit.md](./audits/2026-11-08-strategy-research-audit.md) | 5 | 3 | AF-20261026-73, AF-20261008-27, AF-20261103-08 |
| [audits/2026-11-28-overdue-measurements-preregistration.md](./audits/2026-11-28-overdue-measurements-preregistration.md) | 4 | 3 | AF-20261117-16, AF-20261008-22, AF-20261008-39 |
| [audits/2026-12-30-replacement-model-preregistration.md](./audits/2026-12-30-replacement-model-preregistration.md) | 3 | 3 | AF-20261230-27, AF-20261227-25, AF-20261103-12 |
| [expert-review-2026-10-08.md](./expert-review-2026-10-08.md) | 11 | 3 | AF-20261008-05, AF-20261008-17, AF-20261008-27 |
| [audits/2026-12-02-retest-preregistration.md](./audits/2026-12-02-retest-preregistration.md) | 8 | 2 | AF-20261126-15, AF-20261111-02 |
| [audits/2026-12-03-unused-sources-preregistration.md](./audits/2026-12-03-unused-sources-preregistration.md) | 2 | 2 | AF-20261024-04, AF-20261203-03 |
| [audits/2026-12-21-label-steadiness-preregistration.md](./audits/2026-12-21-label-steadiness-preregistration.md) | 2 | 2 | AF-20261030-05, AF-20261103-07 |
| [audits/2026-12-27-retired-models-retest-preregistration.md](./audits/2026-12-27-retired-models-retest-preregistration.md) | 4 | 2 | AF-20261227-23, AF-20261224-91 |
| [audits/2026-12-29-cash-backed-results-preregistration.md](./audits/2026-12-29-cash-backed-results-preregistration.md) | 2 | 2 | AF-20261229-10, AF-20261008-42 |
| [audits/2026-12-30-what-happened-to-our-buys.md](./audits/2026-12-30-what-happened-to-our-buys.md) | 6 | 2 | AF-20261225-02, AF-20261204-07 |
| [audits/2026-12-31-winners-vs-losers-preregistration.md](./audits/2026-12-31-winners-vs-losers-preregistration.md) | 2 | 2 | AF-20261225-02, AF-20261126-15 |
| [data-source-options.md](./data-source-options.md) | 6 | 2 | AF-20261204-07, AF-20261111-02 |
| [audits/2026-11-21-screener-membership-preregistration.md](./audits/2026-11-21-screener-membership-preregistration.md) | 5 | 1 | AF-20261120-06 |
| [audits/2026-11-21-screener-semantic-replay-rerun-preregistration.md](./audits/2026-11-21-screener-semantic-replay-rerun-preregistration.md) | 6 | 1 | AF-20261120-06 |
| [audits/2026-11-26-gap-up-delay-shadow-preregistration.md](./audits/2026-11-26-gap-up-delay-shadow-preregistration.md) | 1 | 1 | AF-20261126-15 |
| [audits/2026-12-03-combo-reversal-shadow-preregistration.md](./audits/2026-12-03-combo-reversal-shadow-preregistration.md) | 1 | 1 | AF-20261203-01 |
| [audits/2026-12-03-orderbook-depth-preregistration.md](./audits/2026-12-03-orderbook-depth-preregistration.md) | 1 | 1 | AF-20261203-10 |
| [audits/2026-12-17-closed-at-high-shadow-preregistration.md](./audits/2026-12-17-closed-at-high-shadow-preregistration.md) | 2 | 1 | AF-20261217-12 |
| [audits/2026-12-20-bonus-caution-forward-preregistration.md](./audits/2026-12-20-bonus-caution-forward-preregistration.md) | 3 | 1 | AF-20261220-19 |
| [audits/2026-12-21-deep-history-strategies-preregistration.md](./audits/2026-12-21-deep-history-strategies-preregistration.md) | 1 | 1 | AF-20261217-12 |
| [audits/2026-12-21-turn-of-month-forward-preregistration.md](./audits/2026-12-21-turn-of-month-forward-preregistration.md) | 1 | 1 | AF-20261221-02 |
| [audits/2026-12-23-pcr-flow-input-repair-preregistration.md](./audits/2026-12-23-pcr-flow-input-repair-preregistration.md) | 2 | 1 | AF-20261208-13 |
| [audits/2026-12-23-trendlyne-lookahead-preregistration.md](./audits/2026-12-23-trendlyne-lookahead-preregistration.md) | 1 | 1 | AF-20261223-42 |
| [audits/2026-12-25-liquid-hold-shadow-preregistration.md](./audits/2026-12-25-liquid-hold-shadow-preregistration.md) | 1 | 1 | AF-20261225-02 |
| [audits/2026-12-25-win-probability-live-record-preregistration.md](./audits/2026-12-25-win-probability-live-record-preregistration.md) | 1 | 1 | AF-20261223-42 |
| [audits/2026-12-27-ml-mute-gate-preregistration.md](./audits/2026-12-27-ml-mute-gate-preregistration.md) | 1 | 1 | AF-20261227-25 |
| [audits/2026-12-27-screener-direction-preregistration.md](./audits/2026-12-27-screener-direction-preregistration.md) | 1 | 1 | AF-20261227-04 |
| [audits/2026-12-27-two-day-probability-preregistration.md](./audits/2026-12-27-two-day-probability-preregistration.md) | 1 | 1 | AF-20261103-17 |
| [audits/2026-12-29-ipo-lockin-and-combination-preregistration.md](./audits/2026-12-29-ipo-lockin-and-combination-preregistration.md) | 2 | 1 | AF-20261229-18 |
| [audits/2026-12-31-replacement-model-forward-preregistration.md](./audits/2026-12-31-replacement-model-forward-preregistration.md) | 1 | 1 | AF-20261230-27 |
| [audits/2026-12-31-shortlist-preregistration.md](./audits/2026-12-31-shortlist-preregistration.md) | 2 | 1 | AF-20261231-03 |
| [audits/2026-12-31-six-month-lockin-preregistration.md](./audits/2026-12-31-six-month-lockin-preregistration.md) | 1 | 1 | AF-20261229-18 |
| [market-semantic-layer.md](./market-semantic-layer.md) | 5 | 1 | AF-20261208-10 |
| [regime-buy-step-attribution-2026-11-03.md](./regime-buy-step-attribution-2026-11-03.md) | 3 | 1 | AF-20260927-19 |
| [wrong-direction-case-review-2026-10-29.md](./wrong-direction-case-review-2026-10-29.md) | 7 | 1 | AF-20261030-05 |
| [agent-operations.md](./agent-operations.md) | 5 | 0 |  |
| [audits/2026-11-19-moneycontrol-endpoint-evaluation.md](./audits/2026-11-19-moneycontrol-endpoint-evaluation.md) | 2 | 0 |  |
| [audits/2026-11-19-oi-and-index-contribution-preregistration.md](./audits/2026-11-19-oi-and-index-contribution-preregistration.md) | 2 | 0 |  |
| [audits/2026-11-26-intraday-blend-arms-preregistration.md](./audits/2026-11-26-intraday-blend-arms-preregistration.md) | 1 | 0 |  |
| [audits/2026-11-26-intraday-open-signals-preregistration.md](./audits/2026-11-26-intraday-open-signals-preregistration.md) | 2 | 0 |  |
| [audits/2026-11-26-rerun-and-opportunities-preregistration.md](./audits/2026-11-26-rerun-and-opportunities-preregistration.md) | 3 | 0 |  |
| [audits/2026-11-26-screener-bias-pins-preregistration.md](./audits/2026-11-26-screener-bias-pins-preregistration.md) | 2 | 0 |  |
| [audits/2026-12-03-participant-positions-preregistration.md](./audits/2026-12-03-participant-positions-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-13-screener-oscillator-policy-preregistration.md](./audits/2026-12-13-screener-oscillator-policy-preregistration.md) | 3 | 0 |  |
| [audits/2026-12-17-market-lab-agreement-shadow-preregistration.md](./audits/2026-12-17-market-lab-agreement-shadow-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-17-niftytrader-early-movement-preregistration.md](./audits/2026-12-17-niftytrader-early-movement-preregistration.md) | 3 | 0 |  |
| [audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md](./audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-20-bonus-announcement-older-data-preregistration.md](./audits/2026-12-20-bonus-announcement-older-data-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-20-new-strategy-tests-preregistration.md](./audits/2026-12-20-new-strategy-tests-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-21-instagram-strategies-preregistration.md](./audits/2026-12-21-instagram-strategies-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-22-learned-signal-weights-preregistration.md](./audits/2026-12-22-learned-signal-weights-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-24-nightly-steps.md](./audits/2026-12-24-nightly-steps.md) | 1 | 0 |  |
| [audits/2026-12-24-technical-score-replay-preregistration.md](./audits/2026-12-24-technical-score-replay-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-25-technical-score-replay-2-preregistration.md](./audits/2026-12-25-technical-score-replay-2-preregistration.md) | 4 | 0 |  |
| [audits/2026-12-27-all-memberships-preregistration.md](./audits/2026-12-27-all-memberships-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-28-fast-filings-preregistration.md](./audits/2026-12-28-fast-filings-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-28-news-leads-shadow-preregistration.md](./audits/2026-12-28-news-leads-shadow-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-29-share-issuance-preregistration.md](./audits/2026-12-29-share-issuance-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-30-index-changes-preregistration.md](./audits/2026-12-30-index-changes-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-30-live-screener-early-edge-preregistration.md](./audits/2026-12-30-live-screener-early-edge-preregistration.md) | 3 | 0 |  |
| [audits/2026-12-30-long-term-list-study.md](./audits/2026-12-30-long-term-list-study.md) | 1 | 0 |  |
| [audits/2026-12-30-other-indices-and-all-data-results.md](./audits/2026-12-30-other-indices-and-all-data-results.md) | 2 | 0 |  |
| [audits/2026-12-31-fno-and-combinations-preregistration.md](./audits/2026-12-31-fno-and-combinations-preregistration.md) | 1 | 0 |  |
| [audits/2026-12-31-fno-and-combinations.md](./audits/2026-12-31-fno-and-combinations.md) | 3 | 0 |  |
| [audits/2026-12-31-score-logic-test-preregistration.md](./audits/2026-12-31-score-logic-test-preregistration.md) | 1 | 0 |  |
| [audits/2027-01-01-position-limit-preregistration.md](./audits/2027-01-01-position-limit-preregistration.md) | 2 | 0 |  |
| [audits/2027-01-01-position-limit.md](./audits/2027-01-01-position-limit.md) | 1 | 0 |  |
| [audits/2027-01-02-delivery-jump-preregistration.md](./audits/2027-01-02-delivery-jump-preregistration.md) | 2 | 0 |  |
| [audits/2027-01-02-delivery-jump.md](./audits/2027-01-02-delivery-jump.md) | 1 | 0 |  |
| [audits/2027-01-02-fno-additions-and-rights.md](./audits/2027-01-02-fno-additions-and-rights.md) | 1 | 0 |  |
| [audits/2027-01-02-fno-additions-preregistration.md](./audits/2027-01-02-fno-additions-preregistration.md) | 1 | 0 |  |
| [audits/2027-01-02-peer-sympathy-and-echo.md](./audits/2027-01-02-peer-sympathy-and-echo.md) | 1 | 0 |  |
| [audits/2027-01-02-sector-seasonality-preregistration.md](./audits/2027-01-02-sector-seasonality-preregistration.md) | 1 | 0 |  |
| [audits/2027-01-02-sector-seasonality.md](./audits/2027-01-02-sector-seasonality.md) | 1 | 0 |  |
| [DATA_SOURCE_INTEGRATION_GUIDE.md](./DATA_SOURCE_INTEGRATION_GUIDE.md) | 1 | 0 |  |
| [INGESTION_PIPELINE.md](./INGESTION_PIPELINE.md) | 3 | 0 |  |
| [recurring-bugs-history.md](./recurring-bugs-history.md) | 2 | 0 |  |

### Documents citing no ledger ID

Reference or narrative material with no tracked follow-up; if one holds an action, open a ledger row and link it.

- [data-source-parameters.md](./data-source-parameters.md)
- [mover_study_report.md](./mover_study_report.md)
- [technical-signals-lineage.md](./technical-signals-lineage.md)
- [audits/2026-12-21-orderflow-confirmation-preregistration.md](./audits/2026-12-21-orderflow-confirmation-preregistration.md)
- [audits/2026-12-21-seasonality-preregistration.md](./audits/2026-12-21-seasonality-preregistration.md)
- [audits/2026-12-22-telegram-plan-alerts-preregistration.md](./audits/2026-12-22-telegram-plan-alerts-preregistration.md)
- [audits/2026-12-25-unread-tables-preregistration.md](./audits/2026-12-25-unread-tables-preregistration.md)
- [audits/2026-12-28-stock-futures-long-short-preregistration.md](./audits/2026-12-28-stock-futures-long-short-preregistration.md)
- [audits/2026-12-31-hold-20-sessions-preregistration.md](./audits/2026-12-31-hold-20-sessions-preregistration.md)
- [audits/2026-12-31-hold-20-sessions.md](./audits/2026-12-31-hold-20-sessions.md)
- [audits/2026-12-31-six-month-lockin.md](./audits/2026-12-31-six-month-lockin.md)
- [audits/2026-12-31-winners-vs-losers.md](./audits/2026-12-31-winners-vs-losers.md)
- [audits/2027-01-02-peer-sympathy-echo-preregistration.md](./audits/2027-01-02-peer-sympathy-echo-preregistration.md)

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
