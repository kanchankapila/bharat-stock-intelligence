---
paths:
  - "src/server/**/*.py"
  - "scripts/**/*.py"
  - "**/*.sql"
  - "migrations/**"
  - "db/**"
  - "src/server/{dbAsync,pgClient,sqlTranslate,stockMapping}.ts"
  - "src/server/routers/**"
  - "src/data/**"
  - "src/server/**/*{Service,service}.ts"
---
# Data-layer bug classes: dates, NaN, SQL dialect, writes & keys, provider ids

This is the checklist: one line per bug class, each of which has recurred here. The incident behind a line (evidence, exact fix, traps)
is in `docs/rules-history/bugs-data-layer.md`: grep that file for the first words of the line, or its section heading; never load it whole. **🤖** = enforced by `scripts/check_recurring_bugs.py`.

## Dates & scheduling

- `date.today()` / `datetime.now()` as an **exact-match write target** (`WHERE date = ?`): Post-close jobs now finish after midnight IST, so "today" resolves to a day with no grid row → UPDATE matches 0 rows, silently.
- A row keyed by the WALL-CLOCK date (`new Date().toISOString().slice(0,10)`, `date.today()`) but computed from stored data that lags it: The data's own date and the row's date disagree whenever the producer runs before that day's data lands. Date a row by the data it was computed from (`resolveScanDate`/`latestBarDate`, Python `logical_write_floor()`).
- A LIVE vendor value stored on the `logical_write_floor()` row: The floor stays on session T until T+1's bars load (about 16:20), so a daytime run puts T+1's price on T's row: look-ahead in training data, a stand-in model IC of 0.095 that was really about 0.
- 🤖 `date.today()` anchoring a `CASE WHEN date >= x ELSE NULL` guard: On any weekend/holiday the anchor matches nothing and the `ELSE` **nulls the column's entire history**. Anchor to `MAX(date) FROM stock_ohlcv`.
- Raw `daysStale()` on a freshness check: Monday morning reads Friday data as 3 days stale. Use `tradingDaysStale()`.
- Hand-rolled "step back N weekdays": Skips no holidays, so `--days 90` covers 87 sessions.
- 🤖 `date.today() - timedelta(days=N)` as a **read** cutoff, N<=4, over a trading-day table: A Fri->Mon gap is 3 calendar days, a long weekend 4 — the window can contain NO trading session, so the read returns `{}` and the caller silently degrades instead of erroring.
- 🤖 A job time typed anywhere but `src/server/jobSchedules.ts`: Drifts from the real registration → phantom "late"/"stale" alerts forever.
- A newest-first `ORDER BY date DESC LIMIT n` work batch whose eligibility cutoff is `date.today() - h`: Rows whose input does not exist yet (exit bar, next session) qualify, come back PENDING, and occupy the whole batch every run — older workable rows starve permanently once one day's volume exceeds `n`. Anchor the cutoff to the data (`logical_write_floor() - h`), not the calendar.
- A coverage/completeness **ratio** computed over a window that includes **today**: Same root cause as `daysStale()` above, different shape: if today's rows are written by one job and enriched by a later one, a same-day denominator reads as a false collapse for the whole gap between the two jobs, every weekday. Measure the ratio over the most recently completed day (`date = MAX(date) WHERE date < today`), not "last N days" inclusive of today.
- **A test that computes its fixture from `date.today()` at MODULE IMPORT and asserts on a `date.today()`-dependent result at RUN time fails only when the suite crosses midnight.** Fix shape: pin BOTH sides: Anchor the fixture to a fixed date and inject that same date into the module under test, so import time and assert time cannot disagree.

## NaN & null

- **Empty cohorts still need their schema.** AF-20261208-16: assigning an empty list to a session column inferred float dtype, so the shared report's Timestamp cutoff crashed. Test the actual empty producer-to-reader path as well as a populated control; do not lower eligibility or manufacture observations to avoid no-data.
- A gate written as `if corr < MIN: skip`: **NaN compares False**, so a constant or empty input passes the gate and yields a confident wrong figure instead of a blank (2026-11-03, `accuracy_shadow_arms.py`, found only in the whole-branch review). Write `if not (corr >= MIN)`.
- A boolean label built as `(ret > 0).astype(int)` from a forward return: The same NaN-compares-False rule in label form: every row whose window has not closed is stored as 0 ("went down").
- `float(x or 0)` / `int(x or 0)` on a model-output column: **NaN is truthy** — `nan or 0` is `nan`.
- 🤖 `x != x` to detect NaN in Postgres: Postgres defines `NaN = NaN` as TRUE for total btree ordering.
- A NaN-detection test on SQLite (history: SQLite removed 2026-08-19): SQLite coerced NaN to NULL on insert, so the test passed against unfixed code. Use a throwaway Postgres schema.
- `ORDER BY col DESC` with possible NaN: Postgres sorts NaN **highest** — NaN rows rank #1.
- Fixing NaN at the source: Does **not** clean rows the bug already wrote.
- **`pd.DataFrame(rows_of_dicts)` converts Python `None` to `NaN` in any column that also holds a real float — so an `if x is None` guard downstream can never fire, and the NaN then reaches the database.** Tell: any `pd.DataFrame(...)` built from dicts that may contain `None`, whose values are later tested with `is None` or passed to `executemany`.

## Fresh but meaningless: a feature that is written daily and wrong (2026-10-08)

- **A forward-fill or default that turns a point-in-time countdown or flag into a standing state.** Check by recomputing the value from its source table, not by counting rows.
- **A latest-day join on `MAX(date)` over a table that is written in partial scans.** Return and display the feature snapshot date so an older complete grid is not mistaken for a current quote.
- **`mcsymbol` joins in SQL form.** The dict-comprehension guard misses `JOIN nse_stocks ns ON ns.mcsymbol = ...`; use `MC_TO_SYMBOL_SQL`.
- **`pd.DataFrame(rows, columns=[...])` where `rows` are dict rows**
- **A fix applied to a component no route imports.** Grep the import before editing a UI file.
- **A warm-up-zero-filled indicator column is 100% non-null, so no non-null-share test can see it.** Read `deep_panel.column_zero_shares()` and `FAKE_ZERO_COLUMNS`; compare the zero share with a companion column that is genuinely NULL in warm-up. Store NULL, not 0.

## SQL dialect (`db_compat` / `sqlTranslate`)

- 🤖 Raw `%s` placeholders in a Postgres branch: Bypasses `translate()`, which expects `?`.
- `?::timestamptz` (a cast glued to a placeholder) through `db_compat`: Translates to `:p0::timestamptz`, which SQLAlchemy does not bind: syntax error at run time, and a unit test of the pure function never runs the query.
- Multi-word casts (`::double precision`): History: `stripPgCasts` only matched single-token type names and left a dangling ` precision` on the SQLite path.
- `STDDEV`, `DISTINCT ON`, `NOW()`, `ANY(ARRAY[])`: History: these failed on the SQLite fallback, and the caller silently got `{}`.
- `pd.read_sql(raw_string, conn)` containing a literal `%`: Different execution path from `db_compat`; the `%` is read as a param marker.
- `CREATE TABLE IF NOT EXISTS` after adding a column: No-ops on an existing table.
- A column type assumed from `db.ts`: `db.ts` is deleted (`a2a20d2`, 2026-08-16) — schema-of-record is `db/schema.postgres.sql` (`npm run schema:regen`); live Postgres has native `DATE`/`TIMESTAMPTZ` columns your SQLite-heritage intuition will get wrong.
- A bulk `unnest($1::text[], ...)` insert with one array-*typed* column alongside scalar-array columns: `unnest()` flattens **every** dimension of a multidimensional array argument — an array-typed column (e.g. Pass the array column as `jsonb[]` instead (a scalar type for a 1-D array parameter) and reconstitute inside the `SELECT` with `ARRAY(SELECT jsonb_array_elements_text(col))`.

## Writes & keys

- **A year-on-year pair built from a one-row-per-period dedupe compares consolidated with standalone (2026-12-03, AF-20261203-08).** Tell: `drop_duplicates(['symbol','period_end'])` ahead of a prior-year merge.
- **A one-shot script calling `openRun` must seed its own `job_definition` row first**
- **Any table written as "today's full recomputation" needs a purge of rows the run did not produce**
- **A backfill loop that gates re-selection on one of several columns it fills**
- **A guard that keeps the stored rows on a bad download but lets the same download into the history table.** An empty answer for a full list is a vendor fault or a real change depending on the vendor: measure whether the same members are back the next day, per vendor and list size (AF-20270102-06).
- **A vendor's "success" stored under today's date while the answer carries its own, older date that no code reads.** Compare it with the stock's last session in `nse_universe_history`, not with today, and refuse before the first write: `vendor_check.refusal` (AF-20270102-09).
- **A provider-issued id needs the provider in the PK.** (4 recurrences — see `data-sources.md`.)
- **`CASE WHEN date >= floor THEN <new value> ELSE NULL END` re-nulls every historical row on every run, because the floor advances daily.** Use `ELSE col`, inside a bounded WHERE. Tell: repeated `success` in `job_run_history` while only the newest date is populated.
- 🤖 **A job whose skip path falls through to the same "completed/success" handler as a real run will erase that day's failures.**
- **A lateness/deadline branch anchored on the CURRENT cadence boundary can never fire, for any input** Anchor on the most recent boundary whose grace has already expired.
- **A "don't queue a duplicate catch-up" guard matching on `data.isCatchup` alone doesn't recognize the job's own currently-active legitimate run** Match a currently-`active` job of the same name regardless of `isCatchup`, not just the marker field.
- **A fetcher failing most requests despite correct headers, sane rate limiting, and an intact request-count allowance may be blocked on TLS fingerprint (JA3), not content or rate.**
- **`dict.get(key, default)` returns the default only when the key is MISSING, not when it's present with an explicit `null`.**
- **An import-time environment variable set inside a function is set too late.**
- **A monkeypatched stub whose signature is hand-copied from the real function is a second declaration of the same interface that nothing keeps honest.**
- **A freshness monitor probing a job's OUTPUT TABLE reports a gated job as "stale" every time the gate correctly rejects.**
- **A data-quality check that fires on a bare `count > 0` will fail on correct data.** Compare a SHARE of rows against a floor sized to the real defect's magnitude.
- **A column referenced in SQL that doesn't exist** nulls not just its own output but potentially the WHOLE batched `SELECT` it sits in (Postgres aborts the entire statement on `UndefinedColumn`), and if that's wrapped in a blanket `except: pass`, it does so silently.
- **`except Exception: pass` around a failed statement does NOT contain the failure on Postgres — it aborts the WHOLE transaction** Tell: an error naming a table/column that demonstrably exists, or a "graceful" fallback returning empty instead of falling back — look for an earlier swallowed failure on the same connection.
- **A connection checked out once at the top of a long function and then left idle while a separate connection does 10+ minutes of real work can be closed server-side, and `pool_pre_ping` will not catch it** Tell: `psycopg2.OperationalError: server closed the connection unexpectedly` on the FIRST statement after a long CPU-bound loop that used a different connection/handle, plus orphaned scratch rows from the …
- **A helper that accepts a `conn` and ignores it cannot see that transaction's uncommitted table (`db_compat.safe_alter`, AF-20260917-19): the `ADD COLUMN`s failed, were swallowed, and the table was committed without them.** Honour the argument. When a symptom returns to a function already fixed, look for a second cause.
- **A stale `CREATE TABLE IF NOT EXISTS` body in application code silently UNDOES a migration the moment the table is recreated — and `pgmigrations` keeps saying the migration ran.** Tell: any table whose DDL exists in BOTH a migration and an in-code `CREATE TABLE IF NOT EXISTS` — diff them, because only one of the two is ever exercised on a given run.
- **A function that takes a `conn` argument and then ignores it (opens its own connection/pool instead) silently defeats every caller's isolation** Grep any function whose signature takes `conn`/`con` for `get_engine()`/`connect()`/a module-level pool inside its own body.
- **Restricting a universe upstream re-tunes every absolute threshold downstream.** Measure the input's distribution before "fixing" the multiplier's threshold.
- **A shared flag column reset by one writer through an EXEMPTION list wipes every flag whose reason nobody added to the list.** Tell: `suspect_reason` set while `is_suspect=0`, i.e.
- **A cleanup keyed on a LABEL column misses every polluted row whose label another writer has since overwritten.**

## A predicate-wide write against a compressed hypertable, and a superseded number quoted as live (2026-11-23, AF-20261123-02/-02)

- 🤖 **An UPDATE against a compressed hypertable that is not keyed per row makes Timescale decompress every chunk the predicate might touch** Tell: an `UPDATE <hypertable>` whose WHERE names neither a symbol nor a time column.
- 🤖 **A measurement a later re-check disproved, still quoted in a skill as a live edge.**

## Provider identifiers, reverse maps and "the vendor is dead" (2026-09-12 pm2 warn/error sweep)

- **Admission and ids keyed on a ticker string lose a company the day NSE renames it, and a provider code proven by "same name" is not proven (2026-11-21, AF-20261120-07).** Tell: a name with `nse_universe_history` rows under a new symbol and none in `nse_stocks`; `SELECT count(*), count(DISTINCT col)` on each id column.
- **Making a hidden provider failure exit non-zero is observability, not a completed fix.** Keep the non-zero verdict as a safety net after the root cause is fixed.
- **A wrapper around a vendor SDK does not inherit this repo's identifier discipline — check what identifier the wrapped library actually needs.** Tell, and it was visible in the table for 11 days: a `currency` column reading USD for names that report in INR: Whenever a fetcher goes through a wrapper/MCP server/SDK rather than a URL you can read, print the exact argument it sends and check it against `data-sources.md`'s provider-ID table.
- **RECURRED 2026-09-18 (AF-20260918-02), from the DATABASE side rather than `stocklist.json`, and this time on a Nifty 50 name.** Tell, cheapest first: `SELECT count(*), count(DISTINCT <code>) FROM <table>` -- if those two numbers differ, every dict comprehension over that column is lossy.
- **A vendor field picked by a name that sounds right can hold a different quantity, and a fixture value that fits both hides it (2026-12-13, AF-20261212-10).** Rule: map every member column from the payload's own `tableHeaders` (`unique_name`, `name`, `unit`), and give each fixture field a magnitude that is wrong for every other candidate (revenue 73188.0 vs …
- **A reverse map built from a provider-id column is ambiguous unless you prove the column is unique, and a dict comprehension silently resolves the ambiguity by file position.** Tell: any `{x[k]: x[v] for x in ...}` over a provider-id field; assert `len(by_code) == len(map)` or print the difference.
- **A retired symbol left in the universe master reads as "this stock has no data" rather than "we are asking for the wrong ticker".** Tell: a symbol in `stocklist.json` with zero rows in `stock_ohlcv`; cross-check against `nseStocks.ts` and against the ISIN before believing the stock is untraded.
- **Adding a token to a request can LOWER your access, so isolate headers one at a time before concluding a route needs auth.**
- **Before asking the user for a vendor capture, search the catalogs and repo alternates.** Order: `data-sources.md` RULE ZERO, including the optional local corpus `urls_v2.db` and the deleted list (`git show c2ceae0e^:unique_urls.txt`).
- **A vendor payload can be byte-identical for two different query params — check before relying on the split.**

## Write amplification & memory on the hot paths (2026-09-11 performance sweep)

- **`CASE WHEN date >= floor THEN new ELSE col END ... WHERE symbol = ?` rewrites the symbol's WHOLE history to change one row.**
- **An `ELSE col` recompute over all history writes rows whose value didn't change.** Compare against the stored value and send the changes (`xmin` is the test observable: any UPDATE, even to an identical value, gives the row a new one).
- **One network round trip per row is the default for `executemany` through db_compat** Use the helper only where the caller ignores the count.
- **`conn.execute(...).fetchall()` on a multi-million-row read builds a dict-subclass `Row` per row.**
- **A memo cache keyed on generated SQL is a leak.** `translateSql`'s cache assumed static call-site SQL, but `bulkUpsert` builds a new string per chunk row count: ~2.7MB retained per 30-column entry, never evicted.
- **`date::text >= date('now', ...)` on a native DATE column defeats the index and, on a hypertable, chunk exclusion.** Compare DATE to DATE (`col >= current_date - N`) after verifying the column type.
- **Two `registerRepeatableJob()` calls on one queue delete each other's schedule on every boot**
- **A status string invented in application code can pass tests while violating the live CHECK constraint when the checked-in schema snapshot omitted that constraint.** Tell: `CheckViolation` on the first genuinely malformed/quarantined row after months of green normal-path runs.

## Identity and price-basis defects found by the 2026-10-15 systems audit

- **A corporate action with no clean ratio is rejected by a detector that "reports rather than guesses", and nothing consumes the report, so the ex-date stays a -60..-91% return forever.** Tell: `SELECT ... WHERE abs(close/lag(close)-1) > 0.35 AND is_suspect = 0` joined to `corporate_actions` on the ex-date window; any row with an `OTHER`/NULL-ratio action is this class.
- **A symbol that is priced but not LISTED is a duplicate entity, not a stock.** Tell: `nse_stocks` symbols with no `nse_universe_history` row in 45 days while `stock_ohlcv` has bars; `GROUP BY isin HAVING count(*) > 1`.
- **Float32 where the identifier of a price lives.** `nse_universe_history` stores prices and volume as REAL; `ohlcv_adjust` reads seam ratios at 7 significant digits and volume above 2^24 is rounded.

## A vendor's empty slot stored as a price of 0 (2026-12-21, AF-20261221-05)

- **`outcome IN ('WIN','LOSS','NEUTRAL')` on `signal_outcomes` drops every trade that hit its stop.**
- **A writer that stores what the vendor sends turns an empty slot into a 100% fall.** Tell: `min(low) <= 0` on a price table, or an excursion column at -100.
- **A vendor volume below 0 makes every running total after it wrong, and storing it as empty is not enough (2027-01-01, AF-20270101-10).** Take it from another source or leave the VWAP empty. Tell: `volume < 0`, or a VWAP outside the day's range.

## Price-derived factor tables and their cleanups (2026-11-15, AF-20261112-12)

- **A table of adjustment factors derived from prices re-creates its own errors, so cleaning rows without guarding the writer is undone by the next weekly run.** Tell: a factor in 0.75 to 1.25 with no `corporate_actions` row within 5 days; a factor on a symbol's FIRST row after the table starts.
- **Judging production prices against raw x OUR factor table is circular: when they disagree either side can be wrong.** Use an independent authority before repairing prices.
- **A review label with a tolerance can mislabel a real row; list the outliers by magnitude before applying a delete set.**
- **A factor inferred from `PREV_CLOSE` against "the previous stored bar" turns every hole in the bar table into a corporate action (2026-12-04, AF-20261203-14).** Tell: inferred factors sitting on circuit-band values (0.95, 1.05); a prior bar several sessions old.

## Grading across two price bases and many horizons (2026-11-18, AF-20261118-04/-05/-07)

- **Levels published on one basis graded against bars on another.** Rule: derive the basis from the last clean daily close on or before the signal date (not the signal date itself: a holiday-dated signal has no bar), rescale every level when it deviates past …
- **A raw table refilled from a vendor that re-adjusts its history stops being raw (2026-12-11, AF-20261211-01).** Tell: one day's 15m closes spanning a 0.1/0.2/0.5 ratio, or a day whose bars all sit at the factor times the exchange's raw close (`nse_universe_history`).
- **One run-level eligibility cutoff over rows that carry their own horizon.** Select per row on the row's own `horizon_days` (CASE over the distinct horizons).
- **A provider's dividend "amount" can be percent of face or another company's payout.**
- **One thin session blanks every rolling window (2026-11-29, AF-20261129-01/02).** Tell: a cross-sectional average pinned at a round number, or names-with-a-value collapsing on one date.
- **A top-up `--days N` upsert overwrites older history with NULL inside its warm-up window (2026-11-29, AF-20261129-03).** Rule: preserve existing non-null values (`COALESCE(EXCLUDED.col, tbl.col)`) or filter the upsert to dates past the warm-up window.
- **A ratio over a rolling average that can be 0 stores Infinity (2026-12-27, AF-20261227-20).**
- **A capture change stores old facts as new (2026-12-27, AF-20261227-17).** Rule: when a sync's coverage changes, backdate or exclude the first full read in every reader of the entry date.
- **F&O continuous trading ends at 15:15 IST since 2026-08-03 (closing auction session, AF-20261130-03).** Any intraday cutoff, `NSE_CLOSE_MINUTES_IST = 15:30` assumption, or last-bar check must account for F&O vs non-F&O and which side of 2026-08-03 / 2026-12-07 a window falls on (impact still under `EVIDENCE` review; recheck 2026-12-07).

## A provider's code served under `symbol`; a short company name matching inside a longer one (2026-11-30, AF-20261130-04)

- **A parser that puts a provider id in a field called `symbol` fails silently and sometimes plausibly.**
- **Name matching must claim the words it matches, longest first.**
- **A one-off cleanup of a dual write must handle both tables, and a divergence between them does not say which side is wrong.** Test each side against the rule before copying one onto the other.
- **A job that nothing schedules is a standing gap, not a one-time backfill.**
- **A cleanup script's safeguards can be dead and nothing says so: test the test on a known positive before writing production rows.**
