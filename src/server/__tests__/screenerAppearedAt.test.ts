// Pins the shape of appeared_at. That every vendor sync stores it is tested on real rows in screenerMembership.test.ts;
// that no sync writes the table by itself, in screenerAppearanceExitScopedBySource.test.ts. Until 2026-08-12 this file
// listed three writers by hand and missed Trendlyne, the largest one.
//
// screener_appearances.appeared_date is date-only AND part of the primary key, so it can never
// carry a capture time. appeared_at is the only record of WHEN a screener flagged a symbol, and
// without it the intraday question ("enter at the moment of flagging, exit at the close") is
// unmeasurable -- all 720,824 rows written before 2026-08-11 are stamped 00:00:00.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, it, expect } from 'vitest';

describe('screener_appearances.appeared_at', () => {
  // Only the Postgres snapshot is asserted now. This used to also check db.ts's SQLite
  // schema-of-record; that file was renamed to db.sqlite-legacy.ts and unwired by
  // SQLITE_DECOMMISSION_PLAN Phase 3, and asserting a retired file still declares a column is
  // exactly the kind of stale guard this suite exists to avoid -- db/schema.postgres.sql is
  // generated from live and is the only authoritative schema.
  it('the column is in the Postgres schema snapshot', () => {
    const pg = readFileSync(join(__dirname, '..', '..', '..', 'db', 'schema.postgres.sql'), 'utf8');
    expect(pg).toContain('"appeared_at" TIMESTAMPTZ');
  });

  it('appeared_at is NOT part of the primary key', () => {
    // Putting it in the key would stop a repeat same-day appearance from deduping and would
    // multiply the table by the sync frequency -- the reason it is a separate column at all.
    const pg = readFileSync(join(__dirname, '..', '..', '..', 'db', 'schema.postgres.sql'), 'utf8');
    const tbl = pg.slice(pg.indexOf('CREATE TABLE IF NOT EXISTS "screener_appearances"'));
    const pk = tbl.slice(tbl.indexOf('PRIMARY KEY'), tbl.indexOf(');'));
    expect(pk).toContain('"source", "screener_id", "symbol", "appeared_date"');
    expect(pk).not.toContain('appeared_at');
  });
});
