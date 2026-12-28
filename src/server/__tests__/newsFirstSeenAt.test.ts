import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * AF-20261228-06. `fetched_at` moves each time a news item is seen again, so the arrival time was lost. `first_seen_at`
 * keeps it only while the column has a default and the writer names it neither in its insert nor in its update.
 */
const read = (...p: string[]) => readFileSync(join(__dirname, '..', '..', '..', ...p), 'utf8');

describe('news arrival time', () => {
  it('is filled by the database when an item is first stored', () => {
    const schema = read('db', 'schema.postgres.sql');
    const table = schema.slice(schema.indexOf('CREATE TABLE IF NOT EXISTS "news_sentiment_items"'));
    expect(table.slice(0, table.indexOf('CREATE INDEX'))).toMatch(/"first_seen_at" TIMESTAMPTZ DEFAULT now\(\)/);
  });

  it('is never written by the news service, whose update runs on every repeat', () => {
    const src = read('src', 'server', 'newsSentimentService.ts');
    expect(src).toMatch(/INSERT INTO news_sentiment_items[\s\S]*ON CONFLICT\(id\) DO UPDATE SET/);
    expect(src).not.toContain('first_seen_at');
  });
});
