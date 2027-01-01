<!-- Full text behind the checklist in .claude/rules/bugs-data-layer.md. Split out 2026-12-30 for length; moved verbatim. Grep it, do not load it whole. -->
# Data-layer bug classes: dates, NaN, SQL dialect, writes & keys, provider ids

Split out of `recurring-bugs.md` (the index) on 2026-09-26 so each area loads only when you touch matching files. Same rules as the index: every class here has recurred; **🤖** = enforced by `scripts/check_recurring_bugs.py`; forensic detail in `docs/recurring-bugs-history.md`.

## Dates & scheduling

| Signature | Why it breaks | Recurrences |
|---|---|---|
| `date.today()` / `datetime.now()` as an **exact-match write target** (`WHERE date = ?`) | Post-close jobs now finish after midnight IST, so "today" resolves to a day with no grid row → UPDATE matches 0 rows, silently. Use `as_of.logical_trading_date()`. | 11 files |
| A row keyed by the WALL-CLOCK date (`new Date().toISOString().slice(0,10)`, `date.today()`) but computed from stored data that lags it | The data's own date and the row's date disagree whenever the producer runs before that day's data lands. `runTechnicalSignalScan` ran in-session on stored daily bars (EOD lands 16:00 IST), so every scan row for day D carried the D-1 bar: all 415 on 2026-11-11, including every pattern row the ranker's technical spread comes from; the evening grid's `ON CONFLICT DO NOTHING` kept them and confluence priced levels off them (AF-20261112-01). Date a row by the data it was computed from (`resolveScanDate`/`latestBarDate`, Python `logical_write_floor()`). **Tell:** `cmp` (or any "as of" value) equals the PREVIOUS session's close on a large slice of one date's rows. | 1 (380-514 rows a day for weeks) |
| A LIVE vendor value stored on the `logical_write_floor()` row | The floor stays on session T until T+1's bars load (about 16:20), so a daytime run puts T+1's price on T's row: look-ahead in training data, a stand-in model IC of 0.095 that was really about 0. Return early while `as_of.later_session_started(floor)` is True. **Tell:** `fetched_at` later than the next session's open | 1 (AF-20261223-42: 25% of `trendlyne_adv_tech_daily` rows) |
| 🤖 `date.today()` anchoring a `CASE WHEN date >= x ELSE NULL` guard | On any weekend/holiday the anchor matches nothing and the `ELSE` **nulls the column's entire history**. Anchor to `MAX(date) FROM stock_ohlcv`. | 10 |
| Raw `daysStale()` on a freshness check | Monday morning reads Friday data as 3 days stale. Use `tradingDaysStale()`. | 4 |
| Hand-rolled "step back N weekdays" | Skips no holidays, so `--days 90` covers 87 sessions. Use `as_of.trading_days_back()`. | 2 |
| 🤖 `date.today() - timedelta(days=N)` as a **read** cutoff, N<=4, over a trading-day table | A Fri->Mon gap is 3 calendar days, a long weekend 4 — the window can contain NO trading session, so the read returns `{}` and the caller silently degrades instead of erroring. Distinct from the write-anchor row above (this check does NOT cover read windows). **Worst live instance**: `scoring_engine.py`'s `win_prob_map` going empty on Mondays dropped Factor 3 from mean 17.71/20 to 8/20 uniformly — invisible to rank-based diagnostics. Triage every hit: does the caller degrade/no-op, or is it benign (an age-threshold, a read of the script's own output, a source that genuinely writes weekends)? A genuinely benign site gets a line-level `trading-day-exempt: <reason>` marker, never a file-level allowlist (which would blind the check to future real instances in the same file). Use `as_of.trading_days_back(n, conn)[-1]`. | 12 sites, 9 fixed 2026-08-23, 3 exempt |
| A `cronPattern` mirrored into `jobRegistry.ts` / `monitorScripts.ts` | Drifts from the real registration → phantom "late"/"stale" alerts forever. Guarded by 5 mirror-consistency test suites — keep them passing. | 6 |
| A newest-first `ORDER BY date DESC LIMIT n` work batch whose eligibility cutoff is `date.today() - h` | Rows whose input does not exist yet (exit bar, next session) qualify, come back PENDING, and occupy the whole batch every run — older workable rows starve permanently once one day's volume exceeds `n`. `outcome_resolver` resolved 0/2000 at h1 and stranded ~6k rows across h1/h5/h15 (AF-20260930-27). Anchor the cutoff to the data (`logical_write_floor() - h`), not the calendar. | 1 (3 horizons x 2 passes) |
| A coverage/completeness **ratio** computed over a window that includes **today** | Same root cause as `daysStale()` above, different shape: if today's rows are written by one job and enriched by a later one, a same-day denominator reads as a false collapse for the whole gap between the two jobs, every weekday. Measure the ratio over the most recently **completed** day (`date = MAX(date) WHERE date < today`), not "last N days" inclusive of today. | 2 |

- **A test that computes its fixture from `date.today()` at MODULE IMPORT and asserts on a
  `date.today()`-dependent result at RUN time fails only when the suite crosses midnight.** Found
  2026-09-17 (AF-20260917-25 — filed as -20, renumbered 2026-09-27 because the ranker-timeout row also carried -20): `test_market_regime_fetcher.py` set
  `_FUTURE_EXPIRY = date.today() + timedelta(days=10)` at module level; `_fetch_basis_from_nt()`
  annualizes by `365 / (expiry - date.today()).days` and the test hardcodes the 10-day answer
  (`21.973`). The full suite imported at 22:33 and reached that test at **00:12 the next day**, so
  days-to-expiry was 9, the basis was 24.4144, and the run failed with the source perfectly correct.
  **Profile to recognise: one failure in an otherwise clean run, passes in isolation, and the suite
  ran long enough to span midnight.** That looks exactly like an order-dependent flake, which is how
  this survives — this file's own rule ("a test dismissed as an order-dependent flake can be a real
  defect") applies, and the runtime is the clue, not the ordering. A long suite here runs 25-95 min,
  so any evening start can cross the boundary.
  **Fix shape: pin BOTH sides.** Anchor the fixture to a fixed date and inject that same date into
  the module under test, so import time and assert time cannot disagree. Do **not** "fix" it by
  recomputing the expectation from the same formula the code uses — that passes vacuously against a
  broken formula (see the derived-expectation entry under Testing).
  **And negative-control the real shape:** shifting the pinned date alone moves the fixture and the
  clock together and still passes, which proves nothing. The control has to advance only the
  injected `today()` — that reproduced `assert 24.4144 == 21.973`, the exact observed value.
  **Tell:** grep test files for a module-level (not inside a test function) `date.today()` /
  `datetime.now()` feeding a fixture whose assertion is a hardcoded number.

## NaN & null

- **Empty cohorts still need their schema.** AF-20261208-16: assigning an empty list to a
  session column inferred float dtype, so the shared report's Timestamp cutoff crashed.
  An empty boolean list in `frame[mask]` selected columns instead of rows, dropping earnings
  event fields. Preserve datetime dtype at the producer (`pd.to_datetime`) and use explicit
  row selection (`.loc[mask]`). Test the actual empty producer-to-reader path as well as a
  populated control; do not lower eligibility or manufacture observations to avoid no-data.
  Regressions: `test_forward_test_report.py` and `test_earnings_preview.py`.

| Signature | Why it breaks |
|---|---|
| A gate written as `if corr < MIN: skip` | **NaN compares False**, so a constant or empty input passes the gate and yields a confident wrong figure instead of a blank (2026-11-03, `accuracy_shadow_arms.py`, found only in the whole-branch review). Write `if not (corr >= MIN)`. |
| A boolean label built as `(ret > 0).astype(int)` from a forward return | The same NaN-compares-False rule in label form: every row whose window has not closed is stored as 0 ("went down"). `feature_store.target_dir_*` held a fake 0 on every immature row (AF-20261202-10). Mask with `.mask(ret.isna())`. |
| `float(x or 0)` / `int(x or 0)` on a model-output column | **NaN is truthy** — `nan or 0` is `nan`. Use `math.isfinite`, and **skip** rather than coerce to 0 (coercing fabricates the worst possible score). |
| 🤖 `x != x` to detect NaN in Postgres | Postgres defines `NaN = NaN` as TRUE for total btree ordering. The IEEE self-inequality matches nothing and reports "clean". (Plain Python `x != x` is correct and used on purpose in ~10 fetchers — the checker only flags the SQL form.) |
| A NaN-detection test on SQLite (history: SQLite removed 2026-08-19) | SQLite coerced NaN to NULL on insert, so the test passed against unfixed code. Use a throwaway Postgres schema. |
| `ORDER BY col DESC` with possible NaN | Postgres sorts NaN **highest** — NaN rows rank #1. Wrap in `NULLIF(col, 'NaN'::float8)`. |
| Fixing NaN at the source | Does **not** clean rows the bug already wrote. `run()` purges only the `computed_at` it is currently writing; poisoned historical rows survive a source fix for weeks. |

- **`pd.DataFrame(rows_of_dicts)` converts Python `None` to `NaN` in any column that also holds
  a real float — so an `if x is None` guard downstream can never fire, and the NaN then reaches
  the database.** Found 2026-09-05 in `analyst_revision.py`: `compute_revisions()` correctly
  emitted `None` for a missing metric, `write_revisions()` correctly checked `is None` before
  writing, and the check was dead code because the value was `NaN` by the time it was read. The
  failure surfaced two layers away as `psycopg2.errors.NumericValueOutOfRange: bigint out of
  range` — because `technical_signals.analyst_count_chg` is `bigint` and Postgres cannot cast NaN
  to an integer type. That error reads like an overflow and sends you hunting for a huge number
  that does not exist.
  **Two things make this class nasty:** (1) it only appears when the column has a MIX of floats
  and Nones — a column of all-`None` stays `object` dtype and keeps its Nones, so a naive test
  fixture passes against unfixed code and proves nothing (this happened here on the first
  attempt, and the suite caught it); (2) the module already had NaN-safe `_float`/`_int` helpers
  and already used them on the INPUT side, so a reviewer greps, sees the helpers, and moves on.
  **Tell:** any `pd.DataFrame(...)` built from dicts that may contain `None`, whose values are
  later tested with `is None` or passed to `executemany`. Coerce at the DB boundary with an
  explicit `math.isfinite` check, and write NULL — never 0.0, which fabricates a real-looking
  reading (see the sentinel-instead-of-NULL entry above).

## Fresh but meaningless: a feature that is written daily and wrong (2026-10-08)

- **A forward-fill or default that turns a point-in-time countdown or flag into a standing state.** `densify_feature_matrix.py` filled
  `days_to_next_results` (a countdown) for up to 120 sessions: 92% of stored values had no source row, 74% of the universe read "reports in
  2 days", and the freshness check stayed green because rows landed daily. Signature: a sparse numeric column that is a countdown, an event flag
  or an age, not in `NEVER_FILL`. Check by recomputing the value from its source table, not by counting rows.
- **A latest-day join on `MAX(date)` over a table that is written in partial scans.** The day's first scan can hold 18% of the universe with
  NULL model outputs; readers then show blanks or fall to a heuristic. Use `technicalSignalsDate.ts` (`LATEST_COMPLETE_TS_DATE_SQL`).
  Per-symbol `ORDER BY date DESC` has the same defect: both stock-detail readers needed the completed-grid selector in AF-20261028-12.
  Return and display the feature snapshot date so an older complete grid is not mistaken for a current quote.
- **`mcsymbol` joins in SQL form.** The dict-comprehension guard misses `JOIN nse_stocks ns ON ns.mcsymbol = ...`; use `MC_TO_SYMBOL_SQL`.
- **`pd.DataFrame(rows, columns=[...])` where `rows` are dict rows** selects keys by name and returns all-NaN for any label that is not a key.
  Build the frame from the rows, then rename.
- **A fix applied to a component no route imports.** Grep the import before editing a UI file.

- **A warm-up-zero-filled indicator column is 100% non-null, so it is invisible to every non-null-share coverage test (2026-10-20, `feature_store`).**
  A column that cannot be computed until N bars exist is written as `0` instead of NULL; the zero then reads as a real, usually bearish,
  value. **Detect it by contrast, not by raw zero-share:** the share of the column's ZEROS whose longer-warm-up companion is NULL,
  against the same share among its NONZERO rows (`above_sma200` 94.2% vs 0.0%). A high zero-share alone proves nothing
  (`mtf_alignment_score` has 13.5% zeros and 0 of 38,596 coincide with `sma50 IS NULL`, so those are real zeros).
  **Never trust a companion whose warm-up is SHORTER than the column's:** `adx` (~27 bars: 14 for DI, 14 to smooth) tested against
  `sma20` (20 bars) read an inconclusive 70.5%; against `sma50` it reads **100.00% against 10.57%** among nonzero rows.
  Six live instances: `above_sma200` (86.6% zero-share, 94.2% vs 0.0%), `atr_14` and `atr_pct` (100.0% vs 2.75%), `di_plus` (99.9% vs 1.84%),
  `di_minus` (99.6% vs 1.83%), `adx` (100.00% vs 10.57%). `atr_14 = 0` is additionally physically impossible for a traded stock.
  Shipped: `deep_panel.column_zero_shares()` (prints the zero-share of every column so a newly default-filled one is visible) and
  `deep_panel.FAKE_ZERO_COLUMNS` (the evidenced exclusion list; explicit on purpose, a threshold would be an unmeasured constant).
  The fix at the source is NULL, not 0 (see the sentinel-instead-of-NULL entry above). Still open as AF-20261021-03: read-only check
  2026-10-21 shows `above_sma200` is still written 0 where `sma200` is NULL (172 of 1,490 zeros on 2026-10-19; it is never 1 there), and
  all of 2025-05 (and 62-100% of 2025-06) carries `atr_pct = 0` / `adx = 0` on every row.

## SQL dialect (`db_compat` / `sqlTranslate`)

| Signature | Why it breaks |
|---|---|
| 🤖 Raw `%s` placeholders in a Postgres branch | Bypasses `translate()`, which expects `?`. psycopg2 throws on the literal `%`. |
| `?::timestamptz` (a cast glued to a placeholder) through `db_compat` | Translates to `:p0::timestamptz`, which SQLAlchemy does not bind: syntax error at run time, and a unit test of the pure function never runs the query. Write `CAST(? AS timestamptz)` (AF-20261221-07). |
| Multi-word casts (`::double precision`) | History: `stripPgCasts` only matched single-token type names and left a dangling ` precision` on the SQLite path. That path is gone (SQLite removed 2026-08-19); `stripPgCasts` and its check were deleted 2026-12-03. `::float8` is still the house spelling. |
| `STDDEV`, `DISTINCT ON`, `NOW()`, `ANY(ARRAY[])` | History: these failed on the SQLite fallback, and the caller silently got `{}`. No SQLite fallback exists now; the lasting lesson is that a swallowed query failure can **disable a gate entirely** rather than error. |
| `pd.read_sql(raw_string, conn)` containing a literal `%` | Different execution path from `db_compat`; the `%` is read as a param marker. Wrap in `sqlalchemy.text()`. |
| `CREATE TABLE IF NOT EXISTS` after adding a column | No-ops on an existing table. Needs an explicit `safe_alter`. |
| A column type assumed from `db.ts` | `db.ts` is deleted (`a2a20d2`, 2026-08-16) — schema-of-record is `db/schema.postgres.sql` (`npm run schema:regen`); live Postgres has native `DATE`/`TIMESTAMPTZ` columns your SQLite-heritage intuition will get wrong. Check `information_schema.columns` before trusting a column's type. **Recurred 6 times through 2026-08-26** across TS/Python cross-type comparisons (`date` vs `text`, most recently a wave of 12 sites across 8 engines the day after a TEXT→DATE migration only partially swept its own blast radius). Convention: cast the DATE side to `::text` at the call site, not the TEXT side to `::date` — pytest fixtures declare these columns TEXT, so the `::date` direction is red under tests even though it passes live Postgres. **Diagnostic shortcut:** the PG error string names which side needed the cast — `operator does not exist: X op Y` — read it before guessing. **Inverted recurrence, 2026-09-03 (AF-20260831-04): converting a TEXT column to native DATE breaks every EXISTING defensive `::text` cast written for the old type, and the blast radius is bigger than the migration's own row-count estimate.** A 131-column/112-table TEXT→DATE migration found 20+ call sites across 9 `.py` files (`ml_ensemble.py` alone had ~35 occurrences across 4 near-duplicate query blocks) and 4 `.ts` files that had correctly cast one side to `::text` to match the *old* TEXT column — post-migration, that same cast now forces a mismatch against the *new* DATE type (`operator does not exist: date >= text`, mirror image of the original class). One shared helper (`as_of.py`'s `as_of_join_sql()`) had the assumption baked into its own parameter name (`base_date_is_text`) and needed its cast-direction formula inverted, not just its call sites patched. **Tell:** after any TEXT→DATE migration, grep for `<newly-date-column>::text` AND for a bare `col1 = col2` where col2 used to need casting — the safe check is running the FULL test suite (both languages) before declaring the migration's application-code impact "none," not just spot-checking the tables the migration touched. A migration comment claiming "no application code changes" is a hypothesis, not a verified fact, until both suites are green. |
| A bulk `unnest($1::text[], ...)` insert with one array-*typed* column alongside scalar-array columns | `unnest()` flattens **every** dimension of a multidimensional array argument — an array-typed column (e.g. `text[]`) does not get treated as "one array value per row" the way scalar-array params do. Pass the array column as `jsonb[]` instead (a scalar type for a 1-D array parameter) and reconstitute inside the `SELECT` with `ARRAY(SELECT jsonb_array_elements_text(col))`. |

## Writes & keys

- **A year-on-year pair built from a one-row-per-period dedupe compares consolidated with standalone (2026-12-03, AF-20261203-08).** About 5% of MarketsMojo/Dalalos pairs did (180 since 2025-03, 92 symbols), and `earnings_preview` did on 82 of 1,909 filing pairs, plus 12 revisions used as first reports. Compute growth within each statement basis, then choose (consolidated first). **Tell:** `drop_duplicates(['symbol','period_end'])` ahead of a prior-year merge.
- **A one-shot script calling `openRun` must seed its own `job_definition` row first** (`ON CONFLICT DO NOTHING`), the same as every sibling script in its directory — `ingestion_run.job_id` FKs to it, so a missing seed throws on the script's first real invocation. Pair with a try/finally around the body (`pool.end()` in the finally) — an uncaught error outside a try/catch propagates to `main().catch()`, which sets `process.exitCode` but never closes the pool, so the process hangs on open connection timers instead of exiting with a clear error.
- **Any table written as "today's full recomputation" needs a purge of rows the run did not produce**, not just an upsert — a row a newly-added gate now excludes keeps its stale row and stays visible to every consumer. (3 recurrences: `unified_recommendations`, `intraday_outcome_resolver`, `stock_event_triggers`.)
- **A backfill loop that gates re-selection on one of several columns it fills** permanently excludes rows that got the first column filled but not the rest. (2 recurrences.)
- **A provider-issued id needs the provider in the PK.** (4 recurrences — see `data-sources.md`.)
- **A `CASE WHEN date >= floor THEN <new value> ELSE NULL END` write guard, where `floor` is
  `logical_write_floor()` (`MAX(date) FROM stock_ohlcv`, which advances by one trading day every
  run), silently re-nulls EVERY historical row on EVERY run — including rows a PRIOR run had just
  correctly set. Each run's `floor` is later than the last, so `date >= floor` stops matching
  yesterday's row the moment today exists, and `ELSE NULL` then wipes it. Net effect: no matter
  how often (even daily) the job runs, only the single most-recent date ever stays populated —
  looks exactly like "the column has no signal" to anything reading the table, including a
  cross-sectional feature-coverage check. Found 2026-09-01 (data/model audit) in
  `index_membership_fetcher.py` (`is_nifty50`/`is_nifty100`/`is_nifty200`/`is_midcap150`/
  `is_smallcap250`/`nifty_tier`): `job_run_history` showed `'success'` every weekday for two
  weeks straight, yet `technical_signals` held real values on only the single most-recent date at
  any moment — every earlier date read `NULL` despite its own "successful" run. Grepping the
  exact template (`date >= ? THEN COALESCE(?, col) ELSE NULL END`) found the **identical**
  mistake, evidently copied fetcher-to-fetcher, in 8 more files (77 more columns):
  `mc_chart_patterns_fetcher.py`, `mc_pricefeed_fetcher.py`, `nt_dashboard_fetcher.py`,
  `trendlyne_adv_tech_fetcher.py`, `trendlyne_fundamentals_fetcher.py`,
  `trendlyne_overview_fetcher.py`, `trendlyne_price_analysis_fetcher.py`,
  `working_capital_fetcher.py`. Fixed uniformly: `ELSE NULL END` → `ELSE <col> END` (preserve the
  row's own current value instead of nulling it), so each run becomes additive — bless today,
  leave every other already-blessed day alone — matching what "run it daily" was already assumed
  to achieve (a prior fix, AF-20260828-21, moved `index-membership` to a daily schedule
  specifically to close this gap, and never noticed the `ELSE NULL` branch defeated it).
  **Not every `date >= floor` guard is this bug** — `financial_ratios_fetcher.py` and
  `working_capital_fetcher.py`'s OWN primary floor (`as_of_floor()`, keyed on a fiscal-year-end
  disclosure date) barely advances, so `ELSE NULL` there rarely fires in the erosion-causing
  direction; `mf_holdings_fetcher.py`/`mf_stock_holdings_fetcher.py` are the same shape. Preserving
  instead of nulling is still strictly safer for these (never worse, closes a rarer fallback-path
  version of the same bug), so they were fixed too where touched, but the acute, guaranteed-daily
  version of this class needs `logical_write_floor()` as the PRIMARY (not fallback) floor input —
  check which one a file uses before assuming urgency. **Tell:** cross-check `job_run_history`
  showing repeated `'success'` against the actual per-date fill-rate of the column it's supposed
  to write (`GROUP BY date`) — a job that "succeeds" daily but only ever shows ONE populated date
  in the table it writes is this bug, not a scheduling gap. A mocked-cursor unit test cannot catch
  it (only checks SQL text, not row-level effect across two runs) — needs a real UPDATE evaluated
  against real rows across two sequential floor values (`pg_memory_conn()`, not `_FakeConn`).
- 🤖 **A job whose skip path falls through to the same "completed/success" handler as a real run will erase that day's failures.** Have the skip path return a marker (`{ skipped: true }`) and make the success handler decline it. Same class as `measurement.md`'s "success heartbeat on a step that wrote nothing" warning. **Recurred 6 times**, not once: fixing the first instance and writing the static check (`check_skip_not_success`) immediately found 4 more live in the same file, then a 6th in a completely different shape — a SHARED `.on('completed')` handler (`jobs/registerJob.ts`) the checker structurally can't see because the processor and its handler live in different files. **When you write a static check for a class, note in the check's own comment what file layout makes the class invisible to it** — "the checker is clean" is not "the class is extinct."
- **A lateness/deadline branch anchored on the CURRENT cadence boundary can never fire, for any input** — `now - boundary` is by construction less than `everyMs`, so any `graceMinutes` larger than the cadence puts the deadline permanently in the future. A heartbeat seeded 7 months stale still reported `late=false`. Anchor on the most recent boundary whose grace has **already expired**. Same family as "a monitor that fires on EVERY run carries no information," inverted — one that can never fire carries none either, and is harder to notice because silence reads as health.
- **A "don't queue a duplicate catch-up" guard matching on `data.isCatchup` alone doesn't recognize the job's own currently-active legitimate run** — only another catch-up. A server restart mid-real-run sees nothing catch-up-shaped pending, concludes "missed," and queues a duplicate behind the real one. Match a currently-`active` job of the same name regardless of `isCatchup`, not just the marker field.
- **A fetcher failing most requests despite correct headers, sane rate limiting, and an intact request-count allowance may be blocked on TLS fingerprint (JA3), not content or rate.** Some WAFs fingerprint the TLS ClientHello independently of headers/UA. `tl_fetch.py` is a ready-made `curl_cffi`/Scrapling adapter (real Chrome fingerprint, `requests.Session`-shaped shim) for any fetcher that turns out to need it.
- **`dict.get(key, default)` returns the default only when the key is MISSING, not when it's present with an explicit `null`.** A provider is free to send `null` where it used to send nothing. Use `.get(k) or {}` / `or []`, not `.get(k, {})`.
- **An import-time environment variable set inside a function is set too late.** Some libraries (e.g. `huggingface_hub`) snapshot env vars into module constants at import — a `setdefault` inside a loader function has no effect on an already-imported library. Move the `setdefault` to module top. **The test trap this causes**: asserting `os.environ["X"]` after import passes identically against the broken ordering, because `setdefault` sets the var either way — assert the library's own resolved constant instead (in a clean subprocess), not `os.environ`.
- **A monkeypatched stub whose signature is hand-copied from the real function is a second declaration of the same interface that nothing keeps honest.** Prefer `functools.wraps`/signature-checked fakes, or accept `*args, **kwargs` so a new real kwarg can't break the stub while the call site is fine.
- **A freshness monitor probing a job's OUTPUT TABLE reports a gated job as "stale" every time the gate correctly rejects.** Derive last-run from the LATEST of the output probe, a stored `_ran_at`, and `job_heartbeat.last_success_at` — never the output table alone.
- **A data-quality check that fires on a bare `count > 0` will fail on correct data.** Compare a SHARE of rows against a floor sized to the real defect's magnitude. A check that cries wolf on real data stops being read.
- **A column referenced in SQL that doesn't exist** nulls not just its own output but potentially the WHOLE batched `SELECT` it sits in (Postgres aborts the entire statement on `UndefinedColumn`), and if that's wrapped in a blanket `except: pass`, it does so silently. Check `information_schema.columns` before ordering/partitioning by a column you assume exists, and grep every reader of the table — this recurred 3 times in the same table (`quant_scores`, which has no `date` column).
- **`except Exception: pass` around a failed statement does NOT contain the failure on Postgres — it aborts the WHOLE transaction** (**CORRECTED 2026-09-25: this bullet carried a 🤖 marker but NO automated check exists for it — `check_recurring_bugs.py` has none, and the "Currently automated (9 checks)" list above never included it. And the `conn.rollback()` fix below is only needed for connections that do NOT go through `db_compat`: every `ConnWrapper`/`CursorWrapper.execute` already runs inside `_usable_after_failure()`, which rolls back an ABORTED transaction (asked of the driver via `transaction_status`, not inferred from the exception) and then re-raises. So "silent handler + DB call + no explicit rollback" is NOT the bug signature for `db_compat` callers — a check built on it would be a false-positive machine. The residual defect is a different one: the failed read is swallowed with no log, so the row/symbol/chunk silently drops out and the job reports success (AF-20260901: 136 silent prefetch syntax errors in `outcome_resolver.py`; AF-20260925-02). Measured 2026-09-25 by AST over non-test `src/server/*.py`: 619 broad handlers, 112 silent (`pass`/`continue`), 29 of those silent AND wrapping a DB call, in 12 files — 4 fixed 2026-09-25 (`outcome_resolver.py`), 25 open (2 of those, in `cs_ranker.py`/`online_learner.py`, are moot: both were unscheduled 2026-08-31, `9ceb4e72`; and the 6 swallowed queries checked in `ml_ensemble.py`/`cs_ranker.py`/`exit_policy.py`/`online_learner.py` all run cleanly on live Postgres — test the swallowed SQL through `db_compat` before assuming a handler hides a failure). **Method that found real bugs (AF-20260925-05): wrap the connection in a proxy whose `execute` records the exception then re-raises, call every public function against live Postgres, and list the recorded failures — 3 chatbot tools in `market_tool.py` were broken (`column "total_news" does not exist`, `column "stock_count" does not exist`, `model_registry.auc`/`accuracy` are really `cv_roc_auc`/`cv_accuracy`) while `tests/chatbot/` passed, because no test asserts a non-empty result against the real schema. Use `pg_stat_activity` with `query_start - backend_start` to tell your own fresh connection from a pooled service one before ever cancelling anything.** Grep-window context misleads here: a `try` whose body is only `json.loads` can sit right under a DB call in the enclosing loop; check `Try.body`, not the neighbouring lines.**), and every later statement on that connection dies with `current transaction is aborted`, naming a table that's perfectly fine. SQLite tolerates this (a failed statement is local there), which is why it survives — 5+ separate instances found in one day once someone checked. Fix at the source with `conn.rollback()` inside the `except` (only where the function owns its transaction — a shared helper can discard a caller's pending work). A generic backstop exists (`db_compat.ConnWrapper` rolls back before re-raising, gated on actually querying transaction status rather than inferring from the exception type) but does not restore data an earlier swallowed read should have returned. **Tell:** an error naming a table/column that demonstrably exists, or a "graceful" fallback returning empty instead of falling back — look for an earlier swallowed failure on the same connection.
- **A connection checked out once at the top of a long function and then left idle while a separate connection does 10+ minutes of real work can be closed server-side, and `pool_pre_ping` will not catch it** — pre_ping only validates a connection at POOL CHECKOUT, not while it sits checked-out-but-unused. Recurred twice (`strategy_optimizer.py` 2026-08-25/26, `backtest_optimizer.py` 2026-08-27, both fixed the same way): reconnect (`conn.close(); conn = connect()`) right before the gap's first post-loop use. **Tell:** `psycopg2.OperationalError: server closed the connection unexpectedly` on the FIRST statement after a long CPU-bound loop that used a different connection/handle, plus orphaned scratch rows from the prior crashed run (the crash lands after the loop's own work committed via its own connection, but before this function's own cleanup could run).
- **Recurrence of the entry directly below, 2026-09-17 (AF-20260917-19), and this one cost a
  subsystem: `db_compat.safe_alter(conn_or_none, ddl)` documented its first argument as "accepted
  for API compatibility, **ignored**" and always did `with get_engine().begin()`.** Three call
  sites pass a real connection precisely because they are altering a table they just created in
  the SAME still-open transaction. The private connection cannot see an uncommitted table, so the
  `ADD COLUMN`s failed with `relation does not exist`, the `except` swallowed them into a
  `print()`, and the caller committed a table missing three of its columns. `ml-daily-ops` then
  failed nightly on `column "direction" does not exist`.
  **What makes this the instructive one: that exact symptom had already been "fixed" on
  2026-09-04** — the double `ADD COLUMN IF NOT EXISTS IF NOT EXISTS` regex bug, in this same
  helper, with a careful comment naming `high_flyer_retrospective.py` as the discovering case.
  That fix was correct and it was not the whole bug. **When a symptom returns to a function you
  already fixed, the prior fix being right is not evidence that the cause is the same.** Fixed by
  honouring the argument when supplied (a psycopg2 cursor and a `ConnWrapper` both take a plain
  string; a raw SQLAlchemy `Connection` needs `text()`), which covers all three at-risk sites in
  one diff and leaves the 11 `None` callers untouched.

- **A stale `CREATE TABLE IF NOT EXISTS` body in application code silently UNDOES a migration the
  moment the table is recreated — and `pgmigrations` keeps saying the migration ran.** Same
  incident. `high_flyer_retrospective.py` still declared `date TEXT`; migrations `20260903150000`
  and `20260903150002` had converted both tables to native `DATE`. Because `CREATE TABLE IF NOT
  EXISTS` no-ops on an existing table, that stale body was invisible for as long as the table
  survived — and the instant the table was dropped and the script recreated it, the column came
  back TEXT with the migration ledger still recording the conversion as applied. **Tell:** any
  table whose DDL exists in BOTH a migration and an in-code `CREATE TABLE IF NOT EXISTS` — diff
  them, because only one of the two is ever exercised on a given run. This is the mirror image of
  measurement.md's "a migration's ledger row proves execution of *a* statement, not necessarily
  the one you meant": here the ledger row is honest about the past and wrong about the present.
  Verify a column's type through `information_schema`, never through `pgmigrations`.
  **RECURRED the next day (AF-20260918-05) and is now guarded:** `delivery_trend_fetcher.
  ensure_schema()` still declared `bulk_block_deals` without the `source` column and PK that
  migration `20260912120000` added -- a no-op against production, but a table its own upsert
  cannot write to on any fresh database. Found only because a live store test ran instead of
  skipping. Guarded by `src/server/tests/test_inline_ddl_pk_matches_schema.py`, which compares
  every in-code DDL's PRIMARY KEY to `db/schema.postgres.sql`. **Deliberately the PK, not the
  column list:** a full-column scan was measured first and flagged 42 blocks, mostly legitimate
  (`safe_alter` adding columns after the CREATE) -- an always-fires guard. The PK is what every
  `ON CONFLICT` target depends on; that scan flags the real defect and nothing else.

- **A function that takes a `conn` argument and then ignores it (opens its own connection/pool instead) silently defeats every caller's isolation** — including schema scoping in tests, which can make a "test" write directly into production. Grep any function whose signature takes `conn`/`con` for `get_engine()`/`connect()`/a module-level pool inside its own body.
- **Restricting a universe upstream re-tunes every absolute threshold downstream.** An engine fix that deflates one score can collapse actionable output under an unchanged floor (612→22 Buys, one incident). **A related, subtler cause: a multiplier whose INPUT is degenerate**, not the multiplier's own calibration — a crowding discount fired on 98.6% of the universe because 5 upstream factor columns were accidentally constant, and a uniform multiplier is invisible to every rank-based diagnostic since it can't change any ranking, only shift the population against absolute thresholds. **Two tells, either enough:** a gate/veto/discount firing on ~100% of its population carries zero information (check prevalence directly, don't assume miscalibration); a final blended score landing BELOW every component that fed it is not a weighted blend (grep for a `*=` applied after the blend). Measure the input's distribution before "fixing" the multiplier's threshold.
- **A shared flag column reset by one writer through an EXEMPTION list wipes every flag whose reason nobody added to the list.** `ohlcv_quality.flag_bad_prints` resets `stock_ohlcv.is_suspect` daily. It went stale three times: closed sessions (AF-20260912-19), bhavcopy ghost bars (CCAVENUE 2026-10-14), then the copied-session and unlisted-symbol reasons (AF-20261125-01, 2,118 phantom 2026-07-11 bars unflagged after the 2026-11-18 repair, as of 2026-11-25). Each time the repair's ledger row had been closed on a clean read-back the day it ran. **Reset by ownership instead:** the module's own flags (reason NULL) plus an explicit list of reasons it owns, so a missing entry leaves a bar flagged rather than wiping a flag. **Tell:** `suspect_reason` set while `is_suspect=0`, i.e. `GROUP BY suspect_reason, is_suspect`. Guarded by `test_ohlcv_quality.py` (an arbitrary reason must survive).
- **A cleanup keyed on a LABEL column misses every polluted row whose label another writer has since overwritten.** AF-20260930-01: a test wrote the sentinel `roc_auc=0.58 / directional_accuracy=0.55` into `dl_model_performance` under `model_version='lstm_v99'`; the 2026-09-10 cleanup deleted `WHERE model_version='lstm_v99'` and reported "genuine `current` series intact" — but the daily drift upsert (`ON CONFLICT … DO UPDATE SET model_version=excluded.model_version, drift_score=…`) had already relabelled 8 of those rows to `'current'` while leaving the fake metrics in place, and `dl.router.ts` (`getDLModelPerformance`, unfiltered) served them as history. **Select pollution by the polluted VALUE, not by a provenance column any upsert can rewrite**, and verify "after" with the value predicate returning 0. Tell: an upsert whose `DO UPDATE SET` touches the provenance column but not the payload columns.
- **A guard that keeps the stored rows on a bad download but lets the same download into the history table (2027-01-02, AF-20270102-06).** MoneyControl answered "success" with an empty list for 82 full lists on 2026-12-30. `looksLikeFailedScrape` kept the stored members, so the pages looked right, while `recordScreenerMembership` closed 27,701 memberships; the next day's good download stored 27,533 of them as new entries and `screener_bull_count` rose by half. The behaviour had been seen and kept two days earlier (AF-20261231-06), because nobody had measured what an emptied list does next. **Tell:** exits on one day and entries on the next are the same (list, stock) pairs.
- **A vendor's "success" stored under today's date while the answer carries its own, older date (2027-01-02, AF-20270102-08).** MoneyControl keeps answering for stocks it stopped updating. Of 2,626 codes asked on 2 January, 37 answers were older than the stock's last trade (most dated 2013-12-27) and two had a price of zero; all had been stored every evening as the day's quote. `lastupd` was in every answer and no code read it. "Older than today" would have been the wrong rule: 52 stocks that had not traded that day had correct quotes, some with an older date. AERONEU shows why comparing prices is not enough: its frozen 104.75 was within 0.2% of the real close on 1 January by chance.

## A predicate-wide write against a compressed hypertable, and a superseded number quoted as live (2026-11-23, AF-20261123-02/-02)

- 🤖 **An UPDATE against a compressed hypertable that is not keyed per row makes Timescale decompress
  every chunk the predicate might touch** — `"tuple decompression limit exceeded"` at 2.2M tuples on
  `stock_ohlcv`, and short of the limit it silently destroys the compression ratio of every chunk it
  touched until the next policy pass. `hypertable_safe_write.safe_keyed_update()` exists precisely for
  this and was documented as the rule, and `ohlcv_quality.py` still called it from ONE of four write
  sites: `flag_bad_prints`'s reset (`WHERE is_suspect=1 AND ...`, no key at all) ran at minimum daily
  from `outcome-resolver` and `ml-daily-ops`. **Prose did not hold here either — the correct helper
  sat 100 lines below the defect in the same file.** Fix shape: SELECT the `(symbol, date)` keys first,
  then write through `safe_keyed_update()`; a reset only ever touches already-flagged rows, so the keyed
  set is small. The compressed tables are `stock_ohlcv`, `intraday_ohlcv`, `feature_store`,
  `confluence_signals`. **Tell:** an `UPDATE <hypertable>` whose WHERE names neither a symbol nor a time
  column. Note `date::text=?`, `computed_at =` and `symbol IN (...)` are all correctly keyed — a check
  demanding a bare `col =` flags five healthy call sites (measured while writing this one).
  Automated: `check_predicate_wide_hypertable_update`; the four test-fixture hits are excluded because
  a throwaway schema builds these as plain uncompressed tables.
- 🤖 **A measurement a later re-check disproved, still quoted in a skill as a live edge.** The tier-1
  capitulation triple was the one setup here that had ever cleared a review (+0.53%/day, t=+3.61).
  The 2026-10-27 re-check (AF-20261026-73) found 2026 YTD negative, out-of-sample negative and no edge
  at all above ADTV ₹25cr, and recorded that in `trade-desk/references/edge-inventory.md` — but
  `trade-desk/SKILL.md` kept the old numbers for four weeks and annualized them to "[18%, 63%] excess",
  and `screener-combo-predictor/SKILL.md` still called it "the one surviving combination". **Docs are
  where this class hides: no test imports a skill, so nothing else can fail**, and the correction lived
  one directory away the whole time. Correcting the headline figure is not enough — grep every number
  derived from it (a sizing rule, an annualization, a "beat this" bar in another skill).
  Automated: `check_superseded_edge_quoted_as_live` (quoting the superseded figures requires citing the
  correction's ledger id).

## Provider identifiers, reverse maps and "the vendor is dead" (2026-09-12 pm2 warn/error sweep)

- **Admission and ids keyed on a ticker string lose a company the day NSE renames it, and a provider code proven by "same name" is not proven (2026-11-21, AF-20261120-07).** ICICIPRULI -> ICICILIFE restarted the per-symbol 60-session admission count, so a large insurer was missing from every ACTIVE read for four weeks (six more names the same way); carry sessions across NSE's `symbolchange.csv` (`reconcile_master(..., predecessors)`). 205 static-list provider ids were wrong (borrowed codes, DVR shares carrying the parent's ids, the NSE ticker typed in as the MoneyControl code): accept a code only when the vendor's own payload for that symbol carries NSE's ISIN, and keep every id family unique (`test_stocklist_provider_ids_unique.py`). **Tell:** a name with `nse_universe_history` rows under a new symbol and none in `nse_stocks`; `SELECT count(*), count(DISTINCT col)` on each id column. Same sweep: a backfill bound hard-coded to a date silently stops there (`mc_ohlcv_backfill.py` ended at 2026-07-13), and a split-adjusted vendor history can still miss a demerger (HEGAM x2.8, fake -63%), so diff every backfill against raw closes on the shared days; and a writer fix must scope the read side too (the exit UPDATE of `screener_appearances` was scoped while its entry snapshot was not, and the test only checked the line that had been edited).

- **Making a hidden provider failure exit non-zero is observability, not a completed fix.** A
  truthful red job is better than a false green one, but it still writes no data. Whenever a
  fetcher logs an HTTP/schema/empty-response failure, follow the mandatory endpoint-discovery
  sequence below, isolate request method/headers/parameters/TLS fingerprint, probe known sibling
  routes, and repair or replace the source where contracts are equivalent. Keep the non-zero
  verdict as a safety net after the root cause is fixed. If resolution requires declaring a
  vendor dead, changing the data contract, accepting a non-equivalent substitute, credentials,
  or another owner choice, ask the user with the route-by-route evidence instead of stopping at
  an alert or silently deleting the feed.

- **A wrapper around a vendor SDK does not inherit this repo's identifier discipline — check
  what identifier the wrapped library actually needs.** `finstack_cashflow_fetcher.py` called an
  MCP tool with the bare NSE symbol; finstack wraps `yfinance`, whose id for an NSE listing is
  `<symbol>.NS`. A bare Indian ticker does not merely miss on Yahoo — **it resolves to whichever
  US-listed company owns that ticker**. Measured 2026-09-12: `IEX` -> IDEX Corporation,
  `HAL` -> Halliburton, `CUB` -> Lionheart Holdings. 13 of 17 stored symbols held a foreign
  company's cash-flow statements, and ~2,000 others 404'd (AF-20260912-01). **Tell, and it was
  visible in the table for 11 days: a `currency` column reading USD for names that report in
  INR.** Whenever a fetcher goes through a wrapper/MCP server/SDK rather than a URL you can
  read, print the exact argument it sends and check it against `data-sources.md`'s provider-ID
  table. Also: **a docstring calling something "source honesty" is not evidence** — this one
  recorded `INFY returns 4 quarters (reported in USD)` as a documented quirk when it was the
  NYSE ADR.

- **RECURRED 2026-09-18 (AF-20260918-02), from the DATABASE side rather than `stocklist.json`,
  and this time on a Nifty 50 name.** Two live fetchers -- `eps_surprise_fetcher.py` and
  `mc_techscanner_fetcher.py` -- built `{row["mcsymbol"]: row["symbol"] for row in rows}` over
  `nse_stocks`. Measured: **2,340 rows carry an mcsymbol, only 2,274 codes are distinct, 62 codes
  map to more than one symbol** -- `KMF -> {KOTAK, KOTAKBANK, MAHINDRA}`,
  `TEL -> {TATAMOTORS, TMPV, TOUCHWOOD}`, `AI -> {AARTIIND, ARCHIDPLY}`. So MoneyControl's bulk
  earnings for Kotak Mahindra Bank could be written against Mahindra, silently.
  **The entry below was already in this file and the bug was still written twice**, which is the
  argument for fixing it somewhere a future caller cannot miss: it now lives in shared
  `src/server/mc_symbol_map.py` (`build_mc_to_symbol`, keeps singletons, drops and REPORTS
  ambiguous codes), not as a paragraph. Same reasoning as `db_compat.reconnect()` -- a guard
  re-typed per call site is a guard that will be missing from the next call site.
  **Tell, cheapest first:** `SELECT count(*), count(DISTINCT <code>) FROM <table>` -- if those two
  numbers differ, every dict comprehension over that column is lossy. Guarded by
  `test_mc_symbol_map.py`'s source-derived scan for `["mcsymbol"]:`.
  **RECURRED 2026-11-18 (AF-20261118-06) in four more writers the key scan could not see**:
  `{row[0]: row[1]}` after `SELECT mcsymbol, symbol` (corporate calendar), `r["mcsymbol"].strip().upper():`
  (price shockers), a loop assignment (chart patterns), and a fourth shape with no map at all:
  `mc_corporate_actions_fetcher` fetched once PER `(symbol, mcsymbol)`, so a shared code wrote one company's
  actions under both symbols. Damage: CHENNPETRO's dividend under MEDICO graded a stop-out +108%; Adani Power's
  1:5 split became an EMPOWER adjustment factor for the backtester. The scan now also flags any
  `SELECT mcsymbol, symbol FROM nse_stocks`. **Tell for the fan-out shape:** a per-symbol fetch keyed by a
  provider code; group the output by code and look for identical rows under two symbols. Clean by an
  independent authority (TEJ `api.tejhq.dev/v1/actions/{SYMBOL}`), deleting a copy only when the event is the
  sibling's; past TEJ's depth, Yahoo's split list on `<symbol>.NS` and `.BO` decides (it reaches 1991 for TMPV). **Never
  infer "not listed yet" from an NSE listing date or the first bar in our own tables**: renamed, BSE-first and relisted
  companies (TMPV, AEPL, SICALLOG, ASAHIINDIA) all postdate their real actions there; only a Yahoo first trade after its
  ~2002 coverage floor is evidence of a later first listing.
  **Better than all of that, found last: ask MoneyControl who owns the code.** `priceapi.moneycontrol.com/pricefeed/nse/
  equitycash/{code}` returns `NSEID` and `isinid`; MC codes are unique on MC's side, so a shared code in OUR master is
  our error and the ISIN match names the owner (52 of 52 resolved). Everything a writer fetched by that code is the
  owner's. A date match against another source is not ownership: +-7-day dividend matches had "confirmed" 297
  non-owner copies (same-season AGM dividends). **Root writer:** `resolveMoneycontrolSymbol` returned the first
  autosuggest hit when none carried the symbol ("best effort"), and `syncAllStockMappings` persisted it (fixed
  2026-11-18, plus a collision guard). Tell: `SELECT upper(trim(mcsymbol)) FROM nse_stocks WHERE status='ACTIVE'
  GROUP BY 1 HAVING count(DISTINCT symbol) > 1` must return 0.

- **A vendor field picked by a name that sounds right can hold a different quantity, and a fixture value that fits both hides it (2026-12-13, AF-20261212-10).** `tl_sector_map_fetcher` stored Trendlyne's `SR_Q` (the quarter's revenue, Rs cr) in `sales_yoy_q`; the growth field is `REV4Q_Q`. The unit test fed `SR_Q: 5.0`, which reads as a plausible growth percent, so it passed; the first real read showed TCS at +73188%, found only by reading the rendered member table, not by any green check. **Rule:** map every member column from the payload's own `tableHeaders` (`unique_name`, `name`, `unit`), and give each fixture field a magnitude that is wrong for every other candidate (revenue 73188.0 vs growth 11.2). **Tell:** a percent-labelled column whose max is in the thousands or whose values track company size (`mcap` rank order). Regression: `test_tl_sector_map_fetcher.py::test_members_resolve_through_isin_and_unlisted_names_keep_symbol_null` (red on `73188.0 == 11.2` before the fix).

- **A reverse map built from a provider-id column is ambiguous unless you prove the column is
  unique, and a dict comprehension silently resolves the ambiguity by file position.**
  `mcsymbol` in `stocklist.json` looks like a unique MoneyControl code and is not: **39 of 1,940
  codes map to more than one NSE symbol** — `API` -> {ASIANPAINT, AGROPHOS}, `LC03` -> {LUPIN,
  LAXMICOT}, `CI29` -> {COALINDIA, COMPINFO}, `TEL` -> {TMPV, TOUCHWOOD}. `{e['mcsymbol']:
  e['symbol'] for e in entries}` keeps whichever entry came LAST, so a real institutional deal in
  Asian Paints would be booked against Agrophos with no error anywhere. **Build the map as
  `code -> set(symbols)` and keep only the singletons**, dropping ambiguous codes the way the
  ISIN issuer-prefix resolver does (`ml-model-bugs.md`) — never guessing is the rule, and
  "whichever one the file listed last" is a guess. **Tell:** any `{x[k]: x[v] for x in ...}` over
  a provider-id field; assert `len(by_code) == len(map)` or print the difference.

- **A retired symbol left in the universe master reads as "this stock has no data" rather than
  "we are asking for the wrong ticker".** `TATAMOTORS` had **zero `stock_ohlcv` rows ever** while
  `TMPV` — the renamed PV entity that kept ISIN `INE155A01022` — had 1,417. `nseStocks.ts`
  already knew TMPV and 101 tables already held TMPV rows; only the provider-mapping master was
  stale (AF-20260912-10). **RENAME the entry, never delete it** — deleting drops the row's 7
  provider mappings with it. And **verify each provider id individually rather than assuming
  they all moved**: here MoneyControl `sc_id`, Trendlyne `tlid`, Tickertape `sid` and MarketsMojo
  `stockid` all carried over unchanged and only `tlname` changed. **Tell:** a symbol in
  `stocklist.json` with zero rows in `stock_ohlcv`; cross-check against `nseStocks.ts` and
  against the ISIN before believing the stock is untraded.

- **Adding a token to a request can LOWER your access, so isolate headers one at a time before
  concluding a route needs auth.** `fetch_niftytrader()` opened with `if not bearer: return []`
  on the strength of an in-code comment asserting the route "401s unconditionally now, even with
  a valid token". Measured route-by-route: **`sec-fetch-*` + token -> 200; `sec-fetch-*` with NO
  token -> 200 (identical bytes); token WITHOUT `sec-fetch-*` -> 403; neither -> 403.** The
  `sec-fetch-site/mode/dest` trio was the discriminator and the token was irrelevant, so the
  guard converted any future token lapse into silent zero rows from a fully-open endpoint
  (AF-20260912-09). This is `data-sources.md`'s "determine the MINIMUM the new call needs",
  applied to a route already believed understood — **re-derive it rather than trusting the
  comment, including a comment written by a previous careful session.**

- **Before asking the user for a vendor capture, query the 3,000+ endpoint discovery registry
  and check repo alternates — the answer is often already cataloged or integrated.** Prompted by
  the user on 2026-09-12 and codified 2026-09-13: a sweep resolved two of three "dead vendor" gaps
  with no ask at all: NSE bulk-deals was covered by MoneyControl `deals/list` (200, carries `deal_type: bulk`)
  **and NSE's own `/api/block-deal` still returned 200 — only the bulk route retired**; movers were covered by
  `frapi.marketsmojo.com/market_Gainersloser/getData` (200, already wired as `MOJO_MOVERS_URL`)
  plus MC `price-shockers` and NT's EOD screener. Only ET was genuinely unreachable
  (host-wide 503 `DNS failure`, unchanged under chrome/chrome124/safari17_0 impersonation, so not
  a fingerprint block; **re-probed 2026-09-13: `screener.indiatimes.com` screener POST is back —
  200, 167 records** — so recheck before treating ET as down).
  **Mandatory Sequence whenever an endpoint fails or a new source is needed:**
  1. Query `market_endpoint_registry` in PostgreSQL (`bharat_intel` on `:5433`; `is_working` means HTTP 200, not data; views `v_working_market_endpoints`, `v_stock_screeners`, `v_fno_endpoints`).
  2. Check the configured target's `url_endpoints` via `python -m url_explorer.ingest --find-alternates "<targets>" --exclude <failing-host>`; recorded discovery is not current source health.
  3. If present, inspect the optional local raw URL corpus `urls_v2.db` (gitignored and absent from fresh checkouts). With full Git history, the deleted flat list is available via `git show c2ceae0e^:unique_urls.txt`; inspect `DATA_FETCHING_GUIDE.md` for proven headers/payloads.
  4. Grep the repo for sibling endpoints and probe each route by route.
  5. **THEN ask**, with the per-route breakdown. Asking first is cheap, but reporting "vendors are dead" when active endpoints exist in the 3,000+ registry or in-tree is a documented failure mode.


- **A vendor payload can be byte-identical for two different query params — check before relying
  on the split.** MarketsMojo's movers endpoint returned the same 181,942 bytes for
  `type=gainer` and `type=loser`, both keyed `"losers"`. The param looks ignored and the body
  appears to carry both sides.

## Write amplification & memory on the hot paths (2026-09-11 performance sweep)

- **`CASE WHEN date >= floor THEN new ELSE col END ... WHERE symbol = ?` rewrites the symbol's
  WHOLE history to change one row.** For every older row the SET is `col = col`, but Postgres
  still writes a new tuple. Measured on `mc_pricefeed_fetcher`'s statement over the live
  universe: 115,629 tuples / 216MB WAL per run unbounded vs 2,535 / 6MB with `AND date >= floor`
  in the WHERE — identical data, and nine fetchers had this shape (~2GB WAL/night on a 362MB
  table). Bound the WHERE with the SAME floor (the lower one if a statement uses two). An
  `ELSE NULL` statement is NOT this class — bounding it changes what it writes. 🤖-adjacent:
  `src/server/tests/test_case_update_date_bounded.py` scans every such statement.
- **An `ELSE col` recompute over all history writes rows whose value didn't change.**
  `ml_calibration.py` re-fit and rewrote all 115,284 scored rows nightly; only 31.6% changed.
  Compare against the stored value and send the changes (`xmin` is the test observable: any
  UPDATE, even to an identical value, gives the row a new one).
- **One network round trip per row is the default for `executemany` through db_compat** —
  SQLAlchemy's psycopg2 dialect falls through to `cursor.executemany` for `text()`. Batched
  (`db_compat.executemany_batched`) a 14k-row upsert went 10.9s → 1.7s. It is opt-in, NOT an
  engine-wide `executemany_mode='values_plus_batch'`, because batching makes `rowcount` report only
  the LAST statement (1 instead of 14,000) and `analyst_revision.py`'s `n == 0` "matched nothing"
  guard reads it. Use the helper only where the caller ignores the count.
- **`conn.execute(...).fetchall()` on a multi-million-row read builds a dict-subclass `Row` per
  row.** 2.7M `stock_ohlcv` rows: 2,280MB peak Python heap vs 380MB streamed as tuples via
  `db_compat.iter_rows`. When you add streaming, set `stream_results` on the STATEMENT:
  `Connection.execution_options()` mutates a SQLAlchemy 2.0 connection in place, turning every
  later statement into a server-side cursor (`DECLARE ... CURSOR FOR INSERT` → syntax error).
- **A memo cache keyed on generated SQL is a leak.** `translateSql`'s cache assumed static
  call-site SQL, but `bulkUpsert` builds a new string per chunk row count: ~2.7MB retained per
  30-column entry, never evicted. Size-capped and entry-capped since; the same audit applies to
  any cache keyed on a string that embeds a variable-length list.
- **`date::text >= date('now', ...)` on a native DATE column defeats the index and, on a
  hypertable, chunk exclusion.** `stock_ohlcv`'s freshness check: 1,220ms / 42 chunks scanned vs
  207ms / 40 excluded, every 15 minutes. Compare DATE to DATE (`col >= current_date - N`) after
  verifying the column type. 🤖-adjacent for dataQualityChecks.ts via
  `dataQualityChecksSargable.test.ts`.
- **Two `registerRepeatableJob()` calls on one queue delete each other's schedule on every boot**
  — it clears EVERY repeatable on its queue before adding its own. The nightly job digest had not
  fired on its cron since a morning digest was added to its queue (2026-09-02); it only ran as a
  boot-time catch-up. 🤖-adjacent: `repeatableQueuesUnique.test.ts`.
- **A status string invented in application code can pass tests while violating the live CHECK
  constraint when the checked-in schema snapshot omitted that constraint.** 2026-10-14:
  `decision_outcome_resolver.py` wrote `excluded`, while the migration/live table had always
  allowed only `pending|resolved|invalid`; the test schema omitted the CHECK, so its suspect-bar
  case asserted the invalid value as if it were a contract. Keep the canonical database enum in
  code and in `db/schema.postgres.sql`, then make the real-Postgres negative path exercise the
  constrained value. **Tell:** `CheckViolation` on the first genuinely malformed/quarantined row
  after months of green normal-path runs. AF-20261014-11.

## Identity and price-basis defects found by the 2026-10-15 systems audit

- **A corporate action with no clean ratio is rejected by a detector that "reports rather than guesses",
  and nothing consumes the report, so the ex-date stays a -60..-91% return forever.** Demergers,
  capital reductions and ratio-less splits arrive from the NSE feed as `OTHER`/`SPLIT` with `ratio=NULL`
  (the `subject` text is not stored), `ohlcv_adjust` rejects them as `not_a_clean_ratio`, and
  `repair_unadjusted_splits` only applies existing factors: BHAGYANGR 10-08 (-91%), VERANDA 10-06 (-86%),
  HEG 09-07 (-63%), TEMBO 08-05 (-89%). **Tell:** `SELECT ... WHERE abs(close/lag(close)-1) > 0.35 AND
  is_suspect = 0` joined to `corporate_actions` on the ex-date window; any row with an `OTHER`/NULL-ratio
  action is this class. Fixed by `promote_declared_seams` (declared action within 3 days + move beyond the
  20% band + whole session on the new level + level persists): the observed ratio assumes a zero market
  move on the ex-date, an error of a few percent against one of 60-90%. A bad print that reverts (CCAVENUE)
  is never promoted. AF-20261015-07.
- **A symbol that is priced but not LISTED is a duplicate entity, not a stock.** Thirteen retired aliases or
  phantoms (INDUSIND, LARSEN, MAHINDRA, KOTAK, NESTLE, TATAMOTORS, CHOLAFINSV, ...) had Yahoo bars, so they
  passed the "in master and priced" filter and were ranked beside the real listing with a different verdict
  (INDUSIND Hold 42 vs INDUSINDBK Sell 23). CHOLAFINSV is CHOLAFIN's bars under a phantom "Chola Insurance"
  row carrying 3M India's ISIN. **Tell:** `nse_stocks` symbols with no `nse_universe_history` row in 45 days
  while `stock_ohlcv` has bars; `GROUP BY isin HAVING count(*) > 1`. The ranker now requires an exchange row
  (fail-open on an empty table). AF-20261015-12.
- **Float32 where the identifier of a price lives.** `nse_universe_history` stores prices and volume as
  REAL; `ohlcv_adjust` reads seam ratios at 7 significant digits and volume above 2^24 is rounded. Calendar-
  blocked (compressed hypertable rewrite). AF-20261015-13.


## A vendor's empty slot stored as a price of 0 (2026-12-21, AF-20261221-05)

- **`outcome IN ('WIN','LOSS','NEUTRAL')` on `signal_outcomes` drops every trade that hit its stop.** They are stored as `STOP_LOSS`;
  seven readers left them out, so a pattern's win rate read up to 4.5 points high (AF-20261227-11). `recommendation_log` has no such
  value. Test: `stoppedOutTradesCounted.test.ts`.
- **A writer that stores what the vendor sends turns an empty slot into a 100% fall.** 1,767 15m bars priced 0 booked STOP_LOSS and a -100% excursion on about 6,000 graded outcomes while every freshness check stayed green. Filter at the SHARED upsert (a second writer calls it directly, skipping the parser) and in the reader that grades, because stored rows outlive the writer fix. **Tell:** `min(low) <= 0` on a price table, or an excursion column at -100. On a Sell signal the same zero reads as exactly +100% and a WIN, so check both directions (2,436 such rows).
- **A vendor volume below 0 makes every running total after it wrong, and storing it as empty is not enough (2027-01-01, AF-20270101-10).** MoneyControl
  sent every opening bar of the day negative (BEL -2,243,757). The running total crossed zero at 14:00 and a VWAP of 444.49 was stored under a day's high of
  405.75. The ranker already skipped volumes of 0 or less, so an empty value would have left its score just as wrong: it needs the volume from another source.
  The evening check would have passed the day too, since the other bars held 87% of the shares. Past sessions looked clean only because that check had replaced them.

## Price-derived factor tables and their cleanups (2026-11-15, AF-20261112-12)

- **A table of adjustment factors derived from prices re-creates its own errors, so cleaning rows without guarding the writer is undone by the next weekly run.** `ohlcv_adjust.scan()` persisted every detected seam: circuit-band days (a gap-up that runs to the +20% limit reads as 7:6; 59 rows), listing days (an IPO's prev_close is the ISSUE price: INTERARCH 1.4286, NAZARA 1.8, UTKARSHBNK 1.6), MoneyControl actions the price never made (19 rows, LAGNAM 0.1), and its upsert overwrote rows from authoritative sources. **Tell:** a factor in 0.75 to 1.25 with no `corporate_actions` row within 5 days; a factor on a symbol's FIRST row after the table starts. **After any cleanup, run the producer read-only and diff what it would insert against what you deleted** (`scan(conn, persist=False)`): that is how the listing-day rows were found, a review of the deleted rows alone did not show them. Guards: `BAND`/`_declared_near`, the first-row rule and the `source = 'bhavcopy_prev_close'` overwrite predicate in `ohlcv_adjust.py`, `_price_contradicts` for MoneyControl rows; tests `test_ohlcv_adjust_band_guard.py`.
- **Judging production prices against raw x OUR factor table is circular: when they disagree either side can be wrong.** The 2026-11-14 reading "10 symbols sit one factor too low" was backwards; TEJ (`api.tejhq.dev/v1/actions/{SYMBOL}`) and the NSE `corporateActions` API (index=equities and index=sme) showed the prices were right and the table rows were wrong. Use an independent authority before repairing prices. NSE's MCP `get_corporate_actions` answered "could not be fetched" for every symbol on 2026-11-15, so keep the direct API as the fallback.
- **A review label with a tolerance can mislabel a real row; list the outliers by magnitude before applying a delete set.** VERTOZ 2025-07-11 (x10) was labelled SPURIOUS_NO_JUMP although its raw close jumped 7.2x (a consolidation TEJ dates 16 days earlier, on a BE-series symbol); every other row in that class had a jump between 0.93 and 1.14. It was caught by reading the numbers after the apply and restored from the rollback CSV. A bulk delete that carries a rollback file is recoverable; one that does not is not.
- **A factor inferred from `PREV_CLOSE` against "the previous stored bar" turns every hole in the bar table into a corporate action (2026-12-04, AF-20261203-14).** A share-of-names guard catches only a whole missing session; one stock missing one bar slips under it (149 of 155 surviving rows). Require the previous bar to be the previous trading session, per instrument. **Tell:** inferred factors sitting on circuit-band values (0.95, 1.05); a prior bar several sessions old. Sibling (AF-20261204-01): NSE's PR file abbreviates (`FVSPLT`, `SPLT`), and a plausibility flag computed from the same unadjusted `PREV_CLOSE` can veto the evidence that would adjust it. Test a parser on strings copied from the stored rows, not ones written for the test.


## Grading across two price bases and many horizons (2026-11-18, AF-20261118-04/-05/-07)

- **Levels published on one basis graded against bars on another.** `recommendation_log` stores entry, stop and target as published (raw at publication); `stock_ohlcv` is back-adjusted for splits, bonuses and demergers; `intraday_ohlcv` is never adjusted. The resolver rescaled levels only for an in-window split, so any later adjustment (BHAGYANGR's demerger) graded a raw entry against adjusted bars (+1,102%), and raw intraday bars on a back-adjusted symbol did the same (+549%). **Rule:** derive the basis from the last clean daily close on or before the signal date (not the signal date itself: a holiday-dated signal has no bar), rescale every level when it deviates past `BASIS_SEAM_MIN`, and use intraday bars only when the basis is 1.0. Both resolver paths now share this (`outcome_resolver.py`). **Tell:** a WIN mean far above the median, or LOSS rows with a positive return; read a regrade's distribution before closing it.
- **A raw table refilled from a vendor that re-adjusts its history stops being raw (2026-12-11, AF-20261211-01).** MoneyControl back-adjusts 15m bars after a split and `countback` returns weeks per call, so `intraday_ohlcv`'s `ON CONFLICT DO UPDATE` rewrote already-stored sessions on the new basis and filled their missing slots on it: about 20 symbols since 2026-09, 9 fake +45..+91% outcome grades. A writer of a raw series must not rewrite or extend a past session it already holds (`intraday_fetcher._UPSERT`, `_without_new_bars_on_stored_past_sessions`). **Tell:** one day's 15m closes spanning a 0.1/0.2/0.5 ratio, or a day whose bars all sit at the factor times the exchange's raw close (`nse_universe_history`).
- **One run-level eligibility cutoff over rows that carry their own horizon.** The horizon-1 run selected every PENDING row dated before yesterday and graded 5- and 15-session rows on one bar, then marked them resolved forever (8,762 rows). Select per row on the row's own `horizon_days` (CASE over the distinct horizons). Same family as AF-20261001-40 (exit_labeler partial window).
- **A provider's dividend "amount" can be percent of face or another company's payout.** MEDICO "54" on a Rs 48 stock was CHENNPETRO's dividend under a shared MoneyControl code. `_dividend_pct` ignores any amount above 20% of entry and logs it. The source fix is the ownership check in `mc_symbol_map` (provider-identifier section above).
- **One thin session blanks every rolling window (2026-11-29, AF-20261129-01/02).** A date x symbol pivot gives each symbol missing that day a NaN, and `rolling(n)` then stays empty for n sessions: 147 Muhurat bars cut breadth to 2 names and breakout features to a fraction. **Tell:** a cross-sectional average pinned at a round number, or names-with-a-value collapsing on one date.
- **A top-up `--days N` upsert overwrites older history with NULL inside its warm-up window (2026-11-29, AF-20261129-03).** Running `market_breadth.py --days 420` recomputes rolling indicators whose 200-day warm-up leaves the oldest ~200 days of the slice as NULL, then upserts them over valid historical rows (`pct_above_200dma` dropped to 97/248 rows in 2025 and 84/224 in 2026). **Rule:** preserve existing non-null values (`COALESCE(EXCLUDED.col, tbl.col)`) or filter the upsert to dates past the warm-up window. **Recurred twice (2026-12-27, AF-20261227-15/-16):** `feature_engineering.py` blanked a year of 200- and 252-day columns, one more day each night, and `global_macro_fetcher.py` blanked its own first returns. A rolling job must READ its longest window before the first row it WRITES.
- **A ratio over a rolling average that can be 0 stores Infinity (2026-12-27, AF-20261227-20).** Null checks do not see it; three index cells stopped two trainings nine days later. Divide by `avg.where(avg > 0)`.
- **A capture change stores old facts as new (2026-12-27, AF-20261227-17).** Reading whole lists instead of the first 100 rows stamped 72,955 old memberships with that day's date, and a feature that counts recent entries read it as a signal. **Rule:** when a sync's coverage changes, backdate or exclude the first full read in every reader of the entry date.
- **F&O continuous trading ends at 15:15 IST since 2026-08-03 (closing auction session, AF-20261130-03).** MoneyControl 5m bars for F&O stocks have no 15:20/15:25 bar from 2026-08-03 (a 15:30 bar carries the auction), while non-F&O names still trade to 15:30; further changes are reported from 2026-12-07. Any intraday cutoff, `NSE_CLOSE_MINUTES_IST = 15:30` assumption, or last-bar check must account for F&O vs non-F&O and which side of 2026-08-03 / 2026-12-07 a window falls on (impact still under `EVIDENCE` review; recheck 2026-12-07).

## A provider's code served under `symbol`; a short company name matching inside a longer one (2026-11-30, AF-20261130-04)

- **A parser that puts a provider id in a field called `symbol` fails silently and sometimes plausibly.** MoneyControl codes spell other companies' NSE symbols (BEL is BLS E-Services, BSE is Reliance Infra), so the link opens a real stock. Map server-side with the `MC_TO_SYMBOL_SQL` rule, keep the code as `scId`, emit no symbol when unmapped.
- **Name matching must claim the words it matches, longest first.** "L&T Finance" is not also L&T, "Union Bank of India" not also Bank of India. A one-word company name that is ordinary prose (`take`) tags nothing and is no evidence of relevance.
- **A one-off cleanup of a dual write must handle both tables, and a divergence between them does not say which side is wrong.** `persistNewsRows` writes `news_sentiment_items` and `news_articles` together. On 11-30, 1,030 rows had tags only in `news_articles`: the guard's own rule rejected 395 and supported 635. Test each side against the rule before copying one onto the other.
- **A job that nothing schedules is a standing gap, not a one-time backfill.** `sync_mc_scid_map.py` filled missing `mcsymbol`s only when run by hand; every newly admitted listing stayed blank.
- **A cleanup script's safeguards can be dead and nothing says so: test the test on a known positive before writing production rows.** The AF-20261130-04 news repair was written through a shell heredoc; the backslashes in `'\b'` regexes were halved on the way, and in a TypeScript string `\b` is a backspace, so the literal-ticker and first-word-name tests never matched and the first apply over-removed tags (304 instead of 221) and under-restored. It was caught only by reading titles by full id, not 5-character id prefixes, which collide. Fix: build regex with `String.fromCharCode(92)` or write the file with the Edit tool, assert the guard accepts a sentence that must pass (`'Why Lodha, Oberoi Realty'` must match LODHA) before any write, save the original values first, and read the written rows back against the plan.
